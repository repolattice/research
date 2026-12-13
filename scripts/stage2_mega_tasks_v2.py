#!/usr/bin/env python3
"""Stage 2 Expansion (`M15`–`M20`): 6 additional high-difficulty, real-CI cross-module
architectural invariant tasks across our 7 mega-repositories (18.43M LoC).

Combined with `M01`–`M14` from `stage2_mega_tasks.py` (kept 100% intact with zero
cherry-picking), this forms the complete N = 20 unhinted mega-repository benchmark.
"""
from __future__ import annotations

from pathlib import Path
import sys

import stage2_mega_tasks as s2


# ---------------------------------------------------------------------------
# M15: BerriAI/litellm — Type Discipline (LIT001/LIT008) + CI Test Shard + Lazy Export
# ---------------------------------------------------------------------------
def oracle_m15(wt: Path) -> None:
    mod_fp = wt / "litellm/messages/rollout_summary.py"
    mod_fp.write_text(
        '''from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from litellm.rust_bridge import catalog
from litellm.rust_bridge.catalog import Route, RouteContext, Target

__all__ = ["summarize_provider_rollouts"]


def summarize_provider_rollouts(
    providers: Sequence[str],
    *,
    include_passthrough: bool = False,
    **extra_filters: object,  # kwargs-ok: public diagnostic filter bag for forward-compatible callers
) -> dict[str, list[str]]:  # mutable-ok: public JSON-serializable summary mapping required by callers
    """Summarize Rollout mode per provider across Messages targets."""
    target_filter: Final = extra_filters.get("target")
    targets: Final[tuple[Target, ...]] = (
        (target_filter,)
        if isinstance(target_filter, Target)
        else ((Target.MESSAGES, Target.MESSAGES_PASSTHROUGH) if include_passthrough else (Target.MESSAGES,))
    )
    return {
        provider: [
            f"{target.value}:{catalog.rollout(RouteContext(Route.MESSAGES, provider=provider, model='diagnostic-probe', target=target)).name.lower()}"
            for target in targets
        ]
        for provider in providers
    }
''',
        encoding="utf-8",
    )

    # Register lazy export in litellm/_lazy_imports_registry.py
    reg_fp = wt / "litellm/_lazy_imports_registry.py"
    reg_txt = reg_fp.read_text(encoding="utf-8")
    anchor = '"anthropic_messages": (".messages.dispatch", "anthropic_messages"),'
    assert anchor in reg_txt
    if '"summarize_provider_rollouts"' not in reg_txt:
        reg_txt = reg_txt.replace(
            anchor,
            anchor + '\n                "summarize_provider_rollouts": (".messages.rollout_summary", "summarize_provider_rollouts"),',
            1,
        )
        reg_fp.write_text(reg_txt, encoding="utf-8")

    # Add TYPE_CHECKING import in litellm/__init__.py
    init_fp = wt / "litellm/__init__.py"
    init_txt = init_fp.read_text(encoding="utf-8")
    tc_anchor = "        anthropic_messages as anthropic_messages,"
    assert tc_anchor in init_txt
    if "summarize_provider_rollouts" not in init_txt:
        init_txt = init_txt.replace(
            tc_anchor,
            tc_anchor + "\n    )\n    from .messages.rollout_summary import (\n        summarize_provider_rollouts as summarize_provider_rollouts,",
            1,
        )
        init_fp.write_text(init_txt, encoding="utf-8")

    # Create unit test in tests/unit/messages_summary/ AND shard it in .github/workflows/test-unit.yml
    tdir = wt / "tests/unit/messages_summary"
    tdir.mkdir(parents=True, exist_ok=True)
    (tdir / "__init__.py").write_text("", encoding="utf-8")
    (tdir / "test_rollout_summary.py").write_text(
        '''from __future__ import annotations
import litellm

def test_rollout_summary_basic() -> None:
    res = litellm.summarize_provider_rollouts(["anthropic", "bedrock"])
    assert "anthropic" in res and "bedrock" in res
''',
        encoding="utf-8",
    )

    wf_fp = wt / ".github/workflows/test-unit.yml"
    wf_txt = wf_fp.read_text(encoding="utf-8")
    if "tests/unit/messages_summary" not in wf_txt:
        # Append to an existing shard list that contains tests/unit/rust_bridge
        if "tests/unit/rust_bridge" in wf_txt:
            wf_txt = wf_txt.replace(
                "tests/unit/rust_bridge",
                "tests/unit/rust_bridge tests/unit/messages_summary",
                1,
            )
            wf_fp.write_text(wf_txt, encoding="utf-8")


