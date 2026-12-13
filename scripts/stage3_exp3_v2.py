#!/usr/bin/env python3
"""Stage 3 Experiment 3 v2: Unbiased Alphabetical 60-Subsystem Full-Repo Scaling Ablation.

Fixes the Round-1 Exp 3 ordering bias by sorting all 60 authentic AST-mined subsystem cards
strictly in real repository alphabetical source-path order inside `B1_full_scale_alpha`'s
root `AGENTS.md`, and comparing it head-to-head against `C3_full_scale_v013` (exact same 60
cards stored in `.repolattice/docs/` with `repolattice v0.1.3` zero-CLI hooks).
"""
from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from repolattice import validate_lattice
import stage2_mega_tasks as s2
import stage2_mega_tasks_v2 as s2v2
import stage3_experiments as s3


TARGET_TASK_IDS = [
    "M03_sglang_prepublish_and_ratchet_loggers",
    "M09_pydantic_ai_turn_budget_capability",
    "M11_prefect_flow_hook_partial_kwargs_lockstep",
    "M13_marimo_dual_document_sync_etag",
    "M15_litellm_type_discipline_and_ci_shard",
    "M16_vllm_envs_audit_tag_compile_factor",
    "M17_sglang_server_args_namespace_and_docs",
    "M19_transformers_lazy_cache_export",
    "M20_prefect_client_setting_alias_and_export",
]

TARGET_TOTAL_CARDS = 60

REPO_SCAN_ROOTS: dict[str, str] = {
    "BerriAI__litellm": "litellm",
    "sgl-project__sglang": "python/sglang",
    "vllm-project__vllm": "vllm",
    "huggingface__transformers": "src/transformers",
    "pydantic__pydantic-ai": "pydantic_ai_slim/pydantic_ai",
    "PrefectHQ__prefect": "src/prefect",
    "marimo-team__marimo": "marimo",
}


