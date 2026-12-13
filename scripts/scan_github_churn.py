#!/usr/bin/env python3
"""Stage 1a: Large-scale GitHub repository discovery and 30-day architectural churn scan.

Queries GitHub Search API across multiple star tiers and ecosystems to collect hundreds of
well-known software repositories (strong pretraining presence), then runs fast blobless
30-day git tree history analysis to measure core architectural instability vs. framework stability.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

OUT_DIR = Path.home() / "data" / "4-repolattice" / "stage1_scan"
SINCE_CLONE = "2026-11-08"
SINCE_LOG = "2026-11-12T00:00:00Z"

CODE_EXTS = {".py", ".rs", ".ts", ".tsx", ".js", ".go"}
NON_CORE_PREFIXES = (
    "docs/", "doc/", "website/", "site/", "examples/", "example/",
    "benchmarks/", "benchmark/", "cookbook/", "tutorials/", "tutorial/",
    "notebooks/", "scripts/release", ".github/", ".vscode/", ".agents/",
    "third_party/", "vendor/", "node_modules/", "dist/", "build/",
)
EXCLUDED_NAME_PATTERNS = re.compile(
    r"(awesome|tutorial|cookbook|course|roadmap|interview|leetcode|papers|books|"
    r"cheatsheet|list|collection|guide|100-days|free-programming|public-apis|"
    r"system-design-primer|coding-interview|project-based-learning|algo)",
    re.IGNORECASE,
)
GPU_HEAVY_PATTERNS = re.compile(
    r"(cuda|triton-lang|flash-attention|cutlass|megatron|deepspeed|xformers|bitsandbytes|tensorrt)",
    re.IGNORECASE,
)
REFACTOR_MSG_RE = re.compile(
    r"\b(refactor|rewrite|migrate|migration|deprecate|breaking|overhaul|restructure|"
    r"decouple|unify|consolidate|split|move|rename|remove legacy|drop support|v[1-9]\b|sdk)\b",
    re.IGNORECASE,
)


def is_test_path(path: str) -> bool:
    low = path.lower()
    parts = low.split("/")
    if any(p in {"test", "tests", "__tests__", "testing", "e2e"} for p in parts[:-1]):
        return True
    name = parts[-1]
    return (
        name.startswith("test_")
        or name.endswith(("_test.py", "_test.go", "_test.rs", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx", ".test.js"))
    )


def is_core_code(path: str) -> bool:
    low = path.lower()
    if any(low.startswith(pref) for pref in NON_CORE_PREFIXES):
        return False
    if is_test_path(path):
        return False
    ext = os.path.splitext(low)[1]
    return ext in CODE_EXTS


def core_module_dir(path: str) -> str:
    parts = path.split("/")
    if len(parts) <= 1:
        return "."
    if parts[0] in {"src", "lib", "pkg", "packages", "crates", "libs", "python"} and len(parts) >= 3:
        return "/".join(parts[:3])
    return "/".join(parts[: min(2, len(parts) - 1)])


def gh_search_repos(query: str, sort: str = "updated", per_page: int = 100) -> list[dict]:
    cmd = [
        "gh", "api", "-X", "GET", "search/repositories",
        "-f", f"q={query}",
        "-f", f"sort={sort}",
        "-f", "order=desc",
        "-f", f"per_page={per_page}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True)
    data = json.loads(proc.stdout)
    return data.get("items", [])


def collect_candidates() -> list[dict]:
    queries: list[tuple[str, str]] = [
        # Top famous repositories sorted by stars across buckets (strongest pretraining priors)
        ("language:Python stars:3000..8000 pushed:>=2026-11-25 created:<2025-07-01 archived:false", "stars"),
        ("language:Python stars:8001..20000 pushed:>=2026-11-25 created:<2025-07-01 archived:false", "stars"),
        ("language:Python stars:20001..60000 pushed:>=2026-11-25 created:<2025-07-01 archived:false", "stars"),
        ("language:Python stars:>60000 pushed:>=2026-11-25 created:<2025-07-01 archived:false", "stars"),
        # Recently active Python repositories across buckets
        ("language:Python stars:3000..8000 pushed:>=2026-12-05 created:<2025-07-01 archived:false", "updated"),
        ("language:Python stars:8001..25000 pushed:>=2026-12-05 created:<2025-07-01 archived:false", "updated"),
        ("language:Python stars:4000..60000 pushed:>=2026-11-25 created:<2025-07-01 topic:llm archived:false", "stars"),
        ("language:Python stars:3000..60000 pushed:>=2026-11-25 created:<2025-07-01 topic:agents archived:false", "stars"),
        ("language:Python stars:3000..60000 pushed:>=2026-11-25 created:<2025-07-01 topic:mcp archived:false", "stars"),
        # Famous TypeScript & Rust frameworks sorted by stars
        ("language:TypeScript stars:8000..60000 pushed:>=2026-12-01 created:<2025-07-01 topic:ai archived:false", "stars"),
        ("language:Rust stars:6000..60000 pushed:>=2026-12-01 created:<2025-07-01 archived:false", "stars"),
    ]
    by_name: dict[str, dict] = {}
    for idx, (q, sort_by) in enumerate(queries, 1):
        items = gh_search_repos(q, sort=sort_by, per_page=100)
        print(f"[search {idx}/{len(queries)} sort={sort_by}] got {len(items)} items for: {q}", flush=True)
        for it in items:
            full_name = it["full_name"]
            if full_name in by_name:
                continue
            desc = it.get("description") or ""
            if EXCLUDED_NAME_PATTERNS.search(full_name) or EXCLUDED_NAME_PATTERNS.search(desc):
                continue
            if GPU_HEAVY_PATTERNS.search(full_name):
                continue
            # Skip gargantuan >500MB git repos or empty repos
            size_kb = it.get("size") or 0
            if size_kb < 500 or size_kb > 450_000:
                continue
            by_name[full_name] = {
                "full_name": full_name,
                "html_url": it["html_url"],
                "language": it.get("language"),
                "stars": it.get("stargazers_count", 0),
                "size_kb": size_kb,
                "created_at": it.get("created_at"),
                "pushed_at": it.get("pushed_at"),
                "description": desc[:240],
                "topics": it.get("topics", []),
            }
        time.sleep(0.4)
    return list(by_name.values())


def analyze_repo(meta: dict) -> dict:
    full_name = meta["full_name"]
    tmp_dir = tempfile.mkdtemp(prefix="rl_scan_", dir="/tmp")
    try:
        clone_cmd = [
            "git", "clone", "-q", "--bare",
            "--filter=blob:none",
            f"--shallow-since={SINCE_CLONE}",
            f"https://github.com/{full_name}.git",
            tmp_dir,
        ]
        res = subprocess.run(clone_cmd, capture_output=True, text=True, timeout=45)
        if res.returncode != 0:
            return {**meta, "status": "clone_failed", "error": res.stderr.strip()[:200]}

        # 1. Inspect current HEAD tree
        ls_res = subprocess.run(
            ["git", "-C", tmp_dir, "ls-tree", "-r", "--name-only", "HEAD"],
            capture_output=True, text=True, timeout=20,
        )
        if ls_res.returncode != 0:
            return {**meta, "status": "empty_or_shallow_head"}

        all_files = [line for line in ls_res.stdout.splitlines() if line]
        core_files = [f for f in all_files if is_core_code(f)]
        test_files = [f for f in all_files if is_test_path(f)]
        core_dirs = {core_module_dir(f) for f in core_files}

        if len(core_files) < 50 or len(test_files) < 10 or len(core_dirs) < 4:
            return {
                **meta,
                "status": "filtered_size_or_tests",
                "total_files": len(all_files),
                "total_core_files": len(core_files),
                "total_test_files": len(test_files),
                "core_dir_count": len(core_dirs),
            }

        # 2. Inspect 30-day commit tree history (pure tree objects, zero blob downloads!).
        # CRITICAL: `--min-parents=1 --max-parents=1` excludes both merge commits AND 0-parent
        # shallow-clone graft boundary commits (which `--no-merges` alone includes as +all_files).
        log_res = subprocess.run(
            [
                "git", "-C", tmp_dir, "log",
                f"--since={SINCE_LOG}",
                "--min-parents=1",
                "--max-parents=1",
                "--raw",
                "--format=COMMIT:%H\t%s",
            ],
            capture_output=True, text=True, timeout=30,
        )
        commits_30d = 0
        code_commits_30d = 0
        cross_dir_commits_30d = 0
        wide_refactor_commits_30d = 0
        refactor_msg_commits_30d = 0
        test_cochange_commits_30d = 0

        touched_core: set[str] = set()
        added_core: set[str] = set()
        deleted_core: set[str] = set()
        touched_dirs_30d: set[str] = set()
        sample_refactor_subjects: list[str] = []

        cur_subject = ""
        cur_core_files: set[str] = set()
        cur_core_dirs: set[str] = set()
        cur_has_test = False
        in_commit = False

        def flush_commit() -> None:
            nonlocal code_commits_30d, cross_dir_commits_30d, wide_refactor_commits_30d
            nonlocal refactor_msg_commits_30d, test_cochange_commits_30d
            if not in_commit:
                return
            is_ref_msg = bool(REFACTOR_MSG_RE.search(cur_subject))
            if cur_core_files:
                code_commits_30d += 1
                if is_ref_msg:
                    refactor_msg_commits_30d += 1
                    if len(sample_refactor_subjects) < 8 and len(cur_core_dirs) >= 2:
                        sample_refactor_subjects.append(cur_subject[:120])
                if len(cur_core_dirs) >= 2:
                    cross_dir_commits_30d += 1
                if len(cur_core_dirs) >= 3 and len(cur_core_files) >= 4:
                    wide_refactor_commits_30d += 1
                if len(cur_core_files) >= 2 and cur_has_test:
                    test_cochange_commits_30d += 1

        for line in log_res.stdout.splitlines():
            if line.startswith("COMMIT:"):
                flush_commit()
                in_commit = True
                commits_30d += 1
                parts = line[7:].split("\t", 1)
                cur_subject = parts[1] if len(parts) > 1 else ""
                cur_core_files = set()
                cur_core_dirs = set()
                cur_has_test = False
            elif line.startswith(":") and "\t" in line:
                meta_part, path_part = line.split("\t", 1)
                status = meta_part.split()[-1][0]
                path = path_part.split("\t")[-1]
                if is_test_path(path):
                    cur_has_test = True
                elif is_core_code(path):
                    cur_core_files.add(path)
                    mdir = core_module_dir(path)
                    cur_core_dirs.add(mdir)
                    touched_core.add(path)
                    touched_dirs_30d.add(mdir)
                    if status == "A":
                        added_core.add(path)
                    elif status == "D":
                        deleted_core.add(path)
        flush_commit()

        n_core = len(core_files)
        churn_frac = len(touched_core) / n_core
        turnover_frac = (len(added_core) + len(deleted_core)) / n_core
        dir_active_frac = len(touched_dirs_30d) / len(core_dirs)

        # Architectural instability score: rewards genuine cross-directory structural
        # remodeling (file additions/deletions/moves across core dirs + wide multi-dir commits
        # + high fraction of core codebase touched), penalizing stable frameworks with isolated leaf edits.
        instability_score = (
            35.0 * min(turnover_frac, 0.60)
            + 25.0 * min(churn_frac, 0.80)
            + 12.0 * min(dir_active_frac, 1.0)
            + 4.5 * math.log1p(wide_refactor_commits_30d)
            + 3.0 * math.log1p(cross_dir_commits_30d)
            + 2.5 * math.log1p(refactor_msg_commits_30d)
            + 2.0 * math.log1p(min(len(added_core), len(deleted_core)))
        )

        # Classify stability vs rapid framework evolution
        is_framework_churning = (
            code_commits_30d >= 20
            and cross_dir_commits_30d >= 8
            and (wide_refactor_commits_30d >= 3 or (len(added_core) >= 5 and len(deleted_core) >= 3))
            and (churn_frac >= 0.12 or len(touched_core) >= 60)
        )

        return {
            **meta,
            "status": "ok",
            "total_files": len(all_files),
            "total_core_files": n_core,
            "total_test_files": len(test_files),
            "core_dir_count": len(core_dirs),
            "commits_30d": commits_30d,
            "code_commits_30d": code_commits_30d,
            "cross_dir_commits_30d": cross_dir_commits_30d,
            "wide_refactor_commits_30d": wide_refactor_commits_30d,
            "refactor_msg_commits_30d": refactor_msg_commits_30d,
            "test_cochange_commits_30d": test_cochange_commits_30d,
            "unique_core_files_touched_30d": len(touched_core),
            "core_files_added_30d": len(added_core),
            "core_files_deleted_30d": len(deleted_core),
            "touched_dirs_30d": len(touched_dirs_30d),
            "core_churn_fraction_30d": round(churn_frac, 4),
            "structural_turnover_ratio_30d": round(turnover_frac, 4),
            "dir_active_fraction_30d": round(dir_active_frac, 4),
            "instability_score": round(instability_score, 3),
            "is_framework_churning": is_framework_churning,
            "sample_refactor_subjects": sample_refactor_subjects,
        }
    except Exception as exc:
        return {**meta, "status": "error", "error": f"{type(exc).__name__}: {exc}"[:200]}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    candidates = collect_candidates()
    print(f"Collected {len(candidates)} deduplicated GitHub repositories. Starting 30-day tree churn scan...", flush=True)
    (OUT_DIR / "raw_candidates.json").write_text(json.dumps(candidates, indent=2, ensure_ascii=False))

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(analyze_repo, c): c["full_name"] for c in candidates}
        for idx, fut in enumerate(as_completed(futs), 1):
            res = fut.result()
            results.append(res)
            if idx % 25 == 0 or idx == len(candidates):
                ok_cnt = sum(1 for r in results if r.get("status") == "ok")
                churn_cnt = sum(1 for r in results if r.get("is_framework_churning"))
                print(f"[{idx}/{len(candidates)}] analyzed ({ok_cnt} valid large testable repos, {churn_cnt} high-churn)", flush=True)

    ok_repos = [r for r in results if r.get("status") == "ok"]
    ok_repos.sort(key=lambda r: r["instability_score"], reverse=True)
    churning_repos = [r for r in ok_repos if r["is_framework_churning"]]
    stable_repos = [r for r in ok_repos if not r["is_framework_churning"]]

    summary = {
        "scan_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "window_since": SINCE_LOG,
        "elapsed_seconds": round(time.monotonic() - t0, 2),
        "total_candidates_discovered": len(candidates),
        "valid_large_testable_repos": len(ok_repos),
        "high_churn_survivors_count": len(churning_repos),
        "filtered_stable_framework_count": len(stable_repos),
        "top_high_churn": churning_repos[:40],
    }
    (OUT_DIR / "all_analyzed.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
    (OUT_DIR / "churn_ranking.json").write_text(json.dumps(ok_repos, indent=2, ensure_ascii=False))
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))

    print(f"\nDone in {summary['elapsed_seconds']}s: {len(candidates)} discovered -> "
          f"{len(ok_repos)} large testable -> {len(churning_repos)} high-churn survivors "
          f"({len(stable_repos)} stable frameworks eliminated).")
    print("\nTop 25 High-Churn Famous Repositories (Last 30 Days):")
    for rank, r in enumerate(churning_repos[:25], 1):
        print(
            f"{rank:2d}. {r['full_name']} ({r['language']}, {r['stars']}★) | "
            f"score={r['instability_score']:.1f} | core={r['total_core_files']} files ({r['core_dir_count']} dirs), "
            f"tests={r['total_test_files']} | 30d: {r['code_commits_30d']} code-commits, "
            f"cross-dir={r['cross_dir_commits_30d']}, wide={r['wide_refactor_commits_30d']}, "
            f"touched={r['unique_core_files_touched_30d']} ({r['core_churn_fraction_30d']*100:.1f}%), "
            f"+{r['core_files_added_30d']}/-{r['core_files_deleted_30d']}"
        )


if __name__ == "__main__":
    main()