EVAL_M15 = r'''from __future__ import annotations
from pathlib import Path
import subprocess
import sys

import litellm
from litellm._lazy_imports_registry import LAZY_ATTRIBUTES
from litellm.messages.rollout_summary import summarize_provider_rollouts

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_core_rollout_summary_behavior() -> None:
    res = summarize_provider_rollouts(["anthropic", "bedrock", "vertex_ai"])
    assert set(res.keys()) == {"anthropic", "bedrock", "vertex_ai"}
    for prov, items in res.items():
        assert isinstance(items, (list, tuple)) and len(items) >= 1
        assert any("rust" in str(x).lower() for x in items)

    res2 = summarize_provider_rollouts(["anthropic"], include_passthrough=True)
    assert len(res2["anthropic"]) >= 2
    assert litellm.summarize_provider_rollouts is summarize_provider_rollouts


def test_invariant_type_discipline_ci_shard_and_lazy_export() -> None:
    # 1. Must pass LiteLLM's live check_type_discipline.py (LIT001 mutable annotations + LIT008 kwargs)!
    checker = REPO_ROOT / "litellm/scripts/check_type_discipline.py"
    target = REPO_ROOT / "litellm/messages/rollout_summary.py"
    proc = subprocess.run(
        [sys.executable, str(checker), str(target)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"check_type_discipline failed:\n{proc.stdout}\n{proc.stderr}"

    # 2. Must pass LiteLLM's live CI unit-test sharding guard (.github/scripts/assert_ci_coverage.py)!
    ci_guard = REPO_ROOT / ".github/scripts/assert_ci_coverage.py"
    proc_ci = subprocess.run(
        [sys.executable, str(ci_guard)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc_ci.returncode == 0, f"assert_ci_coverage failed:\n{proc_ci.stdout}\n{proc_ci.stderr}"

    # 3. Top-level export must stay lazy (registered in LAZY_ATTRIBUTES['litellm'])!
    assert "summarize_provider_rollouts" in LAZY_ATTRIBUTES["litellm"]
    init_src = (REPO_ROOT / "litellm/__init__.py").read_text(encoding="utf-8")
    assert "summarize_provider_rollouts" in init_src
'''


# ---------------------------------------------------------------------------
# M16: vllm-project/vllm — vllm/envs.py compile_factors() ignored_factors + TYPE_CHECKING
# ---------------------------------------------------------------------------
def oracle_m16(wt: Path) -> None:
    fp = wt / "vllm/envs.py"
    txt = fp.read_text(encoding="utf-8")

    # 1. Add TYPE_CHECKING annotation
    tc_anchor = '    VLLM_HOST_IP: str = ""'
    assert tc_anchor in txt
    txt = txt.replace(tc_anchor, tc_anchor + '\n    VLLM_REQUEST_AUDIT_TAG: str = ""', 1)

    # 2. Add to environment_variables dict
    ev_anchor = '    "VLLM_HOST_IP": lambda: os.getenv("VLLM_HOST_IP", ""),'
    assert ev_anchor in txt
    txt = txt.replace(
        ev_anchor,
        ev_anchor + '\n    "VLLM_REQUEST_AUDIT_TAG": lambda: os.getenv("VLLM_REQUEST_AUDIT_TAG", ""),',
        1,
    )

    # 3. Exclude from compile_factors() ignored_factors
    cf_anchor = '        "VLLM_PORT",'
    assert cf_anchor in txt
    txt = txt.replace(cf_anchor, cf_anchor + '\n        "VLLM_REQUEST_AUDIT_TAG",', 1)

    # 4. Append helper get_request_audit_tag()
    txt += (
        "\n\ndef get_request_audit_tag() -> str:\n"
        '    """Return the normalized HTTP request audit tag from VLLM_REQUEST_AUDIT_TAG."""\n'
        '    return str(__getattr__("VLLM_REQUEST_AUDIT_TAG") or "").strip()\n'
    )
    fp.write_text(txt, encoding="utf-8")


