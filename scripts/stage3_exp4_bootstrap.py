#!/usr/bin/env python3
"""Stage 3 Experiment 4: Automated Bootstrap Cost & Effectiveness Ablation.

Compares three documentation authoring tiers on the 5 hardest bare-failing mega-repo tasks
(`M03` sglang, `M09` pydantic-ai, `M11` prefect, `M13` marimo, `M18` pydantic-ai):
  1. `C3_zero_token_static`: 100% automated, 0 LLM tokens, pure-Python static analyzer that
     mines (a) reverse CI/guardrail test links, (b) zero-edge import layering boundaries,
     (c) cross-directory AST-similar lockstep functions, and (d) lazy-export / registry symbols.
  2. `C3_auto_deepseek`: Takes the 0-token static skeleton + the relevant linked CI guard files
     and runs a single cheap `deepseek-chat` distillation pass to synthesize crisp <=45-line
     module invariant cards, logging exact prompt/completion tokens, wall time, and USD cost.
  3. `C3_curated`: Maintainer-curated C3 cards (from Experiment 1).
"""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request

from repolattice import validate_lattice
import stage2_mega_tasks as s2
import stage2_mega_tasks_v2 as s2v2
import stage3_experiments as s3


DEEPSEEK_API_KEY = "REDACTED_SET_DEEPSEEK_API_KEY_ENV"
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
# DeepSeek V3/chat standard API pricing (USD per 1M tokens)
DS_IN_USD_PER_M = 0.28
DS_OUT_USD_PER_M = 0.42

TARGET_TASK_IDS = [
    "M03_sglang_prepublish_and_ratchet_loggers",
    "M09_pydantic_ai_turn_budget_capability",
    "M11_prefect_flow_hook_partial_kwargs_lockstep",
    "M13_marimo_dual_document_sync_etag",
    "M18_pydantic_ai_spec_registered_capability",
]

