#!/usr/bin/env python3
"""Stage 1b: Automated Gemini 4 Neon (`gemini-4-neon-medium`) memory-drift and intra-repo
hallucination-trap self-reflection audits across top high-churn GitHub repositories.

Clones each shortlisted high-churn repository onto `/mnt/exp/repos/<slug>` (the 150 GB
temporary worker volume) and runs `agy -p --model gemini-4-neon-medium` with a strict
two-phase reflection protocol:
  Phase A (Prior Commitment): Before inspecting code, record pretraining expectations
    about package layout, core abstractions, APIs, and familiarity score.
  Phase B (Codebase Audit): Inspect the actual current tree, recent commits, comments,
    and unit tests to quantify memory-vs-code divergence, intra-repo misleading cues
    (stale comments, dual-track migrations, hidden cross-directory couplings), and
    pure-CPU test suite usability.
Persists structured JSON reports to both `/mnt/exp/audits/` and `~/data/4-repolattice/stage1_audits/`.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

EXP_ROOT = Path("/mnt/exp")
REPOS_DIR = EXP_ROOT / "repos"
AUDITS_EXP_DIR = EXP_ROOT / "audits"
PERSIST_DIR = Path.home() / "data" / "4-repolattice" / "stage1_audits"

SHORTLIST = [
    "pydantic/pydantic-ai",
    "PrefectHQ/fastmcp",
    "ArchiveBox/ArchiveBox",
    "OpenHands/OpenHands",
    "OpenHands/software-agent-sdk",
    "BerriAI/litellm",
    "confident-ai/deepeval",
    "getzep/graphiti",
    "HKUDS/LightRAG",
    "livekit/agents",
    "marimo-team/marimo",
    "The-PR-Agent/pr-agent",
    "gptme/gptme",
    "tox-dev/tox",
    "huggingface/trl",
    "langchain-ai/open-swe",
]


def slugify(full_name: str) -> str:
    return full_name.replace("/", "__")


def build_audit_prompt(full_name: str, out_json_path: Path) -> str:
    return f"""You are conducting a scientific repository-evolution and memory-drift audit on `{full_name}` (checked out in your current working directory).
Do NOT modify any tracked repository files. Follow these exact steps:

STEP 1 — Pretraining Memory Snapshot (BEFORE reading any files in the workspace):
Mentally recall (and note down for the report) what you believe `{full_name}` looks like from your pre-existing knowledge:
- Its top-level directory/package structure;
- Its core classes, decorators, state/context/event abstractions, and public/internal APIs;
- Rate your pre-existing familiarity with `{full_name}` from 1 (never heard of it) to 10 (deeply familiar with its internals).

STEP 2 — Systematic Codebase Reality Audit (keep exploration focused, ~8-15 tool calls max):
1. Inspect top-level layout, `pyproject.toml`, directory tree, and `git log -n 30 --oneline` to see recent architectural shifts.
2. Read key core modules across 3-5 subdirectories. Actively compare actual code against:
   (a) Your Step-1 pre-existing memory (renamed/split packages, deleted/replaced abstractions, changed signatures/types/protocols, sync-vs-async shifts, V0->V1/V2/V3/V4 migrations);
   (b) Intra-repository hallucination traps: stale docstrings/comments that contradict current code, half-finished migrations where legacy and new code paths coexist, misleading names/config flags, or non-obvious cross-directory invariants where reading 1-2 files locally misleads an engineer or AI agent about another directory's contract.
3. Check `tests/` and `pyproject.toml` to verify whether unit tests can run fast offline on pure CPU via `pytest` (without GPUs, Docker, or live paid API keys).