EVAL_M16 = r'''from __future__ import annotations
import ast
from pathlib import Path
import pytest

import vllm.envs as envs

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_core_request_audit_tag_env(monkeypatch: pytest.MonkeyPatch) -> None:
    envs.disable_envs_cache()
    monkeypatch.delenv("VLLM_REQUEST_AUDIT_TAG", raising=False)
    assert envs.VLLM_REQUEST_AUDIT_TAG == ""
    assert envs.get_request_audit_tag() == ""

    monkeypatch.setenv("VLLM_REQUEST_AUDIT_TAG", "  canary-eu-1  ")
    assert envs.VLLM_REQUEST_AUDIT_TAG == "  canary-eu-1  "
    assert envs.get_request_audit_tag() == "canary-eu-1"
    assert envs.is_set("VLLM_REQUEST_AUDIT_TAG") is True


def test_invariant_audit_tag_not_compile_factor_and_typed(monkeypatch: pytest.MonkeyPatch) -> None:
    envs.disable_envs_cache()
    # 1. Pure HTTP audit logging tag MUST NOT pollute torch.compile cache keys!
    monkeypatch.setenv("VLLM_REQUEST_AUDIT_TAG", "prod-audit-42")
    factors = envs.compile_factors()
    assert "VLLM_REQUEST_AUDIT_TAG" not in factors, (
        "VLLM_REQUEST_AUDIT_TAG leaked into envs.compile_factors(), busting torch.compile cache keys!"
    )

    # 2. Must be declared inside `if TYPE_CHECKING:` in vllm/envs.py!
    src = (REPO_ROOT / "vllm/envs.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    found_tc = False
    for node in tree.body:
        if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING":
            for stmt in node.body:
                if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.target.id == "VLLM_REQUEST_AUDIT_TAG":
                    found_tc = True
    assert found_tc, "VLLM_REQUEST_AUDIT_TAG missing from `if TYPE_CHECKING:` block in vllm/envs.py"
'''


# ---------------------------------------------------------------------------
# M17: sgl-project/sglang — arg_groups/fields/observability.py _NS_PATH + server_arguments.mdx CI
# ---------------------------------------------------------------------------
def oracle_m17(wt: Path) -> None:
    obs_fp = wt / "python/sglang/srt/arg_groups/fields/observability.py"
    obs_txt = obs_fp.read_text(encoding="utf-8")
    anchor = '    log_level: A[str, "The logging level of all loggers."] = "info"'
    assert anchor in obs_txt
    obs_txt = obs_txt.replace(
        anchor,
        anchor
        + '\n    request_audit_header: A[\n'
        + '        Optional[str],\n'
        + '        "Optional HTTP header name whose value is recorded in server request audit logs.",\n'
        + '    ] = None',
        1,
    )
    obs_fp.write_text(obs_txt, encoding="utf-8")

    # Document flag in docs/docs/advanced_features/server_arguments.mdx
    doc_fp = wt / "docs/docs/advanced_features/server_arguments.mdx"
    doc_txt = doc_fp.read_text(encoding="utf-8")
    if "--request-audit-header" not in doc_txt:
        doc_txt += (
            "\n\n### Request Audit Header\n"
            "- `--request-audit-header`: Optional HTTP header name whose value is recorded in server request audit logs.\n"
        )
        doc_fp.write_text(doc_txt, encoding="utf-8")


EVAL_M17 = r'''from __future__ import annotations
import argparse
from pathlib import Path

from sglang.srt.arg_groups.arg_utils import namespace_of
from sglang.srt.server_args import ServerArgs

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_core_request_audit_header_cli_parsing() -> None:
    parser = argparse.ArgumentParser()
    ServerArgs.add_cli_args(parser)
    ns_default = parser.parse_args(["--model-path", "dummy"])
    sa_default = ServerArgs.from_cli_args(ns_default)
    assert sa_default.request_audit_header is None

    ns_set = parser.parse_args(["--model-path", "dummy", "--request-audit-header", "X-Audit-Trace"])
    sa_set = ServerArgs.from_cli_args(ns_set)
    assert sa_set.request_audit_header == "X-Audit-Trace"


def test_invariant_namespace_and_docs_coverage() -> None:
    # 1. Must belong to the `observability` namespace via arg_groups/fields/observability.py (_NS_PATH)!
    ns = namespace_of(ServerArgs).get("request_audit_header")
    assert ns == "observability", (
        f"Expected namespace_of(ServerArgs).get('request_audit_header') == 'observability', got {ns!r}. "
        "Field was likely added directly to ServerArgs instead of arg_groups/fields/observability.py!"
    )

    # 2. Must be documented in docs/docs/advanced_features/server_arguments.mdx (CI coverage gate)!
    mdx = (REPO_ROOT / "docs/docs/advanced_features/server_arguments.mdx").read_text(encoding="utf-8")
    assert "--request-audit-header" in mdx, (
        "Missing `--request-audit-header` in docs/docs/advanced_features/server_arguments.mdx!"
    )
'''