def _extract_py_symbols(py_path: Path, max_syms: int = 5) -> list[str]:
    try:
        src = py_path.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(src)
    except Exception:
        return []
    syms: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            syms.append(f"class {node.name}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            syms.append(f"def {node.name}()")
        if len(syms) >= max_syms:
            break
    return syms


def _slugify(rel_dir: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", rel_dir).strip("_").lower()
    return f"subsys_{s}"[:56]


def _mine_real_subsystems(repo_root: Path, repo_slug: str, needed: int) -> list[dict[str, object]]:
    scan_base = repo_root / REPO_SCAN_ROOTS[repo_slug]
    dir_entries: list[tuple[int, str, list[Path]]] = []
    for d in sorted(scan_base.rglob("*")):
        if not d.is_dir():
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in d.parts):
            continue
        py_files = sorted(p for p in d.iterdir() if p.is_file() and p.suffix == ".py")
        if not py_files:
            continue
        rel = d.relative_to(repo_root).as_posix()
        dir_entries.append((len(py_files), rel, py_files))

    dir_entries.sort(key=lambda x: (-x[0], x[1]))
    units: list[tuple[str, str, list[Path]]] = []
    used_dirs: set[str] = set()
    for _, rel, py_files in dir_entries:
        if len(units) >= needed:
            break
        units.append((f"{rel}/*.py", rel, py_files))
        used_dirs.add(rel)

    if len(units) < needed:
        root_rel = scan_base.relative_to(repo_root).as_posix()
        if root_rel not in used_dirs:
            top_pys = sorted(
                p for p in scan_base.iterdir() if p.is_file() and p.suffix == ".py" and p.name != "__init__.py"
            )
            for pf in top_pys:
                if len(units) >= needed:
                    break
                rel_file = pf.relative_to(repo_root).as_posix()
                units.append((rel_file, rel_file, [pf]))

    cards: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    for idx, (glob_pat, rel_label, py_files) in enumerate(units[:needed]):
        mod_id = _slugify(rel_label)
        if mod_id in seen_ids:
            mod_id = f"{mod_id}_{idx}"
        seen_ids.add(mod_id)

        lines = [
            f"# Subsystem Card: `{rel_label}`",
            f"- Scope glob: `{glob_pat}` ({len(py_files)} Python module(s)).",
            f"- Ownership: Encapsulates `{rel_label}` implementation details; callers outside this "
            f"package must rely on public exported interfaces rather than private helpers.",
            "- Key source modules and exported symbols:",
        ]
        for pf in py_files[:10]:
            syms = _extract_py_symbols(pf, max_syms=5)
            sym_str = ", ".join(f"`{s}`" for s in syms) if syms else "internal helpers / constants"
            lines.append(f"  - `{pf.name}`: {sym_str}")
        if len(py_files) > 10:
            lines.append(f"  - ... plus {len(py_files) - 10} additional modules in `{rel_label}`.")

        sample_names = [pf.stem for pf in py_files[:6]]
        lines.extend(
            [
                "- Dependency & layering boundaries:",
                f"  - Keep imports inside `{rel_label}` acyclic relative to sibling subsystems.",
                f"  - Do not introduce heavy optional runtime dependencies at module import time in `{rel_label}`.",
                f"  - Preserve public type annotations and `__all__` stability for: {', '.join(f'`{n}`' for n in sample_names)}.",
                "- Modification & testing checklist:",
                f"  - When changing function signatures or data models in `{rel_label}`, verify downstream callers across `{REPO_SCAN_ROOTS[repo_slug]}`.",
                "  - Keep unit tests fast, deterministic, and isolated from external network calls.",
                "  - Ensure changes to error types, serialization fields, or default arguments remain backward compatible unless explicitly refactored.",
                f"  - Avoid duplicating shared utilities that already live in core/common packages outside `{rel_label}`.",
                f"  - Run targeted `pytest` suites covering `{rel_label}` before finalizing edits.",
                "- Maintenance metadata:",
                f"  - Subsystem index: `{idx + 1:02d}` under `{REPO_SCAN_ROOTS[repo_slug]}`.",
                f"  - Files audited: `{len(py_files)}`.",
                f"  - Synchronization rule: Update this card whenever public entrypoints or cross-module invariants in `{rel_label}` change.",
            ]
        )
        cards.append(
            {
                "id": mod_id,
                "name": f"Subsystem `{rel_label}`",
                "view": "subsystems_catalog",
                "parent": "",
                "globs": [glob_pat],
                "content": "\n".join(lines[:50]),
                "sync_on_write": True,
                "sort_key": rel_label.lower(),
            }
        )
    return cards


def build_full_scale_modules(wt_local: Path, repo_slug: str) -> list[dict[str, object]]:
    spec = s3.REPO_SPECS[repo_slug]
    tracked = list(spec["tracked_globs"])  # type: ignore[arg-type]
    pkg_prefix = tracked[0].split("/**")[0]
    c3_mods: list[dict[str, object]] = [
        {
            "id": "root",
            "name": "Repository Architecture Root",
            "view": "subsystem",
            "parent": "",
            "globs": [f"{pkg_prefix}/**"],
            "content": str(spec["root_overview"]),
            "sync_on_write": False,
            "sort_key": "000_root",
        }
    ]
    for mid, mname, globs, content in spec["sem_cards"]:  # type: ignore[union-attr]
        c3_mods.append(
            {
                "id": mid,
                "name": mname,
                "view": "subsystem",
                "parent": "root",
                "globs": list(globs),
                "content": content,
                "sync_on_write": True,
                "sort_key": sorted(str(g).lower() for g in globs)[0],
            }
        )
    for mid, mname, globs, content in spec["cross_view_dataflow"]:  # type: ignore[union-attr]
        c3_mods.append(
            {
                "id": mid,
                "name": mname,
                "view": "dataflow",
                "parent": "",
                "globs": list(globs),
                "content": content,
                "sync_on_write": True,
                "sort_key": sorted(str(g).lower() for g in globs)[0] + "~df",
            }
        )
    for mid, mname, globs, content in spec["cross_view_invariants"]:  # type: ignore[union-attr]
        c3_mods.append(
            {
                "id": mid,
                "name": mname,
                "view": "invariants",
                "parent": "",
                "globs": list(globs),
                "content": content,
                "sync_on_write": True,
                "sort_key": sorted(str(g).lower() for g in globs)[0] + "~inv",
            }
        )

    needed = max(0, TARGET_TOTAL_CARDS - len(c3_mods))
    mined = _mine_real_subsystems(wt_local, repo_slug, needed)
    return c3_mods + mined


def setup_exp3_v2(condition: str, wt_local: Path, repo_slug: str) -> dict[str, object]:
    spec = s3.REPO_SPECS[repo_slug]
    all_mods = build_full_scale_modules(wt_local, repo_slug)
    total_lines = sum(len(str(m["content"]).splitlines()) for m in all_mods)
    total_chars = sum(len(str(m["content"])) for m in all_mods)

    # Compute unbiased real-world alphabetical ordering by primary source path!
    # Keep ONLY the short root overview at index 0; sort all remaining 59 cards alphabetically by path.
    root_mod = all_mods[0]
    other_mods = sorted(all_mods[1:], key=lambda m: str(m["sort_key"]))
    ordered_for_b1 = [root_mod] + other_mods

    # Track byte offsets of all active invariant/dataflow cards inside alphabetical AGENTS.md
    card_offsets: dict[str, dict[str, int]] = {}
    if condition == "B1_full_scale_alpha":
        header = f"# Repository Full-Scale Architectural Guide ({len(ordered_for_b1)} Subsystems, Sorted by Source Path)\n\n"
        agents_md = wt_local / "AGENTS.md"
        existing = agents_md.read_text(encoding="utf-8") + "\n\n---\n\n" if agents_md.is_file() else ""
        buf = existing + header
        for rank, m in enumerate(ordered_for_b1):
            offset = len(buf)
            if m["view"] in ("invariants", "dataflow", "subsystem") and m["id"] != "root":
                card_offsets[str(m["id"])] = {"rank": rank, "char_offset": offset}
            buf += str(m["content"]).strip() + "\n\n"
        agents_md.write_text(buf, encoding="utf-8")
    elif condition == "C3_full_scale_v013":
        rl_dir = wt_local / ".repolattice"
        docs_dir = rl_dir / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        lines: list[str] = [
            "[lattice]",
            f"tracked_globs = {json.dumps(list(spec['tracked_globs']))}",
            f"exclude_globs = {json.dumps(list(spec['exclude_globs']))}",
            "",
            "[constraints]",
            "require_full_coverage = true",
            "align_to_directories = false",
            "disjoint_within_view = true",
            "max_views = 4",
            "max_modules_per_file = 6",
            "max_doc_lines = 60",
            "",
        ]
        for m in all_mods:
            mod_id = str(m["id"])
            doc_rel = f"docs/{mod_id}.md"
            (rl_dir / doc_rel).write_text(str(m["content"]).strip() + "\n", encoding="utf-8")
            lines.extend(
                [
                    "[[modules]]",
                    f"id = {json.dumps(mod_id)}",
                    f"name = {json.dumps(str(m['name']))}",
                    f"view = {json.dumps(str(m['view']))}",
                    f"parent = {json.dumps(str(m['parent']))}",
                    f"globs = {json.dumps(list(m['globs']))}",
                    f"doc = {json.dumps(doc_rel)}",
                    f"sync_on_write = {'false' if m.get('sync_on_write') is False else 'true'}",
                    "",
                ]
            )
        (rl_dir / "lattice.toml").write_text("\n".join(lines), encoding="utf-8")
        agents_dir = wt_local / ".agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        (agents_dir / "hooks.json").write_text(s3.HOOKS_JSON_CONTENT + "\n", encoding="utf-8")
    else:
        raise ValueError(f"Unknown condition: {condition}")

    return {
        "total_cards": len(all_mods),
        "total_doc_lines": total_lines,
        "total_doc_chars": total_chars,
        "active_card_alpha_offsets": card_offsets,
    }


def validate_all() -> int:
    seen_repos: set[str] = set()
    ok = True
    tasks_by_id = {t.task_id: t for t in s2v2.ALL_20_TASKS}
    for tid in TARGET_TASK_IDS:
        t = tasks_by_id[tid]
        if t.repo_slug in seen_repos:
            continue
        seen_repos.add(t.repo_slug)
        wt_name = f"val_e3v2_{t.repo_slug}"
        wt_remote = f"/exp/worktrees/{wt_name}"
        s2._prepare_remote_worktree(t.repo_slug, wt_remote)
        list(Path("/mnt/exp/worktrees").iterdir())
        wt_local = Path("/mnt/exp/worktrees") / wt_name
        try:
            st_b1 = setup_exp3_v2("B1_full_scale_alpha", wt_local, t.repo_slug)
            st_c3 = setup_exp3_v2("C3_full_scale_v013", wt_local, t.repo_slug)
            issues = validate_lattice(wt_local)
            print(
                f"  {t.repo_slug:26s} | cards={st_c3['total_cards']} | lines={st_c3['total_doc_lines']:4d} "
                f"| chars={st_c3['total_doc_chars']:6d} | validate={'PASS' if not issues else 'FAIL ' + str(issues[:2])}",
                flush=True,
            )
            for cid, info in st_b1["active_card_alpha_offsets"].items():
                print(f"     alpha offset: {cid:38s} -> rank={info['rank']:2d}/60, char={info['char_offset']:6d}", flush=True)
            if issues:
                ok = False
        finally:
            s2.run_ssh(f"git -C /exp/repos/{t.repo_slug} worktree remove --force {wt_remote}")
    return 0 if ok else 1


def run_one(condition: str, task: s2.MegaTask, out_dir: Path) -> dict:
    rec_path = out_dir / f"{task.task_id}.json"
    if rec_path.is_file():
        return json.loads(rec_path.read_text(encoding="utf-8"))

    wt_name = f"e3v2_{condition}_{task.task_id}"
    wt_remote = f"/exp/worktrees/{wt_name}"
    base_repo = f"/exp/repos/{task.repo_slug}"
    s2._prepare_remote_worktree(task.repo_slug, wt_remote)
    list(Path("/mnt/exp/worktrees").iterdir())
    wt_local = Path("/mnt/exp/worktrees") / wt_name

    doc_stats = setup_exp3_v2(condition, wt_local, task.repo_slug)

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

    tr_dst = out_dir / f"{task.task_id}.transcript.jsonl"
    tr_metrics = s2.parse_transcript_metrics(conv_id, tr_dst) if conv_id else {}
    doc_reads = tr_metrics.get("repolattice_docs_read") or []

    patch_r = s2.run_ssh(f"git -C {wt_remote} diff -- ':!.repolattice' ':!.agents' ':!AGENTS.md'")
    (out_dir / f"{task.task_id}.patch").write_text(patch_r.stdout, encoding="utf-8")

    # Evaluate DIRECTLY inside live worktree (preserves all untracked newly created files!)
    eval_res = s2.evaluate_split_worktree(task, wt_name)
    s2.run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")

    rec = {
        "condition": condition,
        "task_id": task.task_id,
        "repo": task.repo_name,
        "doc_stats": doc_stats,
        "conversation_id": conv_id,
        "agy_returncode": proc.returncode,
        "wall_seconds": wall_s,
        "usage": usage,
        "transcript_metrics": tr_metrics,
        "repolattice_docs_read": doc_reads,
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
        f"[E3V2 {condition:19s}] {task.task_id:45s} -> {tag:4s} "
        f"(c={int(rec['core_passed'])} i={int(rec['invariant_passed'])}) | {wall_s:5.1f}s | "
        f"cache={usage.get('cache_read_tokens', 0)//1000:4d}k | docs={len(doc_reads)}",
        flush=True,
    )
    return rec


def run_all(workers: int = 6) -> int:
    base_out = Path.home() / "data" / "4-repolattice" / "stage3_exp3_v2"
    tasks_by_id = {t.task_id: t for t in s2v2.ALL_20_TASKS}
    tasks = [tasks_by_id[tid] for tid in TARGET_TASK_IDS]
    jobs = [(cond, t) for cond in ("B1_full_scale_alpha", "C3_full_scale_v013") for t in tasks]
    for cond in ("B1_full_scale_alpha", "C3_full_scale_v013"):
        (base_out / cond).mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_one, cond, t, base_out / cond) for cond, t in jobs]
        for f in as_completed(futs):
            results.append(f.result())

    (base_out / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--validate"
    if cmd == "--validate":
        raise SystemExit(validate_all())
    if cmd == "--run":
        w = int(sys.argv[2]) if len(sys.argv) > 2 else 6
        raise SystemExit(run_all(workers=w))
    raise SystemExit(f"Unknown command: {cmd}")
