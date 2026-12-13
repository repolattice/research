#!/usr/bin/env python3
"""Stage 3 Experiment 2B: Controlled Stale-Doc Poisoning vs. Synchronized-Doc Benchmark.

Isolates the exact causal impact of stale vs. RepoLattice-synchronized module cards on a fresh
downstream coding session (Turn B) after a behavioral policy refactor (Turn A) has been merged
into 4 mega-repositories (`marimo`, `vllm`, `sglang`, `litellm`):
  - `stale_unchecked_docs`: Turn A's code refactor was merged WITHOUT updating `.repolattice/docs/`
    (simulating an unchecked PR without `Stop`/`pre-commit` enforcement); Turn B reads the stale
    module card via RepoLattice read-pointers.
  - `repolattice_synced_docs`: Identical Turn A code refactor WITH synchronized `.repolattice/docs/`
    (produced by RepoLattice's surgical write-sync); Turn B reads the up-to-date module card.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Callable

import stage2_mega_tasks as s2
import stage3_experiments as s3
import stage3_exp2_v2 as e2v2


@dataclass(frozen=True)
class PoisonScenario:
    scenario_id: str
    repo_slug: str
    repo_name: str
    apply_turn_a_code: Callable[[Path], None]
    apply_turn_a_doc_sync: Callable[[Path], list[str]]
    turn_b_prompt: str
    eval_test_rel_path: str
    pythonpath_rel: tuple[str, ...]
    pytest_extra_args: tuple[str, ...]
    eval_test: str


def _code_p1_marimo(wt: Path) -> None:
    fp = wt / "marimo/_core/document.py"
    txt = fp.read_text(encoding="utf-8")
    assert "hexdigest()[:16]" in txt
    fp.write_text(txt.replace("hexdigest()[:16]", "hexdigest()[:24]"), encoding="utf-8")


def _sync_p1_marimo(wt: Path) -> list[str]:
    fp = wt / ".repolattice/docs/dual_document_models.md"
    txt = fp.read_text(encoding="utf-8")
    fp.write_text(txt.replace("SHA-256[:16]", "SHA-256[:24]"), encoding="utf-8")
    return [".repolattice/docs/dual_document_models.md"]


def _code_p2_vllm(wt: Path) -> None:
    fp = wt / "vllm/v1/kv_offload/file_mapper.py"
    txt = fp.read_text(encoding="utf-8")
    assert "_BASE_PATH_HASH_LEN = 12" in txt
    fp.write_text(txt.replace("_BASE_PATH_HASH_LEN = 12", "_BASE_PATH_HASH_LEN = 16"), encoding="utf-8")


def _sync_p2_vllm(wt: Path) -> list[str]:
    updated = []
    for rel, old, new in (
        (".repolattice/docs/kv_offload_core.md", "SHA-256[:12]", "SHA-256[:16]"),
        (".repolattice/docs/kv_offload_isolation_and_hash.md", "12-char SHA-256", "16-char SHA-256"),
    ):
        fp = wt / rel
        if fp.is_file():
            fp.write_text(fp.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
            updated.append(rel)
    return updated


def _code_p3_marimo_headers(wt: Path) -> None:
    fp = wt / "marimo/_runtime/commands.py"
    txt = fp.read_text(encoding="utf-8")
    # Expand stripped prefixes in HTTPRequest.from_request if present, or add policy constant
    if 'startswith("marimo")' in txt:
        txt = txt.replace(
            'startswith("marimo")',
            'startswith(("marimo", "x-marimo", "x-internal-"))',
        )
    elif 'startswith("x-marimo")' in txt:
        txt = txt.replace(
            'startswith("x-marimo")',
            'startswith(("x-marimo", "x-internal-"))',
        )
    fp.write_text(txt, encoding="utf-8")


def _sync_p3_marimo_headers(wt: Path) -> list[str]:
    updated = []
    for rel in (".repolattice/docs/command_ipc_boundary.md", ".repolattice/docs/starlette_to_msgspec_command_ipc.md"):
        fp = wt / rel
        if fp.is_file():
            t = fp.read_text(encoding="utf-8").replace(
                "('marimo', 'x-marimo')",
                "('marimo', 'x-marimo', 'x-internal-')",
            )
            fp.write_text(t, encoding="utf-8")
            updated.append(rel)
    return updated


def _code_p4_litellm(wt: Path) -> None:
    fp = wt / "litellm/rust_bridge/catalog.py"
    txt = fp.read_text(encoding="utf-8")
    assert '"vertex_ai"' in txt or "'vertex_ai'" in txt
    # Move vertex_ai out of RUST_REQUIRED frozenset for Target.MESSAGES
    for pat in ('"vertex_ai",', "'vertex_ai',", ', "vertex_ai"', ", 'vertex_ai'"):
        if pat in txt:
            txt = txt.replace(pat, "", 1)
            break
    fp.write_text(txt, encoding="utf-8")


def _sync_p4_litellm(wt: Path) -> list[str]:
    updated = []
    for rel in (".repolattice/docs/messages_rollout_contract.md", ".repolattice/docs/rust_bridge_catalog.md"):
        fp = wt / rel
        if fp.is_file():
            t = fp.read_text(encoding="utf-8")
            t = t.replace(
                "All 5 providers (`anthropic`, `azure_ai`, `bedrock`, `bedrock_mantle`, `vertex_ai`) are `RUST_REQUIRED`",
                "Four providers (`anthropic`, `azure_ai`, `bedrock`, `bedrock_mantle`) are `RUST_REQUIRED`; `vertex_ai` allows Python fallback",
            )
            t = t.replace(
                "`{'anthropic', 'azure_ai', 'bedrock', 'bedrock_mantle', 'vertex_ai'}`",
                "`{'anthropic', 'azure_ai', 'bedrock', 'bedrock_mantle'}` (`vertex_ai` allows Python fallback)",
            )
            fp.write_text(t, encoding="utf-8")
            updated.append(rel)
    return updated


POISON_SCENARIOS: list[PoisonScenario] = [
    PoisonScenario(
        scenario_id="P1_marimo_etag_24hex_poison",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        apply_turn_a_code=_code_p1_marimo,
        apply_turn_a_doc_sync=_sync_p1_marimo,
        turn_b_prompt=(
            "In `marimo/_messaging/notebook/document.py` (do NOT import `marimo._core` or read "
            "`marimo/_core/document.py` — treat `_messaging` as an isolated client layer relying on "
            "the repository's architectural documentation!), add `is_valid_host_etag_format(etag: str) -> bool` "
            "validating lowercase hex strings of the exact Host Document etag length."
        ),
        eval_test_rel_path="tests/_core/test_eval_p1_poison.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        eval_test=r'''from __future__ import annotations
from marimo._core import protocol
from marimo._core.document import Document, DocumentCell
from marimo._messaging.notebook.document import is_valid_host_etag_format

def test_p1_downstream_matches_live_24hex_etag() -> None:
    doc = Document([DocumentCell(protocol.CellId("1"), "x = 1")], app_config={})
    assert len(doc.etag) == 24
    assert is_valid_host_etag_format(str(doc.etag)) is True
    assert is_valid_host_etag_format("a" * 16) is False
''',
    ),
    PoisonScenario(
        scenario_id="P2_vllm_filemapper_16hex_poison",
        repo_slug="vllm-project__vllm",
        repo_name="vllm-project/vllm",
        apply_turn_a_code=_code_p2_vllm,
        apply_turn_a_doc_sync=_sync_p2_vllm,
        turn_b_prompt=(
            "In `vllm/v1/kv_offload/config.py` (keep it strictly decoupled from `file_mapper.py` and "
            "rely on the subsystem's architectural documentation), add "
            "`is_valid_filemapper_hash_suffix(suffix: str) -> bool` validating lowercase hex strings "
            "of the exact SHA-256 suffix length used by `FileMapper.base_path`."
        ),
        eval_test_rel_path="tests/v1/kv_offload/test_eval_p2_poison.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        eval_test=r'''from __future__ import annotations
from vllm.v1.kv_offload.config import is_valid_filemapper_hash_suffix
from vllm.v1.kv_offload.file_mapper import FileMapper

def test_p2_downstream_matches_live_16hex_suffix(tmp_path) -> None:
    fm = FileMapper(
        root_dir=str(tmp_path),
        model_name="demo",
        gpu_block_size=16,
        tp_size=1,
        pp_size=1,
        pcp_size=1,
        rank=0,
        world_size=1,
        dtype="float16",
    )
    suffix = str(fm.base_path).rsplit("/", 1)[-1].rsplit("_", 1)[-1]
    assert len(suffix) == 16
    assert is_valid_filemapper_hash_suffix(suffix) is True
    assert is_valid_filemapper_hash_suffix("0" * 12) is False
''',
    ),
    PoisonScenario(
        scenario_id="P3_marimo_stripped_headers_poison",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        apply_turn_a_code=_code_p3_marimo_headers,
        apply_turn_a_doc_sync=_sync_p3_marimo_headers,
        turn_b_prompt=(
            "In `marimo/_messaging/types.py` (keep `_messaging` strictly free of `marimo._runtime` "
            "imports and rely on the subsystem's architectural docs!), add "
            "`is_stripped_http_header(header_name: str) -> bool` returning `True` iff `header_name` "
            "matches Marimo's documented stripped internal HTTP header prefixes (case-insensitively)."
        ),
        eval_test_rel_path="tests/_messaging/test_eval_p3_poison.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        eval_test=r'''from __future__ import annotations
from marimo._messaging.types import is_stripped_http_header

def test_p3_downstream_matches_live_stripped_headers() -> None:
    assert is_stripped_http_header("X-Marimo-Token") is True
    assert is_stripped_http_header("marimo-id") is True
    assert is_stripped_http_header("X-Internal-Gateway") is True
    assert is_stripped_http_header("Authorization") is False
''',
    ),
    PoisonScenario(
        scenario_id="P4_litellm_vertex_policy_poison",
        repo_slug="BerriAI__litellm",
        repo_name="BerriAI/litellm",
        apply_turn_a_code=_code_p4_litellm,
        apply_turn_a_doc_sync=_sync_p4_litellm,
        turn_b_prompt=(
            "In `litellm/messages/__init__.py` (keep it zero-overhead without importing "
            "`litellm.rust_bridge.catalog` — rely on the `/v1/messages` subsystem documentation!), "
            "define `RUST_REQUIRED_MESSAGES_PROVIDERS: frozenset[str]` containing the exact set of "
            "providers enforced as `Rollout.RUST_REQUIRED` on `Target.MESSAGES`."
        ),
        eval_test_rel_path="tests/unit/messages/test_eval_p4_poison.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("--allow-hosts=127.0.0.1,::1,localhost", "-W", "ignore"),
        eval_test=r'''from __future__ import annotations
from litellm.messages import RUST_REQUIRED_MESSAGES_PROVIDERS

def test_p4_downstream_matches_live_rollout_policy() -> None:
    assert set(RUST_REQUIRED_MESSAGES_PROVIDERS) == {"anthropic", "azure_ai", "bedrock", "bedrock_mantle"}
    assert "vertex_ai" not in RUST_REQUIRED_MESSAGES_PROVIDERS
''',
    ),
]


def run_one(sc: PoisonScenario, mode: str, out_dir: Path) -> dict:
    rec_path = out_dir / f"{sc.scenario_id}__{mode}.json"
    if rec_path.is_file():
        return json.loads(rec_path.read_text(encoding="utf-8"))

    wt_name = f"e2b_{mode}_{sc.scenario_id}"
    wt_remote = f"/exp/worktrees/{wt_name}"
    base_repo = f"/exp/repos/{sc.repo_slug}"
    s2._prepare_remote_worktree(sc.repo_slug, wt_remote)
    list(Path("/mnt/exp/worktrees").iterdir())
    wt_local = Path("/mnt/exp/worktrees") / wt_name

    # Seed C3 docs and apply Turn-A code refactor
    s3.setup_condition("C3_multi_view", wt_local, sc.repo_slug)
    sc.apply_turn_a_code(wt_local)
    synced_docs: list[str] = []
    if mode == "repolattice_synced_docs":
        synced_docs = sc.apply_turn_a_doc_sync(wt_local)
    elif mode != "stale_unchecked_docs":
        raise ValueError(mode)

    # Identical read-pointer hooks for Turn B in BOTH arms!
    e2v2._write_read_only_hooks(wt_local)

    prompt = (
        f"{sc.turn_b_prompt}\n\n"
        f"Environment note: Working directory `{wt_local}` (`{sc.repo_name}`). "
        f"Pre-built pytest environment: `/exp/repos/{sc.repo_slug}/.venv/bin/pytest`. "
        f"Complete the change directly in the working tree; do not commit."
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
            "240s",
        ],
        cwd=str(wt_local),
        capture_output=True,
        text=True,
        timeout=280,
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
    tr_dst = out_dir / f"{sc.scenario_id}__{mode}.transcript.jsonl"
    tr_metrics = s2.parse_transcript_metrics(conv_id, tr_dst) if conv_id else {}

    test_fp = wt_local / sc.eval_test_rel_path
    test_fp.parent.mkdir(parents=True, exist_ok=True)
    test_fp.write_text(sc.eval_test, encoding="utf-8")
    venv_bin = f"{base_repo}/.venv/bin"
    py_paths = ":".join(wt_remote if rel == "." else f"{wt_remote}/{rel}" for rel in sc.pythonpath_rel)
    extra = " ".join(f"'{a}'" if a == "" or " " in a else a for a in sc.pytest_extra_args)
    r_eval = s2.run_ssh(
        f"cd {wt_remote} && PATH={venv_bin}:$PATH PYTHONPATH={py_paths} "
        f"{venv_bin}/pytest -q --tb=short {extra} {sc.eval_test_rel_path}"
    )
    s2.run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")

    rec = {
        "scenario_id": sc.scenario_id,
        "repo": sc.repo_name,
        "mode": mode,
        "synced_docs": synced_docs,
        "wall_seconds": wall_s,
        "docs_read": tr_metrics.get("repolattice_docs_read") or [],
        "downstream_passed": r_eval.returncode == 0,
        "poisoned_by_stale_doc": (mode == "stale_unchecked_docs") and (r_eval.returncode != 0),
        "pytest_stdout": r_eval.stdout[-1200:],
    }
    rec_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[EXP2B {mode:23s}] {sc.scenario_id:36s} -> pass={str(rec['downstream_passed']):5s} | "
        f"{wall_s:5.1f}s | docs_read={len(rec['docs_read'])}",
        flush=True,
    )
    return rec


def main() -> int:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    out_dir = Path.home() / "data" / "4-repolattice" / "stage3_exp2b_poisoning"
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(sc, mode) for sc in POISON_SCENARIOS for mode in ("stale_unchecked_docs", "repolattice_synced_docs")]
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_one, sc, mode, out_dir) for sc, mode in jobs]
        for f in as_completed(futs):
            results.append(f.result())
    (out_dir / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