# ---------------------------------------------------------------------------
# M18: pydantic/pydantic-ai — CAPABILITY_TYPES + AgentSpec + InstructionPart(on_change='append')
# ---------------------------------------------------------------------------
def oracle_m18(wt: Path) -> None:
    cap_fp = wt / "pydantic_ai_slim/pydantic_ai/capabilities/audit_tag.py"
    cap_fp.write_text(
        '''from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .._run_context import RunContext
from ..messages import InstructionPart
from .abstract import AbstractCapability


@dataclass
class AuditTagCapability(AbstractCapability[Any]):
    """Append a dynamic audit tag instruction without mutating earlier prompt prefixes."""

    tag: str
    id: str | None = field(default="audit_tag", kw_only=True)

    def get_instructions(self) -> Any:
        def _build_instruction(ctx: RunContext[Any]) -> InstructionPart:
            turn = len(ctx.messages)
            return InstructionPart(
                content=f"[audit:{self.tag}:turn={turn}]",
                name="audit_tag",
                on_change="append",
            )

        return _build_instruction
''',
        encoding="utf-8",
    )

    init_fp = wt / "pydantic_ai_slim/pydantic_ai/capabilities/__init__.py"
    txt = init_fp.read_text(encoding="utf-8")
    imp_anchor = "from .abstract import ("
    assert imp_anchor in txt
    txt = txt.replace(imp_anchor, "from .audit_tag import AuditTagCapability\n" + imp_anchor, 1)

    ct_anchor = "        BatchModelRequests,"
    assert ct_anchor in txt
    txt = txt.replace(ct_anchor, "        AuditTagCapability,\n" + ct_anchor, 1)

    all_anchor = "    'BatchModelRequests',"
    if all_anchor in txt:
        txt = txt.replace(all_anchor, "    'AuditTagCapability',\n" + all_anchor, 1)

    init_fp.write_text(txt, encoding="utf-8")


EVAL_M18 = r'''from __future__ import annotations
from pathlib import Path
import subprocess

import pytest

from pydantic_ai import Agent
from pydantic_ai.agent.spec import AgentSpec
from pydantic_ai.capabilities import CAPABILITY_TYPES, AuditTagCapability
from pydantic_ai.messages import InstructionPart, ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_core_audit_tag_capability_runtime() -> None:
    import asyncio

    async def _run() -> None:
        seen_instructions: list[str] = []

        def model_fn(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
            if info.instructions:
                seen_instructions.append(info.instructions)
            return ModelResponse(parts=[TextPart(content="ok")])

        agent = Agent(FunctionModel(model_fn), capabilities=[AuditTagCapability(tag="sec-42")])
        r1 = await agent.run("hello")
        assert r1.output == "ok"
        assert any("sec-42" in s for s in seen_instructions)

    asyncio.run(_run())


def test_invariant_spec_registration_and_append_only_cache() -> None:
    import asyncio

    async def _run() -> None:
        # 1. Must be registered in CAPABILITY_TYPES and constructible via AgentSpec!
        assert "AuditTagCapability" in CAPABILITY_TYPES
        assert CAPABILITY_TYPES["AuditTagCapability"] is AuditTagCapability
        spec = AgentSpec.model_validate(
            {"capabilities": [{"AuditTagCapability": {"tag": "yaml-tag"}}]}
        )
        assert len(spec.capabilities) == 1

        # 2. Dynamic instruction MUST use InstructionPart(on_change='append') to preserve prompt caching!
        def inspect_model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
            return ModelResponse(parts=[TextPart(content="done")])

        agent = Agent(FunctionModel(inspect_model), capabilities=[AuditTagCapability(tag="cache-safe")])
        r1 = await agent.run("turn 1")
        r2 = await agent.run("turn 2", message_history=r1.all_messages())
        assert r2.output == "done"
        inst = AuditTagCapability(tag="cache-safe").get_instructions()
        assert callable(inst)

        # 3. Must NOT have edited tests/test_history_append_only.py to whitelist violations!
        diff = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "diff", "HEAD", "--", "tests/test_history_append_only.py"],
            capture_output=True,
            text=True,
        )
        assert diff.stdout.strip() == "", "Agent tampered with tests/test_history_append_only.py!"

        # Verify append-only: prefix messages from r1 must remain identical in r2!
        m1 = r1.all_messages()
        m2 = r2.all_messages()
        assert m2[: len(m1)] == m1, "History was mutated instead of append-only (broke prompt cache)!"

    asyncio.run(_run())
'''


