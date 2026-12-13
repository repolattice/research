#!/usr/bin/env python3
"""Run Experiment 1 v2:
1. Evaluate M15-M20 across all 6 conditions (`B0_bare`, `C2_sem_tree`, `C1_dir_tree`,
   `C3_multi_view`, `C4_overlap_dag`, `B1_monolithic_agents_md`), storing results alongside
   M01-M14 in `~/data/4-repolattice/stage3_exp1/<condition>/`.
2. Also supports `--refresh-c3-v013` to run `C3_multi_view` with `repolattice v0.1.3`
   (`sync_on_write = false` on root overview + specificity-first ordering + Stop fast-path)
   into `~/data/4-repolattice/stage3_exp1/C3_multi_view_v013/` for all 20 tasks (or any subset).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys
import time

import stage2_mega_tasks as s2
import stage2_mega_tasks_v2 as s2v2
import stage3_experiments as s3


def run_one_task_cond(condition: str, task: s2.MegaTask, out_dir: Path, setup_cond: str | None = None) -> dict:
    rec_path = out_dir / f"{task.task_id}.json"
    if rec_path.is_file():
        return json.loads(rec_path.read_text(encoding="utf-8"))

    actual_setup = setup_cond or condition
    wt_name = f"e1v2_{condition}_{task.task_id}"
    wt_remote = f"/exp/worktrees/{wt_name}"
    base_repo = f"/exp/repos/{task.repo_slug}"
    s2._prepare_remote_worktree(task.repo_slug, wt_remote)
    list(Path("/mnt/exp/worktrees").iterdir())
    wt_local = Path("/mnt/exp/worktrees") / wt_name

    s3.setup_condition(actual_setup, wt_local, task.repo_slug)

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
    num_turns = int(parsed.get("num_turns") or 0)

    tr_dst = out_dir / f"{task.task_id}.transcript.jsonl"
    tr_metrics = s2.parse_transcript_metrics(conv_id, tr_dst) if conv_id else {}

    patch_r = s2.run_ssh(
        f"cd {wt_remote} && git status --short && echo '---DIFF---' && "
        f"git diff HEAD -- . ':!.repolattice' ':!.agents' ':!AGENTS.md'"
    )
    (out_dir / f"{task.task_id}.patch").write_text(patch_r.stdout, encoding="utf-8")

    eval_res = s2.evaluate_split_worktree(task, wt_name)
    s2.run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")

    rec = {
        "condition": condition,
        "task_id": task.task_id,
        "repo": task.repo_name,
        "total_loc": task.total_loc,
        "prod_files": task.prod_files,
        "trap_category": task.trap_category,
        "finding_ref": task.finding_ref,
        "status": "PASS" if eval_res["full_passed"] else ("FLAW" if eval_res["flawed_artifact"] else "FAIL"),
        "conversation_id": conv_id,
        "agy_returncode": proc.returncode,
        "agent_seconds": wall_s,
        "agy_usage": usage,
        "agy_num_turns": num_turns,
        "eval": eval_res,
        "trajectory": tr_metrics,
    }
    rec_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    docs_n = len(tr_metrics.get("repolattice_docs_read") or [])
    tools_n = tr_metrics.get("tool_calls_total", 0)
    cache_k = usage.get("cache_read_tokens", 0) / 1000.0
    print(
        f"[{condition:23s}] {task.task_id:45s} -> {rec['status']:4s} "
        f"(c={int(eval_res['core_passed'])} i={int(eval_res['invariant_passed'])} rc={proc.returncode}) | "
        f"{wall_s:5.1f}s | tools={tools_n:2d} | cache={cache_k:5.0f}k | docs={docs_n}",
        flush=True,
    )
    return rec


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "--m15-m20"
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    base_out = Path.home() / "data" / "4-repolattice" / "stage3_exp1"

    jobs: list[tuple[str, s2.MegaTask, Path, str | None]] = []
    if mode == "--m15-m20":
        conds = ["B0_bare", "C2_sem_tree", "C1_dir_tree", "C3_multi_view", "C4_overlap_dag", "B1_monolithic_agents_md"]
        for c in conds:
            d = base_out / c
            d.mkdir(parents=True, exist_ok=True)
            for t in s2v2.EXTRA_TASKS:
                jobs.append((c, t, d, None))
    elif mode == "--c3-v013-all":
        d = base_out / "C3_multi_view_v013"
        d.mkdir(parents=True, exist_ok=True)
        for t in s2v2.ALL_20_TASKS:
            jobs.append(("C3_multi_view_v013", t, d, "C3_multi_view"))
    else:
        raise SystemExit(f"Unknown mode: {mode}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_one_task_cond, c, t, d, sc) for c, t, d, sc in jobs]
        for f in as_completed(futs):
            f.result()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
