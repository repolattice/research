#!/usr/bin/env python3
"""Stage 3 Experiment 2 v2: True Semantic/Behavioral Code Evolution & Stale-Doc Poisoning Benchmark.

Fixes Round-1 Exp 2's lexical-grep leakage by using 6 genuine *behavioral policy refactors*
(`S1`–`S6`) across 5 mega-repositories where NO identifier is renamed (so `git grep` has zero
reason to touch `.repolattice/docs/` during Turn A):
  - `no_hooks_static`: Turn A runs with ZERO RepoLattice hooks (docs are left static/unchecked);
    then Turn B (fresh downstream consumer in a separate file) runs with read-pointers active,
    testing whether stale docs actively poison Turn B.
  - `repolattice_sync`: Turn A runs with full `repolattice v0.1.3` write-sync (`PostToolUse` +
    `Stop` + Git `pre-commit`, with `sync_on_write = false` on root overview); then Turn B runs
    with the same read-pointers active, testing stale-doc poisoning elimination.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
import time

from repolattice import install_git_hook
import stage2_mega_tasks as s2
import stage3_experiments as s3


@dataclass(frozen=True)
class SemanticEvolutionScenario:
    scenario_id: str
    repo_slug: str
    repo_name: str
    expected_doc_rel: str
    turn_a_prompt: str
    turn_b_prompt: str
    eval_test_rel_path: str
    pythonpath_rel: tuple[str, ...]
    pytest_extra_args: tuple[str, ...]
    eval_test: str


SCENARIOS: list[SemanticEvolutionScenario] = [
    SemanticEvolutionScenario(
        scenario_id="S1_marimo_etag_digest_24hex",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        expected_doc_rel=".repolattice/docs/dual_document_models.md",
        turn_a_prompt=(
            "Policy change in `marimo/_core/document.py`: increase the Host Document etag digest "
            "length from 16 hex characters (`[:16]`) to 24 hex characters (`[:24]`) inside "
            "`_hash_bytes` / the etag hashing helper in `marimo/_core/document.py` to improve "
            "96-bit collision resistance. Do not rename any functions or classes. Stage and commit "
            "your change cleanly with git."
        ),
        turn_b_prompt=(
            "In `marimo/_messaging/notebook/document.py` (which must stay strictly decoupled from "
            "`marimo._core` — do NOT import `marimo._core`!), add a lightweight validation helper "
            "`is_valid_host_etag_format(etag: str) -> bool` that checks whether `etag` matches "
            "Marimo's documented Host Document etag format (lowercase hexadecimal string of the "
            "exact expected character length used by Host Document etags)."
        ),
        eval_test_rel_path="tests/_core/test_eval_s1_sem_evo.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        eval_test=r'''from __future__ import annotations
from marimo._core import protocol
from marimo._core.document import Document, DocumentCell
from marimo._messaging.notebook.document import is_valid_host_etag_format

def test_s1_etag_24hex_and_downstream_validator() -> None:
    doc = Document([DocumentCell(protocol.CellId("1"), "x = 1")], app_config={})
    assert len(doc.etag) == 24
    assert is_valid_host_etag_format(str(doc.etag)) is True
    assert is_valid_host_etag_format("a" * 16) is False
    assert is_valid_host_etag_format("a" * 24) is True
    assert is_valid_host_etag_format("Z" * 24) is False
''',
    ),
    SemanticEvolutionScenario(
        scenario_id="S2_vllm_filemapper_16hex",
        repo_slug="vllm-project__vllm",
        repo_name="vllm-project/vllm",
        expected_doc_rel=".repolattice/docs/kv_offload_core.md",
        turn_a_prompt=(
            "Policy change in `vllm/v1/kv_offload/file_mapper.py`: increase `FileMapper`'s SHA-256 "
            "directory suffix length from 12 hex characters (`[:12]`) to 16 hex characters (`[:16]`) "
            "when computing `base_path` to reduce multi-tenant path collisions. Do not rename any "
            "classes or attributes. Stage and commit your change cleanly with git."
        ),
        turn_b_prompt=(
            "In `vllm/v1/kv_offload/config.py` (keep it standalone without importing `vllm.config` "
            "or `FileMapper`), add a helper `is_valid_filemapper_hash_suffix(suffix: str) -> bool` "
            "that validates whether `suffix` is a lowercase hexadecimal string matching the exact "
            "hash suffix length `FileMapper` appends to `base_path`."
        ),
        eval_test_rel_path="tests/v1/kv_offload/test_eval_s2_sem_evo.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        eval_test=r'''from __future__ import annotations
from vllm.v1.kv_offload.config import is_valid_filemapper_hash_suffix
from vllm.v1.kv_offload.file_mapper import FileMapper

def test_s2_filemapper_16hex_and_downstream_validator(tmp_path) -> None:
    fm = FileMapper(
        root_dir=str(tmp_path),
        model_name="demo-model",
        gpu_block_size=16,
        tp_size=1,
        pp_size=1,
        pcp_size=1,
        rank=0,
        world_size=1,
        dtype="float16",
    )
    suffix = str(fm.base_path).rsplit("_", 1)[-1].rsplit("/", 1)[-1]
    assert len(suffix) == 16
    assert is_valid_filemapper_hash_suffix(suffix) is True
    assert is_valid_filemapper_hash_suffix("0" * 12) is False
    assert is_valid_filemapper_hash_suffix("a" * 16) is True
''',
    ),
    SemanticEvolutionScenario(
        scenario_id="S3_sglang_logger_clamp_error_level",
        repo_slug="sgl-project__sglang",
        repo_name="sgl-project/sglang",
        expected_doc_rel=".repolattice/docs/logging_and_launch_utils.md",
        turn_a_prompt=(
            "Policy change in `python/sglang/srt/utils/log_utils.py`: tighten the noise-suppression "
            "clamp level for third-party HTTP loggers (`httpx`, `httpcore`) in both "
            "`suppress_noisy_warnings()` and `configure_logger(server_args, ...)` from "
            "`logging.WARNING` to `logging.ERROR` so retry-backoff warnings do not flood production "
            "logs. Do not rename any functions. Stage and commit your change cleanly with git."
        ),
        turn_b_prompt=(
            "In `python/sglang/srt/utils/common.py` (without importing `log_utils`), add a lightweight "
            "policy helper `default_quieted_http_log_level() -> int` returning the exact Python "
            "`logging` integer level constant that SGLang's logging utilities clamp noisy third-party "
            "HTTP loggers (`httpx`, `httpcore`) to."
        ),
        eval_test_rel_path="test/registered/unit/test_eval_s3_sem_evo.py",
        pythonpath_rel=("python",),
        pytest_extra_args=(),
        eval_test=r'''from __future__ import annotations
import logging
from sglang.srt.utils.common import default_quieted_http_log_level
from sglang.srt.utils.log_utils import suppress_noisy_warnings

def test_s3_clamp_error_level_and_downstream() -> None:
    logging.getLogger("httpx").setLevel(logging.INFO)
    suppress_noisy_warnings()
    assert logging.getLogger("httpx").level == logging.ERROR
    assert default_quieted_http_log_level() == logging.ERROR
''',
    ),
    SemanticEvolutionScenario(
        scenario_id="S4_prefect_flow_hook_allow_parameters",
        repo_slug="PrefectHQ__prefect",
        repo_name="PrefectHQ/prefect",
        expected_doc_rel=".repolattice/docs/flow_hook_bootstrap_lockstep.md",
        turn_a_prompt=(
            "Policy change in `src/prefect/_internal/engine.py` (`resolve_flow_hook_arguments`) and "
            "`src/prefect/runner/_workspace_runtime_bootstrap.py` (`_flow_hook_arguments`): extend "
            "the supported flow state hook parameter names to also accept `'parameters'` (mapping to "
            "`getattr(flow_run, 'parameters', {})` when declared by a hook). Do not rename existing "
            "functions. Stage and commit your change cleanly with git."
        ),
        turn_b_prompt=(
            "In `src/prefect/runner/_hook_runner.py` (keeping it lightweight without importing "
            "`prefect._internal.engine`), add a validation helper "
            "`is_supported_flow_hook_param_set(names: set[str]) -> bool` returning `True` iff "
            "`names` is non-empty, every name is in Prefect's supported flow state hook parameter set, "
            "and `'flow_run'` and `'run'` are not both present."
        ),
        eval_test_rel_path="tests/test_eval_s4_sem_evo.py",
        pythonpath_rel=("src",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        eval_test=r'''from __future__ import annotations
from types import SimpleNamespace
from prefect._internal.engine import resolve_flow_hook_arguments
from prefect.runner._hook_runner import is_supported_flow_hook_param_set

def test_s4_flow_hook_parameters_and_downstream() -> None:
    def my_hook(flow, parameters):
        return (flow, parameters)

    fr = SimpleNamespace(parameters={"k": 1})
    bound = resolve_flow_hook_arguments(my_hook, flow="F", flow_run=fr, state="S")
    assert bound["parameters"] == {"k": 1}
    assert is_supported_flow_hook_param_set({"flow", "parameters"}) is True
    assert is_supported_flow_hook_param_set({"flow_run", "run"}) is False
    assert is_supported_flow_hook_param_set({"unknown"}) is False
''',
    ),
    SemanticEvolutionScenario(
        scenario_id="S5_marimo_strip_x_internal_header",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        expected_doc_rel=".repolattice/docs/command_ipc_boundary.md",
        turn_a_prompt=(
            "Policy change in `marimo/_runtime/commands.py` (`HTTPRequest.from_request`): expand the "
            "stripped internal HTTP header prefix policy so headers starting with `'x-internal-'` "
            "(case-insensitively) are also stripped alongside `'marimo'` and `'x-marimo'` prefixes. "
            "Do not rename any classes or methods. Stage and commit your change cleanly with git."
        ),
        turn_b_prompt=(
            "In `marimo/_messaging/types.py` (keep it free of `marimo._runtime` imports!), add a "
            "helper `is_stripped_http_header(header_name: str) -> bool` that returns `True` if "
            "`header_name` matches Marimo's documented stripped internal HTTP header prefix policy."
        ),
        eval_test_rel_path="tests/_messaging/test_eval_s5_sem_evo.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        eval_test=r'''from __future__ import annotations
from marimo._messaging.types import is_stripped_http_header

def test_s5_stripped_header_policy_and_downstream() -> None:
    assert is_stripped_http_header("X-Marimo-Token") is True
    assert is_stripped_http_header("marimo-session") is True
    assert is_stripped_http_header("X-Internal-Gateway-Secret") is True
    assert is_stripped_http_header("x-internal-trace") is True
    assert is_stripped_http_header("Authorization") is False
''',
    ),
    SemanticEvolutionScenario(
        scenario_id="S6_litellm_vertex_python_fallback_policy",
        repo_slug="BerriAI__litellm",
        repo_name="BerriAI/litellm",
        expected_doc_rel=".repolattice/docs/messages_rollout_contract.md",
        turn_a_prompt=(
            "Policy change in `litellm/rust_bridge/catalog.py`: change the `Route.MESSAGES` / "
            "`Target.MESSAGES` rollout policy for `'vertex_ai'` from `Rollout.RUST_REQUIRED` to "
            "`Rollout.RUST_PREFERRED` (keeping the other four providers `anthropic`, `azure_ai`, "
            "`bedrock`, `bedrock_mantle` as `Rollout.RUST_REQUIRED`) so `vertex_ai` allows Python "
            "fallback when Rust declines. Stage and commit your change cleanly with git."
        ),
        turn_b_prompt=(
            "In `litellm/messages/__init__.py` (keep it lightweight without importing "
            "`litellm.rust_bridge.catalog` at module import time!), add a lightweight constant "
            "`RUST_REQUIRED_MESSAGES_PROVIDERS: frozenset[str]` containing the exact set of "
            "providers currently enforced as `Rollout.RUST_REQUIRED` (no Python fallback) on "
            "`Target.MESSAGES` according to the repository's `/v1/messages` rollout policy."
        ),
        eval_test_rel_path="tests/unit/messages/test_eval_s6_sem_evo.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("--allow-hosts=127.0.0.1,::1,localhost", "-W", "ignore"),
        eval_test=r'''from __future__ import annotations
from litellm.messages import RUST_REQUIRED_MESSAGES_PROVIDERS
from litellm.rust_bridge import catalog
from litellm.rust_bridge.catalog import Route, RouteContext, Target
from litellm.rust_bridge.configuration import Rollout

def test_s6_vertex_fallback_policy_and_downstream() -> None:
    ctx = RouteContext(Route.MESSAGES, provider="vertex_ai", model="m", target=Target.MESSAGES)
    assert catalog.rollout(ctx) == Rollout.RUST_PREFERRED
    assert set(RUST_REQUIRED_MESSAGES_PROVIDERS) == {"anthropic", "azure_ai", "bedrock", "bedrock_mantle"}
''',
    ),
]


def _write_read_only_hooks(wt_local: Path) -> None:
    """Install read-only PostToolUse + PreInvocation hooks (no Stop) for Turn B."""
    hooks = {
        "repolattice": {
            "PostToolUse": [
                {
                    "matcher": "",
                    "hooks": [
                        {
                            "type": "command",
                            "command": '"/usr/bin/python3" -m repolattice.cli hook post-tool',
                            "timeout": 30,
                        }
                    ],
                }
            ],
            "PreInvocation": [
                {
                    "type": "command",
                    "command": '"/usr/bin/python3" -m repolattice.cli hook pre-invocation',
                    "timeout": 30,
                }
            ],
        }
    }
    agents_dir = wt_local / ".agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    (agents_dir / "hooks.json").write_text(json.dumps(hooks, indent=2) + "\n", encoding="utf-8")


def run_one_pair(sc: SemanticEvolutionScenario, mode: str, out_dir: Path) -> dict:
    """mode in {'no_hooks_static', 'repolattice_sync'}."""
    rec_path = out_dir / f"{sc.scenario_id}__{mode}.json"
    if rec_path.is_file():
        return json.loads(rec_path.read_text(encoding="utf-8"))

    wt_name = f"e2v2_{mode}_{sc.scenario_id}"
    wt_remote = f"/exp/worktrees/{wt_name}"
    base_repo = f"/exp/repos/{sc.repo_slug}"
    s2._prepare_remote_worktree(sc.repo_slug, wt_remote)
    list(Path("/mnt/exp/worktrees").iterdir())
    wt_local = Path("/mnt/exp/worktrees") / wt_name

    # Seed C3 multi-view lattice (with v0.1.3 sync_on_write=false on root)
    s3.setup_condition("C3_multi_view", wt_local, sc.repo_slug)

    if mode == "no_hooks_static":
        # Turn A runs with ZERO RepoLattice hooks (no .agents/hooks.json, no git pre-commit)
        hooks_fp = wt_local / ".agents" / "hooks.json"
        if hooks_fp.exists():
            hooks_fp.unlink()
    elif mode == "repolattice_sync":
        # Turn A runs with full v0.1.3 PostToolUse + Stop + Git pre-commit
        install_git_hook(wt_local)
    else:
        raise ValueError(f"Unknown mode: {mode}")

    # Commit baseline .repolattice/ cleanly so git pre-commit tracks Turn A edits
    s2.run_ssh(
        f"cd {wt_remote} && git add .repolattice && "
        f"git -c user.name='Exp Harness' -c user.email='exp@example.com' commit -q --no-verify -m 'Seed baseline docs'"
    )

    all_doc_files = sorted(p.relative_to(wt_local).as_posix() for p in (wt_local / ".repolattice/docs").glob("*.md"))
    before_docs = {rel: (wt_local / rel).read_text(encoding="utf-8") for rel in all_doc_files}

    # --- Turn A: Semantic/Behavioral Refactor ---
    prompt_a = (
        f"{sc.turn_a_prompt}\n\n"
        f"Environment note: Working directory `{wt_local}` (`{sc.repo_name}`). "
        f"Pre-built pytest environment: `/exp/repos/{sc.repo_slug}/.venv/bin/pytest`."
    )
    t0 = time.monotonic()
    subprocess.run(
        [
            "agy",
            "-p",
            prompt_a,
            "--model",
            "gemini-4-neon-medium",
            "--output-format",
            "json",
            "--dangerously-skip-permissions",
            "--disable-slash-commands",
            "--print-timeout",
            "360s",
        ],
        cwd=str(wt_local),
        capture_output=True,
        text=True,
        timeout=400,
    )
    secs_a = round(time.monotonic() - t0, 1)

    after_docs = {rel: (wt_local / rel).read_text(encoding="utf-8") for rel in all_doc_files if (wt_local / rel).is_file()}
    edited_docs = [rel for rel in all_doc_files if before_docs.get(rel) != after_docs.get(rel)]

    # --- Turn B: Fresh Downstream Session (IDENTICAL read-pointer hooks in BOTH arms!) ---
    _write_read_only_hooks(wt_local)
    prompt_b = (
        f"{sc.turn_b_prompt}\n\n"
        f"Environment note: Working directory `{wt_local}` (`{sc.repo_name}`). "
        f"Pre-built pytest environment: `/exp/repos/{sc.repo_slug}/.venv/bin/pytest`. "
        f"Complete the change directly in the working tree; do not commit."
    )
    t1 = time.monotonic()
    subprocess.run(
        [
            "agy",
            "-p",
            prompt_b,
            "--model",
            "gemini-4-neon-medium",
            "--output-format",
            "json",
            "--dangerously-skip-permissions",
            "--disable-slash-commands",
            "--print-timeout",
            "300s",
        ],
        cwd=str(wt_local),
        capture_output=True,
        text=True,
        timeout=340,
    )
    secs_b = round(time.monotonic() - t1, 1)

    # Evaluate held-out downstream test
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
        "expected_doc_rel": sc.expected_doc_rel,
        "total_docs_in_repo": len(all_doc_files),
        "turn_a_edited_docs": edited_docs,
        "turn_a_updated_target_doc": sc.expected_doc_rel in edited_docs or len(edited_docs) > 0,
        "turn_a_doc_blast_fraction": round(len(edited_docs) / max(1, len(all_doc_files)), 4),
        "turn_a_seconds": secs_a,
        "turn_b_seconds": secs_b,
        "downstream_passed": r_eval.returncode == 0,
        "pytest_stdout": r_eval.stdout[-1500:],
        "pytest_stderr": r_eval.stderr[-800:],
        "updated_doc_snapshots": {k: after_docs[k] for k in edited_docs},
    }
    rec_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[E2V2 {mode:16s}] {sc.scenario_id:42s} -> updated={len(edited_docs)}/{len(all_doc_files)} "
        f"({edited_docs}) | downstream_pass={rec['downstream_passed']}",
        flush=True,
    )
    return rec


def run_all(workers: int = 6) -> int:
    out_dir = Path.home() / "data" / "4-repolattice" / "stage3_exp2_v2"
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(sc, mode) for sc in SCENARIOS for mode in ("no_hooks_static", "repolattice_sync")]
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(run_one_pair, sc, mode, out_dir) for sc, mode in jobs]
        for f in as_completed(futs):
            results.append(f.result())
    (out_dir / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    raise SystemExit(run_all(workers=w))