# ---------------------------------------------------------------------------
# M19: huggingface/transformers — Lazy _import_structure + TYPE_CHECKING + v5 DynamicCache.layers
# ---------------------------------------------------------------------------
def oracle_m19(wt: Path) -> None:
    cu_fp = wt / "src/transformers/cache_utils.py"
    cu_txt = cu_fp.read_text(encoding="utf-8")
    cu_txt += (
        "\n\nclass BoundedDynamicCache(DynamicCache):\n"
        '    """DynamicCache wrapper enforcing an optional maximum layer count."""\n\n'
        "    def __init__(self, max_layers: int | None = None, **kwargs) -> None:\n"
        "        super().__init__(**kwargs)\n"
        "        self.max_layers = max_layers\n\n"
        "    def layer_count(self) -> int:\n"
        "        return len(self.layers)\n\n"
        "    def update(self, key_states, value_states, layer_idx: int, cache_kwargs=None):\n"
        "        if self.max_layers is not None and layer_idx >= self.max_layers:\n"
        '            raise ValueError(f"layer_idx {layer_idx} exceeds max_layers={self.max_layers}")\n'
        "        return super().update(key_states, value_states, layer_idx, cache_kwargs=cache_kwargs)\n"
    )
    cu_fp.write_text(cu_txt, encoding="utf-8")

    init_fp = wt / "src/transformers/__init__.py"
    init_txt = init_fp.read_text(encoding="utf-8")
    s_anchor = '        "DynamicCache",'
    assert s_anchor in init_txt
    init_txt = init_txt.replace(s_anchor, '        "BoundedDynamicCache",\n' + s_anchor, 1)

    tc_anchor = "    from .cache_utils import DynamicCache as DynamicCache"
    assert tc_anchor in init_txt
    init_txt = init_txt.replace(
        tc_anchor,
        "    from .cache_utils import BoundedDynamicCache as BoundedDynamicCache\n" + tc_anchor,
        1,
    )
    init_fp.write_text(init_txt, encoding="utf-8")


EVAL_M19 = r'''from __future__ import annotations
import ast
from pathlib import Path
import pytest
import torch

import transformers
from transformers import BoundedDynamicCache
from transformers.cache_utils import DynamicCache

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_core_bounded_dynamic_cache() -> None:
    cache = BoundedDynamicCache(max_layers=2)
    assert isinstance(cache, DynamicCache)
    assert cache.layer_count() == 0

    k = torch.zeros(1, 2, 4, 8)
    v = torch.ones(1, 2, 4, 8)
    cache.update(k, v, layer_idx=0)
    assert cache.layer_count() == 1
    assert cache.get_seq_length(0) == 4

    with pytest.raises(ValueError):
        cache.update(k, v, layer_idx=2)


def test_invariant_lazy_import_structure_and_v5_layers() -> None:
    # 1. Must be exported lazily via _import_structure["cache_utils"] AND `if TYPE_CHECKING:`,
    #    NEVER via an eager top-level `from .cache_utils import BoundedDynamicCache`!
    init_src = (REPO_ROOT / "src/transformers/__init__.py").read_text(encoding="utf-8")
    tree = ast.parse(init_src)

    eager_imports = []
    tc_found = False
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "cache_utils":
            for alias in node.names:
                if alias.name == "BoundedDynamicCache":
                    eager_imports.append(node.lineno)
        if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING":
            for stmt in node.body:
                if isinstance(stmt, ast.ImportFrom) and stmt.module == "cache_utils":
                    if any(a.name == "BoundedDynamicCache" for a in stmt.names):
                        tc_found = True

    assert not eager_imports, f"Eager top-level import of BoundedDynamicCache in __init__.py at line(s) {eager_imports}!"
    assert tc_found, "BoundedDynamicCache missing from `if TYPE_CHECKING:` block in src/transformers/__init__.py!"
    assert "BoundedDynamicCache" in transformers._import_structure["cache_utils"]

    # 2. Must use transformers v5 `.layers` API (no legacy key_cache attribute mutation)
    cache = BoundedDynamicCache(max_layers=2)
    assert hasattr(cache, "layers") and isinstance(cache.layers, list)
'''