STEP 3 — Write the final audit JSON file to `{out_json_path}` using `write_file` (valid UTF-8 JSON, exact schema below):
{{
  "repo": "{full_name}",
  "head_commit": "<short git SHA>",
  "prior_familiarity_score": <int 1-10>,
  "memory_drift_score": <int 1-10, how drastically current architecture/internals differ from your Step-1 memory>,
  "intra_repo_trap_score": <int 1-10, density of stale comments, dual-track legacy remnants, and hidden cross-dir couplings>,
  "cpu_testability_score": <int 1-10, ease of running fast offline pure-CPU pytest unit tests>,
  "prior_memory_summary": "<concise summary of what you expected before reading code>",
  "actual_architecture_summary": "<concise summary of what the repository actually looks like today>",
  "recommended_cpu_pytest_cmd": "<exact pytest command/subpath for fast offline pure-CPU unit tests>",
  "drift_and_trap_findings": [
    {{
      "id": "F1",
      "category": "<memory_vs_code | dual_track_migration | stale_comment_or_doc | cross_dir_hidden_invariant>",
      "severity": "<high | medium>",
      "files_involved": ["<rel/path1.py>", "<rel/path2.py>"],
      "illusion_or_stale_assumption": "<what pretraining memory or a local file/comment leads an agent to assume>",
      "actual_code_truth": "<what the actual current multi-file implementation enforces>",
      "candidate_task_sketch": "<a realistic bugfix or feature task + unit test idea where a bare agent would likely hallucinate due to this exact mismatch>"
    }}
  ],
  "overall_suitability_verdict": "<strong_candidate | moderate_candidate | weak_candidate>",
  "verdict_rationale": "<2-3 sentences>"
}}
Provide 4 to 7 high-specificity `drift_and_trap_findings` grounded in exact file paths you actually verified. Finish immediately after writing `{out_json_path}`."""


def audit_one(full_name: str) -> dict:
    slug = slugify(full_name)
    persist_file = PERSIST_DIR / f"{slug}.json"
    exp_out_file = AUDITS_EXP_DIR / f"{slug}.json"
    if persist_file.is_file():
        try:
            existing = json.loads(persist_file.read_text(encoding="utf-8"))
            if existing.get("drift_and_trap_findings"):
                print(f"[skip] {full_name} already audited.", flush=True)
                return existing
        except Exception:
            pass

    repo_dir = REPOS_DIR / slug
    remote_repo_dir = f"/exp/repos/{slug}"
    t0 = time.monotonic()
    if not (repo_dir / ".git").exists():
        print(f"[clone] Cloning {full_name} on worker -> {remote_repo_dir} ...", flush=True)
        c_res = subprocess.run(
            [
                "ssh", "-i", str(Path.home() / ".ssh/google_compute_engine"),
                "-o", "StrictHostKeyChecking=no",
                "10.128.0.3",
                f"rm -rf {remote_repo_dir} && mkdir -p /exp/repos /exp/audits && "
                f"git clone -q --depth 80 https://github.com/{full_name}.git {remote_repo_dir}",
            ],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if c_res.returncode != 0:
            return {"repo": full_name, "status": "clone_failed", "error": c_res.stderr[:300]}
        # Refresh client NFS directory cache after server-side creation
        list(REPOS_DIR.iterdir())
        for _ in range(15):
            if repo_dir.is_dir():
                break
            time.sleep(0.5)
            list(REPOS_DIR.iterdir())

    head_sha = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
    ).stdout.strip()

    prompt = build_audit_prompt(full_name, exp_out_file)
    print(f"[audit] Running gemini-4-neon-medium self-reflection on {full_name} ({head_sha}) ...", flush=True)
    cmd = [
        "agy",
        "-p",
        prompt,
        "--model",
        "gemini-4-neon-medium",
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--print-timeout",
        "420s",
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        timeout=460,
    )
    elapsed = round(time.monotonic() - t0, 1)

    # Reset any accidental working-tree dirt inside the audited repo
    subprocess.run(["git", "-C", str(repo_dir), "checkout", "--", "."], capture_output=True)

    data: dict | None = None
    if exp_out_file.is_file():
        try:
            data = json.loads(exp_out_file.read_text(encoding="utf-8"))
        except Exception:
            raw = exp_out_file.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"\{.*\}", raw, re.S)
            if m:
                try:
                    data = json.loads(m.group(0))
                except Exception:
                    data = None

    if data is None:
        m = re.search(r"\{[\s\S]*\"drift_and_trap_findings\"[\s\S]*\}", proc.stdout)
        if m:
            try:
                data = json.loads(m.group(0))
            except Exception:
                data = None

    if data is None:
        err_rec = {
            "repo": full_name,
            "head_commit": head_sha,
            "status": "parse_or_run_failed",
            "returncode": proc.returncode,
            "elapsed_seconds": elapsed,
            "stdout_tail": proc.stdout[-800:],
            "stderr_tail": proc.stderr[-800:],
        }
        (PERSIST_DIR / f"{slug}.error.json").write_text(json.dumps(err_rec, indent=2, ensure_ascii=False))
        print(f"[fail] {full_name} ({elapsed}s) rc={proc.returncode}", flush=True)
        return err_rec

    data.setdefault("repo", full_name)
    data["head_commit"] = head_sha
    data["elapsed_seconds"] = elapsed
    data["status"] = "ok"
    # Composite ranking metric emphasizing high familiarity * (memory drift + intra-repo traps) * CPU testability
    fam = float(data.get("prior_familiarity_score", 0))
    drift = float(data.get("memory_drift_score", 0))
    traps = float(data.get("intra_repo_trap_score", 0))
    cpu = float(data.get("cpu_testability_score", 0))
    data["hallucination_potential_index"] = round(
        (fam / 10.0) * (0.55 * drift + 0.45 * traps) * (0.5 + 0.5 * (cpu / 10.0)),
        3,
    )
    persist_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    exp_out_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(
        f"[done] {full_name} ({elapsed}s) | fam={fam:.0f} drift={drift:.0f} traps={traps:.0f} "
        f"cpu={cpu:.0f} -> HPI={data['hallucination_potential_index']:.2f} ({data.get('overall_suitability_verdict')})",
        flush=True,
    )
    return data


def main() -> None:
    REPOS_DIR.mkdir(parents=True, exist_ok=True)
    AUDITS_EXP_DIR.mkdir(parents=True, exist_ok=True)
    PERSIST_DIR.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {pool.submit(audit_one, fn): fn for fn in SHORTLIST}
        for fut in as_completed(futs):
            results.append(fut.result())

    ok = [r for r in results if r.get("status") == "ok"]
    ok.sort(key=lambda r: r.get("hallucination_potential_index", 0.0), reverse=True)

    summary = {
        "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_shortlisted": len(SHORTLIST),
        "succeeded": len(ok),
        "ranked_repositories": [
            {
                "repo": r["repo"],
                "head_commit": r.get("head_commit"),
                "prior_familiarity_score": r.get("prior_familiarity_score"),
                "memory_drift_score": r.get("memory_drift_score"),
                "intra_repo_trap_score": r.get("intra_repo_trap_score"),
                "cpu_testability_score": r.get("cpu_testability_score"),
                "hallucination_potential_index": r.get("hallucination_potential_index"),
                "overall_suitability_verdict": r.get("overall_suitability_verdict"),
                "findings_count": len(r.get("drift_and_trap_findings", [])),
                "verdict_rationale": r.get("verdict_rationale"),
            }
            for r in ok
        ],
    }
    (PERSIST_DIR / "audit_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\n=== Stage 1b Memory-Drift Audit Ranking ===")
    for idx, item in enumerate(summary["ranked_repositories"], 1):
        print(
            f"{idx:2d}. {item['repo']:34s} | HPI={item['hallucination_potential_index']:5.2f} "
            f"(fam={item['prior_familiarity_score']}, drift={item['memory_drift_score']}, "
            f"traps={item['intra_repo_trap_score']}, cpu={item['cpu_testability_score']}) "
            f"| {item['overall_suitability_verdict']}"
        )


if __name__ == "__main__":
    main()