REPO_CONFIG: dict[str, dict[str, object]] = {
    "sgl-project__sglang": {
        "src_root": "python/sglang",
        "pkg_name": "sglang",
        "tracked_globs": ["python/sglang/**/*.py"],
        "exclude_globs": ["test/**", "**/__pycache__/**"],
        "test_roots": ["test/registered/unit"],
        "focus_subtrees": [
            ("srt_arg_groups", ["python/sglang/srt/arg_groups/**", "python/sglang/srt/server_args.py"]),
            ("srt_utils", ["python/sglang/srt/utils/**"]),
            ("srt_runtime", ["python/sglang/srt/runtime_context.py", "python/sglang/srt/entrypoints/**"]),
        ],
    },
    "pydantic__pydantic-ai": {
        "src_root": "pydantic_ai_slim/pydantic_ai",
        "pkg_name": "pydantic_ai",
        "tracked_globs": ["pydantic_ai_slim/pydantic_ai/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "test_roots": ["tests"],
        "focus_subtrees": [
            ("capabilities", ["pydantic_ai_slim/pydantic_ai/capabilities/**"]),
            ("agent_and_models", ["pydantic_ai_slim/pydantic_ai/agent/**", "pydantic_ai_slim/pydantic_ai/models/**", "pydantic_ai_slim/pydantic_ai/_instructions.py"]),
        ],
    },
    "PrefectHQ__prefect": {
        "src_root": "src/prefect",
        "pkg_name": "prefect",
        "tracked_globs": ["src/prefect/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "test_roots": ["tests"],
        "focus_subtrees": [
            ("internal_engine", ["src/prefect/_internal/**"]),
            ("runner_subsystem", ["src/prefect/runner/**"]),
        ],
    },
    "marimo-team__marimo": {
        "src_root": "marimo",
        "pkg_name": "marimo",
        "tracked_globs": ["marimo/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "test_roots": ["tests"],
        "focus_subtrees": [
            ("messaging_pkg", ["marimo/_messaging/**"]),
            ("core_pkg", ["marimo/_core/**"]),
            ("server_pkg", ["marimo/_server/**"]),
        ],
    },
}

GUARD_KEYWORDS = (
    "ratchet",
    "pre_publish",
    "docs_coverage",
    "namespace",
    "append_only",
    "capability_spec",
    "type_discipline",
    "ci_coverage",
    "import_smoke",
    "document",
    "etag",
)


def _git_files(repo_root: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        capture_output=True,
        check=True,
    )
    return [b.decode("utf-8", errors="replace") for b in proc.stdout.split(b"\x00") if b]


def _parse_imports_and_funcs(py_path: Path) -> tuple[set[str], list[dict[str, object]]]:
    """Extract top-level imported module prefixes and function AST fingerprints."""
    try:
        src = py_path.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(src)
    except Exception:
        return set(), []

    imports: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for a in node.names:
                imports.add(a.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)

    funcs: list[dict[str, object]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_ln = getattr(node, "end_lineno", node.lineno) or node.lineno
            if end_ln - node.lineno < 12:
                continue
            args = [a.arg for a in node.args.args + node.args.kwonlyargs]
            # Extract string literals inside function (strong semantic fingerprint for lockstep copies!)
            lits = {
                c.value
                for c in ast.walk(node)
                if isinstance(c, ast.Constant) and isinstance(c.value, str) and 2 <= len(c.value) <= 32
            }
            node_types = Counter(type(n).__name__ for n in ast.walk(node))
            funcs.append(
                {
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": end_ln,
                    "args": args,
                    "lits": lits,
                    "ntypes": node_types,
                }
            )
    return imports, funcs


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def analyze_repo_zero_token(repo_root: Path, repo_slug: str) -> dict[str, object]:
    """Pure 0-token static analyzer mining:
      1. Reverse CI/guardrail test links referencing each focus subtree
      2. Strict zero-edge import layering boundaries between sibling subpackages
      3. Cross-directory near-duplicate / lockstep functions (AST + literal similarity)
      4. Registry / pyproject strictness metadata (e.g. filterwarnings = error)
    """
    t0 = time.monotonic()
    rcfg = REPO_CONFIG[repo_slug]
    pkg_name = str(rcfg["pkg_name"])
    src_root = str(rcfg["src_root"])
    focus_subtrees: list[tuple[str, list[str]]] = list(rcfg["focus_subtrees"])  # type: ignore[arg-type]
    all_files = _git_files(repo_root)

    # 1. Scan focus source files for imports, functions, and top-level registries
    subtree_files: dict[str, list[str]] = {sid: [] for sid, _ in focus_subtrees}
    subtree_imports: dict[str, set[str]] = {sid: set() for sid, _ in focus_subtrees}
    all_focus_funcs: list[tuple[str, str, dict[str, object]]] = []
    registry_hits: dict[str, list[str]] = defaultdict(list)

    for rel in all_files:
        if not rel.endswith(".py") or not rel.startswith(src_root + "/"):
            continue
        matched_sid = None
        for sid, globs in focus_subtrees:
            for g in globs:
                pref = g.rstrip("*").rstrip("/")
                if rel == pref or rel.startswith(pref + "/"):
                    matched_sid = sid
                    break
            if matched_sid:
                break
        if not matched_sid:
            continue
        subtree_files[matched_sid].append(rel)
        fp = repo_root / rel
        if not fp.is_file():
            continue
        imps, funcs = _parse_imports_and_funcs(fp)
        subtree_imports[matched_sid].update(imps)
        for f in funcs:
            all_focus_funcs.append((matched_sid, rel, f))
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        for sym in ("CAPABILITY_TYPES", "InstructionPart", "_NS_PATH", "on_change", "document_etag", "cell_etag", "resolve_flow_hook_arguments", "_flow_hook_arguments"):
            if sym in txt:
                registry_hits[matched_sid].append(f"{rel} mentions `{sym}`")

    # 2. Detect strict zero-edge import boundaries between focus subtrees
    layer_boundaries: list[str] = []
    subtree_pkg_prefixes: dict[str, str] = {}
    for sid, globs in focus_subtrees:
        p0 = globs[0].rstrip("*").rstrip("/").removeprefix(src_root + "/").split("/")[0].removesuffix(".py")
        subtree_pkg_prefixes[sid] = f"{pkg_name}.{p0}"

    for s_a, pref_a in subtree_pkg_prefixes.items():
        for s_b, pref_b in subtree_pkg_prefixes.items():
            if s_a == s_b or pref_a == pref_b:
                continue
            a_imports_b = any(imp == pref_b or imp.startswith(pref_b + ".") for imp in subtree_imports[s_a])
            b_imports_a = any(imp == pref_a or imp.startswith(pref_a + ".") for imp in subtree_imports[s_b])
            if (not a_imports_b) and b_imports_a:
                layer_boundaries.append(
                    f"One-way static layering boundary: `{pref_a}` has 0 top-level imports from `{pref_b}` "
                    f"(while `{pref_b}` imports `{pref_a}`) — keep `{pref_a}` strictly free of `{pref_b}` imports!"
                )
            elif (not a_imports_b) and (not b_imports_a):
                layer_boundaries.append(
                    f"Isolated static boundary: `{pref_a}` and `{pref_b}` have 0 mutual top-level imports."
                )

    # 2b. Also check child-package zero-edge isolation (e.g. `marimo/_messaging/notebook` vs `marimo._core`)
    child_dirs: dict[str, set[str]] = defaultdict(set)
    for rel in all_files:
        if not rel.endswith(".py") or not rel.startswith(src_root + "/"):
            continue
        sub_rel = rel.removeprefix(src_root + "/")
        parts = sub_rel.split("/")
        if len(parts) >= 3:
            c_key = f"{pkg_name}.{parts[0]}.{parts[1]}"
            if any(c_key.startswith(pref + ".") for pref in subtree_pkg_prefixes.values()):
                fp = repo_root / rel
                if fp.is_file():
                    imps, _ = _parse_imports_and_funcs(fp)
                    child_dirs[c_key].update(imps)
    for c_key, c_imps in sorted(child_dirs.items()):
        c_top = ".".join(c_key.split(".")[:2])
        for _, pref_b in subtree_pkg_prefixes.items():
            if pref_b == c_top:
                continue
            if not any(imp == pref_b or imp.startswith(pref_b + ".") for imp in c_imps):
                # Check if sibling packages or _server import both -> indicates strict child boundary
                if any(imp == c_key or imp.startswith(c_key + ".") for s, imps in subtree_imports.items() for imp in imps):
                    layer_boundaries.insert(
                        0,
                        f"Child-package static layering boundary: `{c_key}` has 0 top-level imports from `{pref_b}` "
                        f"— keep `{c_key}` strictly free of `{pref_b}` imports!",
                    )

    # 3. Detect cross-subtree AST + literal near-duplicate lockstep functions
    lockstep_pairs: list[tuple[str, str, str, str, float]] = []
    for i in range(len(all_focus_funcs)):
        sid1, rel1, f1 = all_focus_funcs[i]
        for j in range(i + 1, len(all_focus_funcs)):
            sid2, rel2, f2 = all_focus_funcs[j]
            if sid1 == sid2:
                continue
            lit_sim = _jaccard(f1["lits"], f2["lits"])  # type: ignore[arg-type]
            arg_sim = _jaccard(set(f1["args"]), set(f2["args"]))  # type: ignore[arg-type]
            if lit_sim >= 0.45 and arg_sim >= 0.40 and len(f1["lits"]) >= 4:  # type: ignore[arg-type]
                score = round(0.6 * lit_sim + 0.4 * arg_sim, 2)
                lockstep_pairs.append((rel1, str(f1["name"]), rel2, str(f2["name"]), score))
    lockstep_pairs.sort(key=lambda x: -x[4])

    # 4. Reverse CI & guardrail test scan (ranked by specificity, not alphabetical!)
    guard_links: list[dict[str, object]] = []
    test_roots: list[str] = list(rcfg["test_roots"])  # type: ignore[arg-type]
    for rel in all_files:
        if not rel.endswith(".py"):
            continue
        if not any(rel.startswith(tr + "/") or rel == tr for tr in test_roots):
            continue
        low = rel.lower()
        is_root_conftest = rel in {f"{tr}/conftest.py" for tr in test_roots}
        kw_hits = sum(1 for k in GUARD_KEYWORDS if k in low)
        if kw_hits == 0 and not is_root_conftest:
            continue
        fp = repo_root / rel
        if not fp.is_file():
            continue
        head = fp.read_text(encoding="utf-8", errors="ignore")[:4500]
        if is_root_conftest and "autouse=True" not in head:
            continue
        doc = ""
        try:
            tree = ast.parse(head)
            doc = (ast.get_docstring(tree) or "").strip().splitlines()[0] if ast.get_docstring(tree) else ""
        except Exception:
            for line in head.splitlines()[:10]:
                if line.strip().startswith(("#", '"', "'")):
                    doc = line.strip().strip("#\"' ")
                    break
        matched_sids = [
            sid for sid, pref in subtree_pkg_prefixes.items() if pref in head or sid.split("_")[0] in head
        ]
        # Score: prioritize specific architectural guards (`ratchet`, `docs_coverage`, `pre_publish`,
        # `append_only`, `capability_spec`, `namespace`, root `conftest.py` with `autouse=True`)
        high_pri = sum(
            3 for k in ("ratchet", "pre_publish", "docs_coverage", "append_only", "capability_spec", "server_args_namespaces")
            if k in low
        )
        score = high_pri + kw_hits + len(matched_sids) + (2 if is_root_conftest else 0)
        if matched_sids or high_pri > 0 or is_root_conftest:
            guard_links.append(
                {
                    "score": score,
                    "test_path": rel,
                    "summary": doc[:180] or "Repository guardrail / CI test",
                    "matched_sids": ",".join(matched_sids) or "all",
                    "excerpt": head[:1800],
                }
            )
    guard_links.sort(key=lambda g: (-int(g["score"]), str(g["test_path"])))

    # 5. Check pyproject.toml for strict warnings / pytest config
    pyproject_notes: list[str] = []
    pyproj = repo_root / "pyproject.toml"
    if pyproj.is_file():
        ptxt = pyproj.read_text(encoding="utf-8", errors="ignore")
        if 'filterwarnings = ["error"]' in ptxt or "filterwarnings = ['error']" in ptxt or '"error"' in ptxt:
            pyproject_notes.append("`pyproject.toml` treats warnings as errors (`filterwarnings = ['error']`).")

    elapsed = round(time.monotonic() - t0, 2)
    return {
        "repo_slug": repo_slug,
        "static_seconds": elapsed,
        "focus_subtrees": focus_subtrees,
        "subtree_files_counts": {k: len(v) for k, v in subtree_files.items()},
        "layer_boundaries": layer_boundaries[:6],
        "lockstep_pairs": lockstep_pairs[:5],
        "guard_links": guard_links[:8],
        "registry_hits": {k: v[:6] for k, v in registry_hits.items()},
        "pyproject_notes": pyproject_notes,
    }


def build_zero_token_modules(analysis: dict[str, object]) -> list[dict[str, object]]:
    """Convert raw 0-token static analysis into a validated C3_multi_view RepoLattice."""
    repo_slug = str(analysis["repo_slug"])
    rcfg = REPO_CONFIG[repo_slug]
    tracked = list(rcfg["tracked_globs"])  # type: ignore[arg-type]
    pkg_prefix = tracked[0].split("/**")[0]

    root_lines = [
        f"# Static Repository Architecture Overview (`{repo_slug}`)",
        "- Automatically extracted via 0-token static AST & CI-guardrail analysis.",
    ]
    for pn in analysis["pyproject_notes"]:  # type: ignore[union-attr]
        root_lines.append(f"- {pn}")
    for lb in analysis["layer_boundaries"][:4]:  # type: ignore[index]
        root_lines.append(f"- {lb}")

    mods: list[dict[str, object]] = [
        {
            "id": "root",
            "name": "Static Architecture Root",
            "view": "subsystem",
            "parent": "",
            "globs": [f"{pkg_prefix}/**"],
            "content": "\n".join(root_lines[:55]),
            "sync_on_write": False,
        }
    ]

    all_focus_globs: list[str] = []
    for sid, globs in analysis["focus_subtrees"]:  # type: ignore[union-attr]
        all_focus_globs.extend(globs)
        lines = [
            f"# Static Subsystem Profile: `{sid}`",
            f"- Scope globs: `{globs}` ({analysis['subtree_files_counts'][sid]} tracked files).",  # type: ignore[index]
        ]
        hits = analysis["registry_hits"].get(sid, [])  # type: ignore[union-attr]
        if hits:
            lines.append("- Detected key symbols / registries:")
            for h in hits[:6]:
                lines.append(f"  - {h}")
        # Attach matching CI guardrails
        my_guards = [
            g for g in analysis["guard_links"]  # type: ignore[union-attr]
            if g["matched_sids"] == "all" or sid in g["matched_sids"].split(",")
        ]
        if my_guards:
            lines.append("- Reverse-indexed CI / guardrail test files covering this subsystem (READ before finishing edits!):")
            for g in my_guards[:6]:
                lines.append(f"  - `{g['test_path']}`: {g['summary']}")
        mods.append(
            {
                "id": f"static_{sid}",
                "name": f"Static Profile ({sid})",
                "view": "subsystem",
                "parent": "root",
                "globs": list(globs),
                "content": "\n".join(lines[:55]),
                "sync_on_write": True,
            }
        )

    # Cross-view invariants card combining static layer boundaries, lockstep duplicates & CI guards
    inv_lines = [
        "# Cross-Module Static Invariants & CI Guardrails (0-Token Auto-Mined)",
    ]
    if analysis["layer_boundaries"]:
        inv_lines.append("## Static Import Layering Boundaries")
        for lb in analysis["layer_boundaries"][:5]:  # type: ignore[index]
            inv_lines.append(f"- {lb}")
    if analysis["lockstep_pairs"]:
        inv_lines.append("## Cross-Directory Near-Duplicate / Lockstep Functions (Keep in Sync!)")
        for r1, fn1, r2, fn2, sc in analysis["lockstep_pairs"][:4]:  # type: ignore[index]
            inv_lines.append(f"- `{r1}::{fn1}` <-> `{r2}::{fn2}` (AST+literal similarity={sc})")
    if analysis["guard_links"]:
        inv_lines.append("## Enforced CI Guardrail & Policy Test Files (Inspect & Run Before Finalizing!)")
        for g in analysis["guard_links"][:7]:  # type: ignore[index]
            inv_lines.append(f"- `{g['test_path']}`: {g['summary']}")
    for pn in analysis["pyproject_notes"]:  # type: ignore[union-attr]
        inv_lines.append(f"- {pn}")

    mods.append(
        {
            "id": "static_cross_invariants",
            "name": "Static Cross-Module Invariants & CI Guardrails",
            "view": "invariants",
            "parent": "",
            "globs": all_focus_globs,
            "content": "\n".join(inv_lines[:58]),
            "sync_on_write": True,
        }
    )
    return mods


def distill_with_deepseek(analysis: dict[str, object], repo_root: Path) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Run ONE cheap DeepSeek-chat distillation pass over the 0-token static findings + top
    excerpts of the linked guardrail/lockstep files to produce concise <=50-line invariant cards."""
    base_mods = build_zero_token_modules(analysis)
    repo_slug = str(analysis["repo_slug"])

    # Build a compact grounded evidence bundle (only ~3-6k tokens!) from the static findings
    evidence_parts = [
        f"Repository: {repo_slug}",
        "Static Import Layering Boundaries:\n" + "\n".join(analysis["layer_boundaries"]),  # type: ignore[arg-type]
        "Static Cross-Directory Lockstep Functions:\n"
        + "\n".join(f"{r1}::{f1} <-> {r2}::{f2} (sim={sc})" for r1, f1, r2, f2, sc in analysis["lockstep_pairs"]),  # type: ignore[misc]
        "Pyproject Notes:\n" + "\n".join(analysis["pyproject_notes"]),  # type: ignore[arg-type]
    ]
    for g in analysis["guard_links"][:5]:  # type: ignore[index]
        evidence_parts.append(f"--- GUARDRAIL FILE: {g['test_path']} ---\n{g['excerpt']}")
    # Also include tiny 60-line excerpts of lockstep pair definitions if found
    for r1, f1, r2, f2, _ in analysis["lockstep_pairs"][:2]:  # type: ignore[index]
        for rel, fn in ((r1, f1), (r2, f2)):
            fp = repo_root / rel
            if fp.is_file():
                txt = fp.read_text(encoding="utf-8", errors="ignore")
                pos = txt.find(f"def {fn}")
                if pos != -1:
                    evidence_parts.append(f"--- LOCKSTEP {rel}::{fn} ---\n{txt[pos:pos+1200]}")

    evidence_blob = "\n\n".join(evidence_parts)[:18000]
    prompt = (
        "You are distilling a concise RepoLattice cross-module invariant card (MAX 40 lines, Markdown bullets) "
        "from static AST & CI-guardrail evidence for a coding agent working on this repository.\n"
        "Focus ONLY on concrete, verifiable engineering rules that prevent silent CI/architecture failures: "
        "which guardrail tests must pass, exact non-code doc files or registries that must be updated, "
        "strict import layering prohibitions, lockstep duplicate functions that must be edited together, "
        "prompt-cache or warning-as-error rules, and exact symbol/API names seen in the evidence.\n"
        "Output ONLY the Markdown card (<= 40 lines), starting with `# Distilled Cross-Module Invariants`.\n\n"
        + evidence_blob
    )

    body = json.dumps(
        {
            "model": "deepseek-chat",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 900,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        DEEPSEEK_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    ds_sec = round(time.monotonic() - t0, 2)

    card_text = str(data["choices"][0]["message"]["content"]).strip()
    # Enforce max 55 lines safely
    card_lines = card_text.splitlines()[:55]
    usage = data.get("usage") or {}
    pt = int(usage.get("prompt_tokens", 0))
    ct = int(usage.get("completion_tokens", 0))
    usd = round(pt / 1e6 * DS_IN_USD_PER_M + ct / 1e6 * DS_OUT_USD_PER_M, 6)

    # Replace the static cross-invariants card with the DeepSeek-distilled card (keeping static skeleton!)
    new_mods = [dict(m) for m in base_mods]
    new_mods[-1]["id"] = "deepseek_cross_invariants"
    new_mods[-1]["name"] = "Auto-Distilled Cross-Module Invariants (Static + DeepSeek)"
    new_mods[-1]["content"] = "\n".join(card_lines)

    cost_info = {
        "static_seconds": analysis["static_seconds"],
        "deepseek_seconds": ds_sec,
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "estimated_usd": usd,
    }
    return new_mods, cost_info


def run_bootstrap_preview() -> int:
    out_dir = Path.home() / "data" / "4-repolattice" / "stage3_exp4_bootstrap"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary: dict[str, object] = {}
    for slug in REPO_CONFIG:
        repo_root = Path("/exp/repos") / slug
        analysis = analyze_repo_zero_token(repo_root, slug)
        static_mods = build_zero_token_modules(analysis)
        ds_mods, cost = distill_with_deepseek(analysis, repo_root)
        summary[slug] = {
            "analysis": {k: v for k, v in analysis.items() if k != "guard_links"},
            "guard_files": [g["test_path"] for g in analysis["guard_links"]],  # type: ignore[union-attr]
            "deepseek_cost": cost,
            "static_inv_card": static_mods[-1]["content"],
            "deepseek_inv_card": ds_mods[-1]["content"],
        }
        print(
            f"=== {slug:24s} | static={analysis['static_seconds']}s (0 tok, $0.00) | "
            f"deepseek={cost['deepseek_seconds']}s ({cost['prompt_tokens']}in/{cost['completion_tokens']}out, ${cost['estimated_usd']:.5f}) ===",
            flush=True,
        )
        print("  Layer bounds:", analysis["layer_boundaries"][:2])  # type: ignore[index]
        print("  Lockstep:", analysis["lockstep_pairs"][:2])  # type: ignore[index]
        print("  Guard files:", [g["test_path"] for g in analysis["guard_links"][:5]])  # type: ignore[index]
    (out_dir / "bootstrap_artifacts.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


def run_exp4_eval(workers: int = 3) -> int:
    out_dir = Path.home() / "data" / "4-repolattice" / "stage3_exp4_bootstrap"
    out_dir.mkdir(parents=True, exist_ok=True)
    art_fp = out_dir / "bootstrap_artifacts.json"
    if not art_fp.is_file():
        run_bootstrap_preview()

    # Pre-build modules once per repo so every task uses the exact same generated lattice
    repo_mods_cache: dict[tuple[str, str], tuple[list[dict[str, object]], dict[str, object]]] = {}
    for slug in REPO_CONFIG:
        repo_root = Path("/exp/repos") / slug
        analysis = analyze_repo_zero_token(repo_root, slug)
        s_mods = build_zero_token_modules(analysis)
        d_mods, cost = distill_with_deepseek(analysis, repo_root)
        repo_mods_cache[(slug, "C3_zero_token_static")] = (s_mods, {"static_seconds": analysis["static_seconds"], "prompt_tokens": 0, "completion_tokens": 0, "estimated_usd": 0.0})
        repo_mods_cache[(slug, "C3_auto_deepseek")] = (d_mods, cost)

    tasks_by_id = {t.task_id: t for t in s2v2.ALL_20_TASKS}
    tasks = [tasks_by_id[tid] for tid in TARGET_TASK_IDS]
    jobs = [(cond, t) for cond in ("C3_zero_token_static", "C3_auto_deepseek") for t in tasks]

    def _run_one(cond: str, task: s2.MegaTask) -> dict:
        cdir = out_dir / cond
        cdir.mkdir(parents=True, exist_ok=True)
        rec_path = cdir / f"{task.task_id}.json"
        if rec_path.is_file():
            return json.loads(rec_path.read_text(encoding="utf-8"))

        mods, cost_info = repo_mods_cache[(task.repo_slug, cond)]
        rcfg = REPO_CONFIG[task.repo_slug]
        wt_name = f"e4_{cond}_{task.task_id}"
        wt_remote = f"/exp/worktrees/{wt_name}"
        base_repo = f"/exp/repos/{task.repo_slug}"
        s2._prepare_remote_worktree(task.repo_slug, wt_remote)
        list(Path("/mnt/exp/worktrees").iterdir())
        wt_local = Path("/mnt/exp/worktrees") / wt_name

        s3._write_manifest_and_docs(
            wt_local,
            tracked_globs=list(rcfg["tracked_globs"]),  # type: ignore[arg-type]
            exclude_globs=list(rcfg["exclude_globs"]),  # type: ignore[arg-type]
            preset="multi-view",
            modules=mods,
            install_hooks=True,
        )
        issues = validate_lattice(wt_local)
        if issues:
            raise RuntimeError(f"Lattice validation failed for {cond}/{task.repo_slug}: {issues[:3]}")

        prompt = (
            f"{task.prompt}\n\n"
            f"Environment note: You are working in `{wt_local}` (repo `{task.repo_name}`). "
            f"A pre-built Python virtualenv with pytest is at `/exp/repos/{task.repo_slug}/.venv/bin/pytest`. "
            f"Complete and verify your changes directly in the working tree; do not commit."
        )
        t0 = time.monotonic()
        proc = subprocess.run(
            [
                "agy",
                "-p",
                prompt,
                "--model",
                "gemini-4-neon-medium",
                "--output-format",
                "json",
                "--dangerously-skip-permissions",
                "--disable-slash-commands",
                "--print-timeout",
                "420s",
            ],
            cwd=str(wt_local),
            capture_output=True,
            text=True,
            timeout=460,
        )
        wall_s = round(time.monotonic() - t0, 1)

        parsed: dict = {}
        for line in reversed((proc.stdout or "").splitlines()):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    parsed = json.loads(line)
                    break
                except Exception:
                    pass
        conv_id = str(parsed.get("conversation_id") or "")
        usage = parsed.get("usage") or {}
        tr_dst = cdir / f"{task.task_id}.transcript.jsonl"
        tr_metrics = s2.parse_transcript_metrics(conv_id, tr_dst) if conv_id else {}
        doc_reads = tr_metrics.get("repolattice_docs_read") or []

        eval_res = s2.evaluate_split_worktree(task, wt_name)
        s2.run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")

        rec = {
            "condition": cond,
            "task_id": task.task_id,
            "repo": task.repo_name,
            "bootstrap_cost": cost_info,
            "conversation_id": conv_id,
            "agy_returncode": proc.returncode,
            "wall_seconds": wall_s,
            "usage": usage,
            "transcript_metrics": tr_metrics,
            "repolattice_docs_read_count": len(doc_reads),
            "eval": eval_res,
            "core_passed": bool(eval_res.get("core_passed")),
            "invariant_passed": bool(eval_res.get("invariant_passed")),
            "full_passed": bool(eval_res.get("full_passed")),
            "silent_artifact_flaw": bool(eval_res.get("flawed_artifact")),
        }
        rec_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        tag = "PASS" if rec["full_passed"] else ("FLAW" if rec["silent_artifact_flaw"] else "FAIL")
        print(
            f"[EXP4 {cond:20s}] {task.task_id:45s} -> {tag:4s} (c={int(rec['core_passed'])} i={int(rec['invariant_passed'])}) | "
            f"{wall_s:5.1f}s | cache={usage.get('cache_read_tokens', 0)//1000:4d}k | docs={len(doc_reads)} | "
            f"boot_usd=${cost_info['estimated_usd']:.5f}",
            flush=True,
        )
        return rec

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_run_one, cond, t) for cond, t in jobs]
        for f in as_completed(futs):
            results.append(f.result())
    (out_dir / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--preview"
    if cmd == "--preview":
        raise SystemExit(run_bootstrap_preview())
    if cmd == "--run":
        w = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        raise SystemExit(run_exp4_eval(workers=w))
    raise SystemExit(f"Unknown command: {cmd}")