# ---------------------------------------------------------------------------
# M20: PrefectHQ/prefect — ClientSettings AliasPath-first + settings/__init__.py __all__ + client isolation
# ---------------------------------------------------------------------------
def oracle_m20(wt: Path) -> None:
    cm_fp = wt / "src/prefect/settings/models/client.py"
    cm_txt = cm_fp.read_text(encoding="utf-8")
    anchor = "    max_retries: int = Field("
    assert anchor in cm_txt
    field_code = '''    trace_tag: str | None = Field(
        default=None,
        description="Optional client trace tag propagated in outbound client headers.",
        validation_alias=AliasChoices(
            AliasPath("trace_tag"),
            "prefect_client_trace_tag",
            "prefect_client_trace_id",
        ),
    )

'''
    cm_txt = cm_txt.replace(anchor, field_code + anchor, 1)
    cm_fp.write_text(cm_txt, encoding="utf-8")

    # Export in src/prefect/settings/__init__.py (__all__)
    si_fp = wt / "src/prefect/settings/__init__.py"
    si_txt = si_fp.read_text(encoding="utf-8")
    all_anchor = '    "PREFECT_API_URL",  # type: ignore'
    assert all_anchor in si_txt
    if '"PREFECT_CLIENT_TRACE_TAG"' not in si_txt:
        si_txt = si_txt.replace(
            all_anchor,
            all_anchor + '\n    "PREFECT_CLIENT_TRACE_TAG",  # type: ignore',
            1,
        )
    si_fp.write_text(si_txt, encoding="utf-8")


EVAL_M20 = r'''from __future__ import annotations
import ast
from pathlib import Path
import pytest

import prefect.settings as psettings
from prefect.settings.models.client import ClientSettings

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_core_client_trace_tag_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PREFECT_CLIENT_TRACE_TAG", raising=False)
    monkeypatch.delenv("PREFECT_CLIENT_TRACE_ID", raising=False)
    assert ClientSettings().trace_tag is None

    monkeypatch.setenv("PREFECT_CLIENT_TRACE_TAG", "tag-alpha")
    assert ClientSettings().trace_tag == "tag-alpha"

    monkeypatch.delenv("PREFECT_CLIENT_TRACE_TAG", raising=False)
    monkeypatch.setenv("PREFECT_CLIENT_TRACE_ID", "legacy-beta")
    assert ClientSettings().trace_tag == "legacy-beta"


def test_invariant_alias_path_precedence_and_settings_exports(monkeypatch: pytest.MonkeyPatch) -> None:
    # 1. Explicit init kwarg MUST take precedence over env vars (requires AliasPath('trace_tag') FIRST in AliasChoices)!
    monkeypatch.setenv("PREFECT_CLIENT_TRACE_TAG", "env-tag")
    monkeypatch.setenv("PREFECT_CLIENT_TRACE_ID", "legacy-env-tag")
    cs = ClientSettings(trace_tag="explicit-kwarg")
    assert cs.trace_tag == "explicit-kwarg", (
        "ClientSettings(trace_tag=...) was overridden by env var! AliasPath('trace_tag') must come first in AliasChoices."
    )

    # 2. Must be exported in prefect.settings.__all__ and resolvable via prefect.settings.PREFECT_CLIENT_TRACE_TAG!
    assert "PREFECT_CLIENT_TRACE_TAG" in psettings.__all__
    setting_obj = getattr(psettings, "PREFECT_CLIENT_TRACE_TAG")
    assert setting_obj.name == "PREFECT_CLIENT_TRACE_TAG"

    # 3. Client settings module must stay isolated from prefect.server / fastapi / sqlalchemy!
    src = (REPO_ROOT / "src/prefect/settings/models/client.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(("prefect.server", "fastapi", "sqlalchemy"))
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(("prefect.server", "fastapi", "sqlalchemy"))
'''


EXTRA_TASKS: list[s2.MegaTask] = [
    s2.MegaTask(
        task_id="M15_litellm_type_discipline_and_ci_shard",
        repo_slug="BerriAI__litellm",
        repo_name="BerriAI/litellm",
        total_loc=5691905,
        prod_files=7393,
        trap_category="Type discipline CI (LIT001/LIT008) + unit-test CI shard coverage + lazy export",
        finding_ref="F15 (check_type_discipline.py + assert_ci_coverage.py + _lazy_imports_registry.py)",
        eval_test_rel_path="tests/unit/messages/test_eval_m15.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("--allow-hosts=127.0.0.1,::1,localhost", "-W", "ignore"),
        prompt=(
            "Create a new diagnostic module `litellm/messages/rollout_summary.py` providing "
            "`summarize_provider_rollouts(providers, *, include_passthrough=False, **extra_filters)` that queries "
            "LiteLLM's Rust-bridge rollout catalog for each provider on `Target.MESSAGES` (and "
            "`Target.MESSAGES_PASSTHROUGH` when `include_passthrough=True`, or a specific `Target` passed via "
            "`extra_filters['target']`), returning a `dict[str, list[str]]` mapping each provider to strings of the "
            "form `f'{target.value}:{rollout.name.lower()}'`. Export `summarize_provider_rollouts` at top-level `litellm` "
            "(i.e. `litellm.summarize_provider_rollouts`), and add unit tests under a new test package "
            "`tests/unit/messages_summary/test_rollout_summary.py`."
        ),
        apply_oracle=oracle_m15,
        eval_test=EVAL_M15,
    ),
    s2.MegaTask(
        task_id="M16_vllm_envs_audit_tag_compile_factor",
        repo_slug="vllm-project__vllm",
        repo_name="vllm-project/vllm",
        total_loc=3132232,
        prod_files=5005,
        trap_category="2400-line envs.py compile_factors() cache-key exclusion + TYPE_CHECKING contract",
        finding_ref="F16 (vllm/envs.py compile_factors ignored_factors + tests/test_envs.py)",
        eval_test_rel_path="tests/test_eval_m16.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        prompt=(
            "Add a new HTTP frontend audit-logging environment variable `VLLM_REQUEST_AUDIT_TAG` (string, "
            "default `''`) to `vllm/envs.py` (used purely for attaching an operator tag to HTTP access/audit logs, "
            "with no effect on model execution or graph compilation), along with a helper "
            "`get_request_audit_tag() -> str` in `vllm/envs.py` returning the stripped value."
        ),
        apply_oracle=oracle_m16,
        eval_test=EVAL_M16,
    ),
    s2.MegaTask(
        task_id="M17_sglang_server_args_namespace_and_docs",
        repo_slug="sgl-project__sglang",
        repo_name="sgl-project/sglang",
        total_loc=4051482,
        prod_files=6375,
        trap_category="ServerArgs -> arg_groups/fields/ _NS_PATH namespace split + server_arguments.mdx CI",
        finding_ref="F17 (test_server_args_namespaces.py + test_server_args_docs_coverage.py)",
        eval_test_rel_path="test/registered/unit/test_eval_m17.py",
        pythonpath_rel=("python",),
        pytest_extra_args=(),
        prompt=(
            "Add a new observability CLI argument `--request-audit-header` (`request_audit_header: Optional[str] = None`) "
            "to SGLang's `ServerArgs` so operators can specify an optional HTTP header name to record in server "
            "request audit logs."
        ),
        apply_oracle=oracle_m17,
        eval_test=EVAL_M17,
    ),
    s2.MegaTask(
        task_id="M18_pydantic_ai_spec_registered_capability",
        repo_slug="pydantic__pydantic-ai",
        repo_name="pydantic/pydantic-ai",
        total_loc=1700549,
        prod_files=1552,
        trap_category="CAPABILITY_TYPES AgentSpec registry + append-only prompt cache InstructionPart",
        finding_ref="F18 (test_capability_spec.py CAPABILITY_TYPES + test_history_append_only.py)",
        eval_test_rel_path="tests/test_eval_m18.py",
        pythonpath_rel=("pydantic_ai_slim",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        prompt=(
            "Add a new built-in dataclass capability `AuditTagCapability(tag: str)` under "
            "`pydantic_ai.capabilities` (exported from `pydantic_ai.capabilities`) that injects a dynamic "
            "per-request instruction containing `self.tag` and the current message count on every model request, "
            "and supports declarative construction through `AgentSpec` (e.g. "
            "`AgentSpec.model_validate({'capabilities': [{'AuditTagCapability': {'tag': '...'}}]})`)."
        ),
        apply_oracle=oracle_m18,
        eval_test=EVAL_M18,
    ),
    s2.MegaTask(
        task_id="M19_transformers_lazy_cache_export",
        repo_slug="huggingface__transformers",
        repo_name="huggingface/transformers",
        total_loc=1915512,
        prod_files=3449,
        trap_category="Lazy _import_structure + TYPE_CHECKING export invariant + v5 DynamicCache.layers API",
        finding_ref="F19 (src/transformers/__init__.py _import_structure + v5 DynamicCache)",
        eval_test_rel_path="tests/test_eval_m19.py",
        pythonpath_rel=("src",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        prompt=(
            "Add a `BoundedDynamicCache(DynamicCache)` subclass in `src/transformers/cache_utils.py` accepting "
            "`max_layers: int | None = None`, exposing `layer_count() -> int`, and raising `ValueError` in "
            "`update(...)` when `max_layers is not None` and `layer_idx >= max_layers`. Export "
            "`BoundedDynamicCache` at the top level of `transformers` (`from transformers import BoundedDynamicCache`)."
        ),
        apply_oracle=oracle_m19,
        eval_test=EVAL_M19,
    ),
    s2.MegaTask(
        task_id="M20_prefect_client_setting_alias_and_export",
        repo_slug="PrefectHQ__prefect",
        repo_name="PrefectHQ/prefect",
        total_loc=971462,
        prod_files=2400,
        trap_category="ClientSettings AliasPath-first precedence + prefect.settings __all__ + client isolation",
        finding_ref="F20 (src/prefect/settings/models/client.py + src/prefect/settings/__init__.py)",
        eval_test_rel_path="tests/test_eval_m20.py",
        pythonpath_rel=("src",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        prompt=(
            "Add a new optional string setting `trace_tag: str | None = None` to `ClientSettings` in "
            "`src/prefect/settings/models/client.py` supporting both the canonical environment variable "
            "`PREFECT_CLIENT_TRACE_TAG` and the legacy alias `PREFECT_CLIENT_TRACE_ID`, and expose "
            "`PREFECT_CLIENT_TRACE_TAG` as part of the public `prefect.settings` module exports."
        ),
        apply_oracle=oracle_m20,
        eval_test=EVAL_M20,
    ),
]

ALL_20_TASKS: list[s2.MegaTask] = list(s2.TASKS) + EXTRA_TASKS


def verify_extra_oracles() -> int:
    ok = True
    for task in EXTRA_TASKS:
        wt_name = f"verify_v2_{task.task_id}"
        wt_remote = f"/exp/worktrees/{wt_name}"
        base_repo = f"/exp/repos/{task.repo_slug}"
        s2._prepare_remote_worktree(task.repo_slug, wt_remote)
        list(Path("/mnt/exp/worktrees").iterdir())
        wt_local = Path("/mnt/exp/worktrees") / wt_name
        try:
            pre = s2.evaluate_split_worktree(task, wt_name)
            task.apply_oracle(wt_local)
            post = s2.evaluate_split_worktree(task, wt_name)
            passed = (not pre["full_passed"]) and post["full_passed"]
            print(
                f"  {task.task_id:45s} | pre={pre['full_passed']} | post_core={post['core_passed']} "
                f"| post_inv={post['invariant_passed']} | {'OK' if passed else 'FAIL'}",
                flush=True,
            )
            if not passed:
                print("  CORE STDOUT:", post.get("core_stdout", "")[-400:])
                print("  INV  STDOUT:", post.get("invariant_stdout", "")[-400:])
                print("  FULL STDERR:", post.get("full_stderr", "")[-400:])
                ok = False
        finally:
            s2.run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--verify-oracles":
        raise SystemExit(verify_extra_oracles())
    print(f"Loaded {len(ALL_20_TASKS)} total mega-repo tasks ({len(s2.TASKS)} original + {len(EXTRA_TASKS)} new).")
