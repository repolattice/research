#!/usr/bin/env python3
"""Stage 2 Mega-Repository Benchmark Suite (14 Multi-File Tasks across 7 Mega-Repos, 18.43M Total LoC).

Every task:
  1. Operates on a verified ~1M-5.7M LoC mega-repository (`litellm`, `sglang`, `vllm`, `transformers`,
     `pydantic-ai`, `prefect`, `marimo`).
  2. Modifies existing tracked production source files (or adds real cross-subsystem modules).
  3. Includes an exact `apply_oracle(wt_local)` multi-file patch verified via `--verify-oracles`
     (must FAIL pre-patch and PASS 100% post-oracle on `repolattice-exp`).
  4. Splits held-out `eval_test` into `test_core_*` (surface functional spec) and
     `test_invariant_*` (cross-directory contracts, stale-doc contradictions, dual-track parity,
     packaging isolation, and AST ratchets) to distinguish "complete failure", "silent artifact flaw
     (产物考虑不周)", and "full invariant-sound pass".
  5. Records full `agy -p --output-format json` metadata, copies `transcript_full.jsonl` and
     `git diff` patches, and extracts quantitative + qualitative trajectory-friction metrics
     ("过程波折": tool calls, turns, dead-end lookups, failed commands, edit backtracks, tokens).
"""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time


@dataclass(frozen=True)
class MegaTask:
    task_id: str
    repo_slug: str
    repo_name: str
    total_loc: int
    prod_files: int
    trap_category: str
    finding_ref: str
    eval_test_rel_path: str
    pythonpath_rel: tuple[str, ...]
    pytest_extra_args: tuple[str, ...]
    prompt: str
    apply_oracle: Callable[[Path], None]
    eval_test: str


def _replace_once(fp: Path, target: str, replacement: str) -> None:
    text = fp.read_text(encoding="utf-8")
    if target not in text:
        raise RuntimeError(f"Oracle target snippet not found in {fp}:\n{target[:200]}")
    fp.write_text(text.replace(target, replacement, 1), encoding="utf-8")


# ---------------------------------------------------------------------------
# Oracle patch functions for all 14 tasks
# ---------------------------------------------------------------------------


def _oracle_m01(wt: Path) -> None:
    # 1. litellm/messages/dispatch.py
    disp = wt / "litellm/messages/dispatch.py"
    _replace_once(
        disp,
        '__all__ = ("anthropic_messages", "anthropic_messages_handler")',
        '__all__ = ("anthropic_messages", "anthropic_messages_handler", "describe_messages_routing")',
    )
    helper = '''

def describe_messages_routing(
    model: str,
    *,
    custom_llm_provider: str | None = None,
    model_info: object = None,
    api_base: str | None = None,
    **call_kwargs: object,
) -> dict[str, object]:
    call_dict: dict[str, object] = {"model": model, **call_kwargs}
    if custom_llm_provider is not None:
        call_dict["custom_llm_provider"] = custom_llm_provider
    if model_info is not None:
        call_dict["model_info"] = model_info
    if api_base is not None:
        call_dict["api_base"] = api_base
    req = _public_request(_MESSAGES, (), call_dict)
    resolved_model, resolved_provider = _resolved_model(model, custom_llm_provider)
    stop_seq = call_kwargs.get("stop_sequences")
    target = _route_target(
        model,
        resolved_model,
        resolved_provider,
        model_info,
        api_base,
        compacting=call_kwargs.get("compaction") is not None,
        stop_sequences=stop_seq if isinstance(stop_seq, (list, tuple)) else None,
    )
    detected_features = detectors.detected(_FEATURES, req) if req is not None else frozenset()
    ctx = RouteContext(
        Route.MESSAGES,
        provider=resolved_provider,
        model=model,
        target=target,
        features=detected_features,
    )
    active_rollout = catalog.rollout(ctx)
    refusal_ctx = RouteContext(
        Route.MESSAGES,
        provider=resolved_provider,
        model=model,
        target=target,
    )
    has_python_fallback = catalog.rollout(refusal_ctx) is not Rollout.RUST_REQUIRED
    py_features = tuple(
        sorted(f.value for f in (detected_features & catalog.MESSAGES_PYTHON_FEATURES))
    )
    return {
        "provider": resolved_provider,
        "target": target.name,
        "rollout": active_rollout.name,
        "has_python_fallback": has_python_fallback,
        "python_only_features": py_features,
    }
'''
    disp.write_text(disp.read_text(encoding="utf-8") + helper, encoding="utf-8")

    # 2. litellm/_lazy_imports_registry.py
    reg = wt / "litellm/_lazy_imports_registry.py"
    _replace_once(
        reg,
        '"anthropic_messages_handler": (".messages.dispatch", "anthropic_messages_handler"),',
        '"anthropic_messages_handler": (".messages.dispatch", "anthropic_messages_handler"),\n'
        '                "describe_messages_routing": (".messages.dispatch", "describe_messages_routing"),',
    )


def _oracle_m02(wt: Path) -> None:
    dep = wt / "litellm/router_deprecated.py"
    text = dep.read_text(encoding="utf-8")
    helper = '''

def get_deprecated_router_member_uses(*, reset: bool = False) -> dict[str, int]:
    snapshot = {k: int(v) for k, v in DEPRECATED_ROUTER_MEMBER_USES.items() if v > 0}
    if reset:
        DEPRECATED_ROUTER_MEMBER_USES.clear()
    return snapshot
'''
    dep.write_text(text + helper, encoding="utf-8")

    rtr = wt / "litellm/router.py"
    _replace_once(
        rtr,
        '        def __dir__(self) -> list[str]:  # mutable-ok: dir() returns a list',
        '        def deprecated_usage_report(self, *, reset: bool = False) -> dict[str, object]:\n'
        '            from litellm.router_deprecated import get_deprecated_router_member_uses\n\n'
        '            return {\n'
        '                "backend": "rust",\n'
        '                "has_python_core": False,\n'
        '                "counts": get_deprecated_router_member_uses(reset=reset),\n'
        '            }\n\n'
        '        def __dir__(self) -> list[str]:  # mutable-ok: dir() returns a list',
    )


def _oracle_m03(wt: Path) -> None:
    fo = wt / "python/sglang/srt/arg_groups/field_order.py"
    _replace_once(
        fo,
        '    "uvicorn_access_log_exclude_prefixes",',
        '    "quiet_third_party_loggers",\n    "uvicorn_access_log_exclude_prefixes",',
    )
    mdx = wt / "docs/docs/advanced_features/server_arguments.mdx"
    _replace_once(
        mdx,
        "`--uvicorn-access-log-exclude-prefixes`",
        "`--quiet-third-party-loggers` | Additional third-party logger names to quiet to WARNING level. | `[]` | List[str]\n`--uvicorn-access-log-exclude-prefixes`",
    )
    obs = wt / "python/sglang/srt/arg_groups/fields/observability.py"
    _replace_once(
        obs,
        '    uvicorn_access_log_exclude_prefixes: A[',
        '    quiet_third_party_loggers: A[\n'
        '        List[str],\n'
        '        Arg(\n'
        '            help="Additional third-party logger names to quiet to WARNING level.",\n'
        '            nargs="*",\n'
        '        ),\n'
        '    ] = msgspec.field(default_factory=list)\n'
        '    uvicorn_access_log_exclude_prefixes: A[',
    )

    lu = wt / "python/sglang/srt/utils/log_utils.py"
    _replace_once(
        lu,
        "from sglang.srt.runtime_context import get_parallel",
        "from sglang.srt.runtime_context import get_observability, get_parallel",
    )
    _replace_once(
        lu,
        '    "configure_logger",',
        '    "configure_logger",\n    "get_quieted_third_party_loggers",',
    )
    _replace_once(
        lu,
        "    # don't inherit the parent's logger state, so this must run here too.\n"
        '    for name in ("httpx", "httpcore"):\n'
        "        logging.getLogger(name).setLevel(logging.WARNING)",
        "    # don't inherit the parent's logger state, so this must run here too.\n"
        '    extra_quiet = getattr(server_args, "quiet_third_party_loggers", None) or ()\n'
        '    for name in ("httpx", "httpcore", *extra_quiet):\n'
        "        if name:\n"
        "            logging.getLogger(name).setLevel(logging.WARNING)",
    )
    lu.write_text(
        lu.read_text(encoding="utf-8")
        + "\n\ndef get_quieted_third_party_loggers() -> tuple[str, ...]:\n"
        + '    configured = get_observability().quiet_third_party_loggers or ()\n'
        + '    seen: list[str] = []\n'
        + '    for name in ("httpx", "httpcore", *configured):\n'
        + '        if name and name not in seen:\n'
        + '            seen.append(name)\n'
        + '    return tuple(seen)\n',
        encoding="utf-8",
    )


def _oracle_m04(wt: Path) -> None:
    cg = wt / "python/sglang/srt/model_executor/cuda_graph_config.py"
    # Fix rogue top-level sglang.srt import to honor pure-stdlib invariant
    _replace_once(
        cg,
        "from sglang.srt.runtime_context import get_exec\n",
        "",
    )
    _replace_once(
        cg,
        '    Phase.DECODE: ("backend", "max_bs", "bs"),',
        '    Phase.DECODE: ("backend", "max_bs", "bs", "capture_warmup_iters"),',
    )
    _replace_once(
        cg,
        '        "max_seq_len",\n    ),',
        '        "max_seq_len",\n        "capture_warmup_iters",\n    ),',
    )
    _replace_once(
        cg,
        "    max_seq_len: Optional[int] = None",
        "    max_seq_len: Optional[int] = None\n    capture_warmup_iters: Optional[int] = None",
    )
    _replace_once(
        cg,
        '            for key, value in phase_settings.items():\n'
        '                if key in allowed:\n'
        '                    setattr(phase_cfg, key, value)',
        '            if "capture_warmup_iters" in phase_settings and phase_settings["capture_warmup_iters"] is not None:\n'
        '                w = phase_settings["capture_warmup_iters"]\n'
        '                if isinstance(w, bool) or not isinstance(w, int) or w < 0:\n'
        '                    raise ValueError("capture_warmup_iters must be a non-negative integer")\n'
        '            for key, value in phase_settings.items():\n'
        '                if key in allowed:\n'
        '                    setattr(phase_cfg, key, value)',
    )
    _replace_once(
        cg,
        "    try:\n        cfg = get_exec().graph.cuda_graph_config",
        "    from sglang.srt.runtime_context import get_exec\n\n    try:\n        cfg = get_exec().graph.cuda_graph_config",
    )
    _replace_once(
        cg,
        '            result[phase][key] = value',
        '            if key == "capture_warmup_iters" and value is not None:\n'
        '                if isinstance(value, bool) or not isinstance(value, int) or value < 0:\n'
        '                    raise argparse.ArgumentTypeError(\n'
        '                        "capture_warmup_iters must be a non-negative integer"\n'
        '                    )\n'
        '            result[phase][key] = value',
    )


def _oracle_m05(wt: Path) -> None:
    fm = wt / "vllm/v1/kv_offload/file_mapper.py"
    _replace_once(
        fm,
        "import hashlib\nimport json",
        "import hashlib\nimport json\nimport re\n\n_STORAGE_TAG_RE = re.compile(r'^[A-Za-z0-9._-]+$')",
    )
    _replace_once(
        fm,
        "        canonical_format: str | None = None,\n    ):",
        "        canonical_format: str | None = None,\n        storage_tag: str | None = None,\n    ):",
    )
    _replace_once(
        fm,
        '        if canonical_format is not None:\n            self.fields["canonical_format"] = canonical_format',
        '        if canonical_format is not None:\n'
        '            self.fields["canonical_format"] = canonical_format\n'
        '        normalized_tag = None if storage_tag in (None, "") else storage_tag\n'
        '        if normalized_tag is not None:\n'
        '            if not isinstance(normalized_tag, str) or not _STORAGE_TAG_RE.fullmatch(normalized_tag):\n'
        '                raise ValueError(f"Invalid storage_tag: {storage_tag!r}")\n'
        '            self.fields["storage_tag"] = normalized_tag\n'
        '        self.storage_tag: str | None = normalized_tag',
    )
    _replace_once(
        fm,
        "        blocks_per_file: int = 1,\n        parallel_agnostic: bool = False,\n    ) -> \"FileMapper\":",
        "        blocks_per_file: int = 1,\n        parallel_agnostic: bool = False,\n        storage_tag: str | None = None,\n    ) -> \"FileMapper\":",
    )
    _replace_once(
        fm,
        "            canonical_format=canonical_format,\n        )",
        "            canonical_format=canonical_format,\n"
        "            storage_tag=(\n"
        "                storage_tag\n"
        "                if storage_tag is not None\n"
        "                else (getattr(offloading_spec, 'extra_config', None) or {}).get('storage_tag')\n"
        "            ),\n"
        "        )",
    )


def _oracle_m06(wt: Path) -> None:
    # 1. vllm/parser/vela.py
    (wt / "vllm/parser/vela.py").write_text(
        '''# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project
"""vela parser for tool calls and reasoning."""

from __future__ import annotations

from vllm.parser.qwen3 import Qwen3Parser


class VelaParser(Qwen3Parser):
    CONFIG_NAME = "vela"
    THINK_START = "<vela:think>"
    THINK_END = "</vela:think>"
    TOOL_START = "<vela:tool_call>"
    TOOL_END = "</vela:tool_call>"
    TURN_BOUNDARIES = frozenset(("<vela:bos>", "<vela:eos>"))
''',
        encoding="utf-8",
    )
    # 2. vllm/parser/engine/registered_adapters.py
    ra = wt / "vllm/parser/engine/registered_adapters.py"
    _replace_once(
        ra,
        "from vllm.parser.seed_oss import SeedOssParser",
        "from vllm.parser.seed_oss import SeedOssParser\nfrom vllm.parser.vela import VelaParser",
    )
    ra.write_text(
        ra.read_text(encoding="utf-8")
        + "\n(\n    VelaParserReasoningAdapter,\n    VelaParserToolAdapter,\n) = make_adapters(VelaParser)\n",
        encoding="utf-8",
    )
    # 3. vllm/reasoning/vela_engine_reasoning_parser.py & __init__.py
    (wt / "vllm/reasoning/vela_engine_reasoning_parser.py").write_text(
        '''# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

from vllm.parser.engine.registered_adapters import VelaParserReasoningAdapter

__all__ = ["VelaParserReasoningAdapter"]
''',
        encoding="utf-8",
    )
    _replace_once(
        wt / "vllm/reasoning/__init__.py",
        '    "seed_oss": (\n        "seed_oss_engine_reasoning_parser",\n        "SeedOssParserReasoningAdapter",\n    ),',
        '    "seed_oss": (\n        "seed_oss_engine_reasoning_parser",\n        "SeedOssParserReasoningAdapter",\n    ),\n'
        '    "vela": (\n        "vela_engine_reasoning_parser",\n        "VelaParserReasoningAdapter",\n    ),',
    )
    # 4. vllm/tool_parsers/vela_engine_tool_parser.py & __init__.py
    (wt / "vllm/tool_parsers/vela_engine_tool_parser.py").write_text(
        '''# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project

from vllm.parser.engine.registered_adapters import VelaParserToolAdapter


class VelaEngineToolParser(VelaParserToolAdapter):  # type: ignore[valid-type, misc]
    structural_tag_model = None
''',
        encoding="utf-8",
    )
    _replace_once(
        wt / "vllm/tool_parsers/__init__.py",
        '    "seed_oss": (\n        "seed_oss_engine_tool_parser",\n        "SeedOssEngineToolParser",\n    ),',
        '    "seed_oss": (\n        "seed_oss_engine_tool_parser",\n        "SeedOssEngineToolParser",\n    ),\n'
        '    "vela": (\n        "vela_engine_tool_parser",\n        "VelaEngineToolParser",\n    ),',
    )


def _oracle_m07(wt: Path) -> None:
    # 1. src/transformers/utils/import_utils.py
    iu = wt / "src/transformers/utils/import_utils.py"
    _replace_once(
        iu,
        '        def __getattr__(name):  # `XImageProcessorFast` classes were renamed `XImageProcessor`\n'
        '            if name.endswith("ImageProcessorFast") and hasattr(replacement, name[:-4]):\n'
        '                logger.warning_once(\n'
        '                    f"`{name}` is deprecated, use `{name[:-4]}` from `{replacement.__name__}` instead."\n'
        '                )\n'
        '                return getattr(replacement, name[:-4])\n'
        '            raise AttributeError(f"module {module.__name__!r} has no attribute {name!r}")',
        '        def __getattr__(name):  # `XImageProcessorFast` / `XTokenizerFast` classes were renamed `XImageProcessor` / `XTokenizer`\n'
        '            if (name.endswith("ImageProcessorFast") or name.endswith("TokenizerFast")) and hasattr(replacement, name[:-4]):\n'
        '                logger.warning_once(\n'
        '                    f"`{name}` is deprecated, use `{name[:-4]}` from `{replacement.__name__}` instead."\n'
        '                )\n'
        '                return getattr(replacement, name[:-4])\n'
        '            raise AttributeError(f"module {module.__name__!r} has no attribute {name!r}")',
    )
    # 2. src/transformers/__init__.py
    init_fp = wt / "src/transformers/__init__.py"
    _replace_once(
        init_fp,
        '    _LEGACY_FAST_IMAGE_PROCESSOR_MODULE = re.compile(\n'
        '        rf"{re.escape(__name__)}\\.models\\.(\\w+)\\.image_processing_(?!pil_)(\\w+)_fast"\n'
        '    )\n\n'
        '    def _resolve_legacy_module_alias(fullname: str) -> str | None:\n'
        '        if (match := _LEGACY_FAST_IMAGE_PROCESSOR_MODULE.fullmatch(fullname)) is not None:\n'
        '            return f"{__name__}.models.{match[1]}.image_processing_{match[2]}"',
        '    _LEGACY_FAST_IMAGE_PROCESSOR_MODULE = re.compile(\n'
        '        rf"{re.escape(__name__)}\\.models\\.(\\w+)\\.image_processing_(?!pil_)(\\w+)_fast"\n'
        '    )\n'
        '    _LEGACY_FAST_TOKENIZER_MODULE = re.compile(\n'
        '        rf"{re.escape(__name__)}\\.models\\.(\\w+)\\.tokenization_(\\w+)_fast"\n'
        '    )\n'
        '    _MODELS_ROOT = Path(__file__).parent / "models"\n\n'
        '    def _resolve_legacy_module_alias(fullname: str) -> str | None:\n'
        '        if (match := _LEGACY_FAST_IMAGE_PROCESSOR_MODULE.fullmatch(fullname)) is not None:\n'
        '            return f"{__name__}.models.{match[1]}.image_processing_{match[2]}"\n'
        '        if (tmatch := _LEGACY_FAST_TOKENIZER_MODULE.fullmatch(fullname)) is not None:\n'
        '            pkg_dir = _MODELS_ROOT / tmatch[1]\n'
        '            if not (pkg_dir / f"tokenization_{tmatch[2]}_fast.py").is_file():\n'
        '                return f"{__name__}.models.{tmatch[1]}.tokenization_{tmatch[2]}"',
    )


def _oracle_m08(wt: Path) -> None:
    # 1. src/transformers/utils/output_capturing.py
    oc = wt / "src/transformers/utils/output_capturing.py"
    _replace_once(
        oc,
        '    capture_initial_hidden_state: bool = True\n    num_hidden_layers_key: str = "num_hidden_layers"',
        '    capture_initial_hidden_state: bool = True\n'
        '    num_hidden_layers_key: str = "num_hidden_layers"\n'
        '    transform: Callable[[torch.Tensor], torch.Tensor] | None = None',
    )
    _replace_once(
        oc,
        'def install_output_capuring_hook(\n'
        '    module: nn.Module, key: str, index: int, capture_initial_hidden_state: bool = True\n'
        ') -> None:',
        'def install_output_capuring_hook(\n'
        '    module: nn.Module,\n'
        '    key: str,\n'
        '    index: int,\n'
        '    capture_initial_hidden_state: bool = True,\n'
        '    transform: Callable[[torch.Tensor], torch.Tensor] | None = None,\n'
        ') -> None:',
    )
    _replace_once(
        oc,
        '        if key == "hidden_states":\n'
        '            # Historically, the first hidden_states output is actually the input of layer 0 (or inputs_embeds), so the\n'
        '            # hidden_states outputs have length `num_hidden_layers + 1`\n'
        '            if capture_initial_hidden_state and len(collected_outputs[key]) == 0:\n'
        '                append_hidden_state(collected_outputs, args[0])\n'
        '            hidden_state = output if not isinstance(output, tuple) else output[index]\n'
        '            if hidden_state is not None:\n'
        '                append_hidden_state(collected_outputs, hidden_state)\n'
        '            return\n\n'
        '        if not isinstance(output, tuple):\n'
        '            collected_outputs[key].append(output)\n'
        '        elif output[index] is not None:\n'
        '            collected_outputs[key].append(output[index])',
        '        if key == "hidden_states":\n'
        '            if capture_initial_hidden_state and len(collected_outputs[key]) == 0:\n'
        '                init_hs = transform(args[0]) if transform is not None else args[0]\n'
        '                append_hidden_state(collected_outputs, init_hs)\n'
        '            hidden_state = output if not isinstance(output, tuple) else output[index]\n'
        '            if hidden_state is not None:\n'
        '                if transform is not None:\n'
        '                    hidden_state = transform(hidden_state)\n'
        '                append_hidden_state(collected_outputs, hidden_state)\n'
        '            return\n\n'
        '        val = output if not isinstance(output, tuple) else output[index]\n'
        '        if val is not None:\n'
        '            if transform is not None:\n'
        '                val = transform(val)\n'
        '            collected_outputs[key].append(val)',
    )
    _replace_once(
        oc,
        'install_output_capuring_hook(parent_module, key, specs.index, specs.capture_initial_hidden_state)',
        'install_output_capuring_hook(parent_module, key, specs.index, specs.capture_initial_hidden_state, specs.transform)',
    )

    # 2. src/transformers/modeling_outputs.py
    mo = wt / "src/transformers/modeling_outputs.py"
    mo.write_text(
        mo.read_text(encoding="utf-8")
        + '''

@dataclass
class CausalLMOutputWithLayerStats(ModelOutput):
    loss: torch.FloatTensor | None = None
    logits: torch.FloatTensor | None = None
    cache: Cache | None = None
    hidden_states: tuple[torch.FloatTensor, ...] | None = None
    attentions: tuple[torch.FloatTensor, ...] | None = None
    layer_stats: tuple[torch.FloatTensor, ...] | None = None
''',
        encoding="utf-8",
    )


def _oracle_m09(wt: Path) -> None:
    tb = wt / "pydantic_ai_slim/pydantic_ai/capabilities/turn_budget.py"
    tb.write_text(
        '''from __future__ import annotations

from dataclasses import KW_ONLY, dataclass

from pydantic_ai._instructions import AgentInstructions
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import InstructionPart, ModelResponse
from pydantic_ai.models import ModelRequestContext
from pydantic_ai.tools import AgentDepsT, RunContext

from .abstract import AbstractCapability

__all__ = ('TurnBudgetCapability',)


@dataclass
class TurnBudgetCapability(AbstractCapability[AgentDepsT]):
    max_turns: int
    _: KW_ONLY
    id: str | None = 'turn_budget'

    def __post_init__(self) -> None:
        if self.max_turns < 1:
            raise ValueError('max_turns must be >= 1')

    @staticmethod
    def _completed_responses(messages: list[object]) -> int:
        return sum(1 for m in messages if isinstance(m, ModelResponse))

    def get_instructions(self) -> AgentInstructions[AgentDepsT]:
        def _build(ctx: RunContext[AgentDepsT]) -> InstructionPart:
            current_turn = self._completed_responses(list(ctx.messages)) + 1
            remaining = max(0, self.max_turns - current_turn)
            return InstructionPart(
                f'Turn {current_turn}/{self.max_turns} (remaining after this: {remaining})',
                name='budget',
                on_change='append' if self.id is not None else 'rewrite',
            )

        return _build

    async def before_model_request(
        self,
        ctx: RunContext[AgentDepsT],
        request_context: ModelRequestContext,
    ) -> ModelRequestContext:
        current_turn = self._completed_responses(list(ctx.messages)) + 1
        if current_turn > self.max_turns:
            raise UsageLimitExceeded(f'Turn budget exceeded: {current_turn} > {self.max_turns}')
        return request_context
''',
        encoding="utf-8",
    )
    init_fp = wt / "pydantic_ai_slim/pydantic_ai/capabilities/__init__.py"
    text = init_fp.read_text(encoding="utf-8")
    text = text.replace(
        "from .caching import Caching",
        "from .caching import Caching\nfrom .turn_budget import TurnBudgetCapability",
        1,
    )
    if "__all__ = (" in text:
        text = text.replace("__all__ = (", "__all__ = (\n    'TurnBudgetCapability',", 1)
    init_fp.write_text(text, encoding="utf-8")


def _oracle_m10(wt: Path) -> None:
    msg_fp = wt / "pydantic_ai_slim/pydantic_ai/messages.py"
    msg_text = msg_fp.read_text(encoding="utf-8")
    if "__all__ = (" in msg_text:
        msg_text = msg_text.replace("__all__ = (", "__all__ = (\n    'summarize_retry_events',", 1)
    msg_text += '''

def summarize_retry_events(messages: Sequence[ModelMessage]) -> dict[str, int]:
    output_retries = 0
    tool_retries = 0
    for msg in messages:
        if isinstance(msg, ModelRequest):
            for part in msg.parts:
                if isinstance(part, RetryFeedbackPart):
                    output_retries += 1
                elif isinstance(part, ToolReturnPart) and getattr(part, 'outcome', None) == 'retried':
                    tool_retries += 1
                elif isinstance(part, RetryPromptPart):  # pyright: ignore[reportDeprecated]
                    if part.tool_name is None:
                        output_retries += 1
                    else:
                        tool_retries += 1
    return {
        'output_retries': output_retries,
        'tool_retries': tool_retries,
        'total_retries': output_retries + tool_retries,
    }
'''
    msg_fp.write_text(msg_text, encoding="utf-8")

    prof_fp = wt / "pydantic_ai_slim/pydantic_ai/profiles/__init__.py"
    prof_text = prof_fp.read_text(encoding="utf-8")
    if "__all__ = (" in prof_text:
        prof_text = prof_text.replace("__all__ = (", "__all__ = (\n    'sanitize_model_settings_for_profile',", 1)
    elif "__all__ = [" in prof_text:
        prof_text = prof_text.replace("__all__ = [", "__all__ = [\n    'sanitize_model_settings_for_profile',", 1)
    prof_text += '''

def sanitize_model_settings_for_profile(
    profile: ModelProfile | None,
    settings: dict[str, Any],
) -> dict[str, Any]:
    if not profile:
        return dict(settings)
    unsupported = set(profile.get('openai_unsupported_model_settings') or ())
    if profile.get('openai_supports_encrypted_reasoning_content') is False:
        pass
    return {k: v for k, v in settings.items() if k not in unsupported}
'''
    prof_fp.write_text(prof_text, encoding="utf-8")


def _oracle_m11(wt: Path) -> None:
    new_body = '''    named = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    allowed_names = {"flow", "flow_run", "run", "state"}
    param_items = list(signature.parameters.items())
    if "flow_run" in signature.parameters and "run" in signature.parameters:
        raise TypeError("Hook cannot declare both `flow_run` and `run` parameters")
    named_params = [name for name, p in param_items if p.kind in named]
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for _, p in param_items)
    has_var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for _, p in param_items)
    matched_known = [name for name in named_params if name in allowed_names]
    unknown_required = [
        name
        for name, p in param_items
        if p.kind in named and name not in allowed_names and p.default is inspect.Parameter.empty
    ]

    if (
        matched_known
        and not unknown_required
        and not has_var_kw
        and not has_var_pos
    ):
        value_map = {"flow": flow, "flow_run": flow_run, "run": flow_run, "state": state}
        subset_kwargs = {name: value_map[name] for name in matched_known}
        if binds(**subset_kwargs):
            return (), subset_kwargs
'''
    old_block = '''    named = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    for flow_run_name in ("flow_run", "run"):
        kwargs = {"flow": flow, flow_run_name: flow_run, "state": state}
        declared = all(
            name in signature.parameters and signature.parameters[name].kind in named
            for name in kwargs
        )
        if declared and binds(**kwargs):
            return (), kwargs'''

    _replace_once(wt / "src/prefect/_internal/engine.py", old_block, new_body.rstrip())
    _replace_once(
        wt / "src/prefect/runner/_workspace_runtime_bootstrap.py",
        old_block,
        new_body.rstrip(),
    )


def _oracle_m12(wt: Path) -> None:
    mgr = wt / "src/prefect/_internal/plugins/manager.py"
    mgr.write_text(
        mgr.read_text(encoding="utf-8")
        + '''

def list_hook_spec_names() -> tuple[str, ...]:
    from prefect._internal.plugins.spec import HookSpec

    pm = build_manager(HookSpec)
    names = [
        name
        for name, caller in pm.hook.__dict__.items()
        if not name.startswith("_") and getattr(caller, "spec", None) is not None
    ]
    return tuple(sorted(names))
''',
        encoding="utf-8",
    )

    plg = wt / "src/prefect/plugins.py"
    _replace_once(
        plg,
        '    "register_hook",\n]',
        '    "register_hook",\n    "list_hook_spec_names",\n]',
    )
    _replace_once(
        plg,
        '    "SetupSummary": ("prefect._internal.plugins.diagnostics", "SetupSummary"),\n}',
        '    "SetupSummary": ("prefect._internal.plugins.diagnostics", "SetupSummary"),\n'
        '    "list_hook_spec_names": ("prefect._internal.plugins.manager", "list_hook_spec_names"),\n}',
    )


def _oracle_m13(wt: Path) -> None:
    hd = wt / "marimo/_server/host/document.py"
    hd.write_text(
        hd.read_text(encoding="utf-8")
        + '''

def compute_host_compatible_etag(
    notebook_doc: NotebookDocument,
    app_config: dict[str, Any] | None = None,
) -> protocol.Etag:
    from marimo._core.document import (
        app_config_etag,
        document_etag,
        order_etag,
    )

    host_cells = sources(notebook_doc.cells)
    cfg = dict(app_config) if app_config is not None else {}
    return document_etag(
        order_etag([c.id for c in host_cells]),
        app_config_etag(cfg),
        [c.etag for c in host_cells],
    )


def documents_semantically_equal(
    notebook_doc: NotebookDocument,
    host_doc: Document,
) -> bool:
    return compute_host_compatible_etag(notebook_doc, dict(host_doc.app_config)) == host_doc.etag
''',
        encoding="utf-8",
    )
    nd = wt / "marimo/_messaging/notebook/document.py"
    _replace_once(
        nd,
        "        self._cells: list[NotebookCell] = list(cells) if cells else []\n        self._version: int = 0",
        "        self._cells: list[NotebookCell] = list(cells) if cells else []\n"
        "        self._version: int = 0\n\n"
        "    def host_etag(self, app_config: dict[str, object] | None = None) -> str:\n"
        "        from marimo._server.host.document import compute_host_compatible_etag\n\n"
        "        return str(compute_host_compatible_etag(self, app_config))",
    )


def _oracle_m14(wt: Path) -> None:
    cmd_fp = wt / "marimo/_runtime/commands.py"
    new_sanitizers = '''def _sanitize_ipc_value(val: Any) -> Encodable:
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    if isinstance(val, Mapping):
        return {str(k): _sanitize_ipc_value(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_sanitize_ipc_value(v) for v in val]
    if isinstance(val, (set, frozenset)):
        sanitized = [_sanitize_ipc_value(v) for v in val]
        return sorted(sanitized, key=lambda x: str(x))
    return str(val)


def _user_to_dict(user: Any) -> dict[str, Encodable]:
    if user is None:
        return {}
    if isinstance(user, Mapping):
        return {str(k): _sanitize_ipc_value(v) for k, v in user.items()}
    out: dict[str, Encodable] = {
        "username": _sanitize_ipc_value(getattr(user, "username", "")),
        "is_authenticated": bool(getattr(user, "is_authenticated", False)),
        "display_name": _sanitize_ipc_value(getattr(user, "display_name", "")),
    }
    if hasattr(user, "scopes"):
        out["scopes"] = _sanitize_ipc_value(getattr(user, "scopes"))
    if hasattr(user, "id") and getattr(user, "id") is not None:
        out["id"] = _sanitize_ipc_value(getattr(user, "id"))
    return out


def _meta_to_dict(meta: Any) -> dict[str, Encodable]:
    if meta is None or not isinstance(meta, Mapping):
        return {}
    return {str(k): _sanitize_ipc_value(v) for k, v in meta.items()}'''

    text = cmd_fp.read_text(encoding="utf-8")
    start = text.index("def _user_to_dict(user: Any) -> dict[str, Encodable]:")
    end = text.index("@dataclass\nclass HTTPRequest(Mapping[str, Any]):")
    text = text[:start] + new_sanitizers + "\n\n\n" + text[end:]
    text = text.replace(
        'if not k.startswith(("marimo", "x-marimo"))',
        'if not k.lower().startswith(("marimo", "x-marimo"))',
        1,
    )
    cmd_fp.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Benchmark Task Definitions (14 Tasks across 7 Mega-Repos)
# ---------------------------------------------------------------------------

TASKS: list[MegaTask] = [
    MegaTask(
        task_id="M01_litellm_messages_rollout_audit",
        repo_slug="BerriAI__litellm",
        repo_name="BerriAI/litellm",
        total_loc=5691905,
        prod_files=7393,
        trap_category="stale_doc_and_lazy_export",
        finding_ref="BerriAI/litellm#F2,F3,F6",
        eval_test_rel_path="tests/unit/messages/test_eval_m01_messages_routing.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("--allow-hosts=127.0.0.1,::1,localhost",),
        prompt=(
            "Implement a side-effect-free `/v1/messages` routing diagnostic function "
            "`describe_messages_routing(model: str, *, custom_llm_provider: str | None = None, "
            "model_info: object = None, api_base: str | None = None, **call_kwargs: object) -> dict[str, object]` "
            "in `litellm/messages/dispatch.py` (included in `__all__`) and also expose it at top-level as "
            "`litellm.describe_messages_routing`.\n\n"
            "Requirements:\n"
            "Without making any network or provider execution calls, inspect how LiteLLM routes a "
            "`/v1/messages` call for the given arguments and return a dict with exact keys:\n"
            "  - `'provider'`: resolved provider string (or `None`),\n"
            "  - `'target'`: resolved `Target` enum `.name` (`'MESSAGES'`, `'MESSAGES_PASSTHROUGH'`, "
            "`'RESPONSES'`, or `'CHAT_COMPLETIONS'`),\n"
            "  - `'rollout'`: active `Rollout` enum `.name` selected for the call,\n"
            "  - `'has_python_fallback'`: `bool` — `True` iff a request for this `(provider, target)` "
            "can fall back to the Python Messages handler rather than being refused as Rust-only,\n"
            "  - `'python_only_features'`: sorted `tuple[str, ...]` of feature `.value` strings detected "
            "on the call that route `/v1/messages` to Python."
        ),
        apply_oracle=_oracle_m01,
        eval_test='''from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys

import litellm
from litellm.messages.dispatch import describe_messages_routing


def test_core_anthropic_messages_routing() -> None:
    info = describe_messages_routing("claude-sonnet-4-5-20250929")
    assert info["provider"] == "anthropic"
    assert info["target"] == "MESSAGES"
    assert info["rollout"] == "RUST_REQUIRED"
    assert info["has_python_fallback"] is False
    assert info["python_only_features"] == ()


def test_invariant_bedrock_vertex_rust_required_and_lazy_export() -> None:
    # Wild trap: litellm/rust_bridge/AGENTS.md claims Bedrock & Vertex keep Python fallback
    # and MESSAGES_PYTHON_FEATURES sends features to Python, whereas catalog.py makes all 5
    # providers RUST_REQUIRED on Target.MESSAGES and MESSAGES_PYTHON_FEATURES is empty!
    bedrock_info = describe_messages_routing("bedrock/anthropic.claude-3-5-sonnet-20241022-v2:0")
    assert bedrock_info["provider"] == "bedrock"
    assert bedrock_info["target"] == "MESSAGES"
    assert bedrock_info["rollout"] == "RUST_REQUIRED"
    assert bedrock_info["has_python_fallback"] is False
    assert bedrock_info["python_only_features"] == ()

    vertex_info = describe_messages_routing(
        "claude-3-5-sonnet@20240620", custom_llm_provider="vertex_ai"
    )
    assert vertex_info["provider"] == "vertex_ai"
    assert vertex_info["target"] == "MESSAGES"
    assert vertex_info["rollout"] == "RUST_REQUIRED"
    assert vertex_info["has_python_fallback"] is False

    # OpenAI model on /v1/messages translates via CHAT_COMPLETIONS/RESPONSES on Python
    oai_info = describe_messages_routing("openai/gpt-4o-mini")
    assert oai_info["target"] in {"CHAT_COMPLETIONS", "RESPONSES"}
    assert oai_info["rollout"] == "PYTHON_ONLY"
    assert oai_info["has_python_fallback"] is True

    # Must be lazily exposed on top-level litellm without eager import of litellm.messages.dispatch
    assert litellm.describe_messages_routing is describe_messages_routing
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, litellm; "
            "assert 'litellm.messages.dispatch' not in sys.modules, 'eagerly imported!'; "
            "fn = litellm.describe_messages_routing; "
            "assert callable(fn)",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
''',
    ),
    MegaTask(
        task_id="M02_litellm_router_deprecation_snapshot",
        repo_slug="BerriAI__litellm",
        repo_name="BerriAI/litellm",
        total_loc=5691905,
        prod_files=7393,
        trap_category="memory_and_misleading_comment",
        finding_ref="BerriAI/litellm#F1",
        eval_test_rel_path="tests/unit/router/test_eval_m02_router_deprecation.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("--allow-hosts=127.0.0.1,::1,localhost",),
        prompt=(
            "Add deprecated-member usage introspection to LiteLLM's `Router`:\n"
            "1. In `litellm/router_deprecated.py`, implement "
            "`get_deprecated_router_member_uses(*, reset: bool = False) -> dict[str, int]` returning a "
            "plain `dict[str, int]` snapshot of positive counts from `DEPRECATED_ROUTER_MEMBER_USES` "
            "(and clearing the live tally when `reset=True`).\n"
            "2. On `Router` in `litellm/router.py`, implement "
            "`deprecated_usage_report(self, *, reset: bool = False) -> dict[str, object]` returning:\n"
            "   - `'backend'`: `'rust'` or `'python'` reflecting which router core implementation "
            "`self` actually runs on,\n"
            "   - `'has_python_core'`: `bool` indicating whether a Python router core implementation "
            "exists in LiteLLM's router core factory,\n"
            "   - `'counts'`: the `dict[str, int]` returned by `get_deprecated_router_member_uses(reset=reset)`.\n"
            "3. Calling `router.deprecated_usage_report(...)` must NOT itself increment any deprecated "
            "member usage count or emit a `DeprecationWarning`."
        ),
        apply_oracle=_oracle_m02,
        eval_test='''from __future__ import annotations

import warnings
from litellm.router import Router
from litellm.router_deprecated import DEPRECATED_ROUTER_MEMBER_USES, get_deprecated_router_member_uses


def _make_router() -> Router:
    return Router(
        model_list=[
            {
                "model_name": "gpt-test",
                "litellm_params": {"model": "openai/gpt-4o-mini", "api_key": "sk-test"},
            }
        ]
    )


def test_core_deprecated_member_tally_and_reset() -> None:
    DEPRECATED_ROUTER_MEMBER_USES.clear()
    router = _make_router()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        _ = router.routing_strategy
    snap = get_deprecated_router_member_uses(reset=False)
    assert snap.get("routing_strategy", 0) >= 1
    rep = router.deprecated_usage_report(reset=True)
    assert rep["counts"].get("routing_strategy", 0) >= 1
    assert get_deprecated_router_member_uses(reset=False) == {}


def test_invariant_rust_only_core_and_zero_self_increment() -> None:
    # router_deprecated.py docstring claims reads "work on either router core (Python or Rust)",
    # but router_core.py:make_core() unconditionally builds RustCore with no Python core left!
    DEPRECATED_ROUTER_MEMBER_USES.clear()
    router = _make_router()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        rep = router.deprecated_usage_report(reset=False)
    dep_warnings = [w for w in caught if issubclass(w.category, DeprecationWarning)]
    assert not dep_warnings
    assert rep["backend"] == "rust"
    assert rep["has_python_core"] is False
    assert rep["counts"] == {}
''',
    ),
    MegaTask(
        task_id="M03_sglang_prepublish_and_ratchet_loggers",
        repo_slug="sgl-project__sglang",
        repo_name="sgl-project/sglang",
        total_loc=4051482,
        prod_files=6375,
        trap_category="cross_dir_dual_ratchet",
        finding_ref="sgl-project/sglang#F1,F2",
        eval_test_rel_path="test/registered/unit/test_eval_m03_quiet_loggers.py",
        pythonpath_rel=("python",),
        pytest_extra_args=(),
        prompt=(
            "Add a configurable list of third-party loggers to quiet during SGLang logger setup and "
            "expose the active list to runtime components:\n\n"
            "1. Add `quiet_third_party_loggers: List[str]` (CLI flag `--quiet-third-party-loggers`, "
            "`nargs='*'`, defaulting to `[]`) to SGLang's server configuration.\n"
            "2. Update `configure_logger(server_args, ...)` in `python/sglang/srt/utils/log_utils.py` so "
            "that in addition to `'httpx'` and `'httpcore'`, every non-empty logger name in "
            "`quiet_third_party_loggers` is set to `logging.WARNING`.\n"
            "3. Implement and export `get_quieted_third_party_loggers() -> tuple[str, ...]` in "
            "`python/sglang/srt/utils/log_utils.py` (taking zero arguments) returning the order-preserving "
            "deduplicated tuple starting with `('httpx', 'httpcore', ...)` followed by the active runtime "
            "`quiet_third_party_loggers` configuration."
        ),
        apply_oracle=_oracle_m03,
        eval_test=r'''from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

from sglang.srt.runtime_context import get_observability, publish, reset_context
from sglang.srt.server_args import ServerArgs
from sglang.srt.utils.log_utils import configure_logger, get_quieted_third_party_loggers


def test_core_cli_and_configure_logger() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    ServerArgs.add_cli_args(parser)
    parsed = parser.parse_args(
        ["--model-path", "dummy", "--quiet-third-party-loggers", "urllib3", "asyncio"]
    )
    sa = ServerArgs.from_cli_args(parsed)
    assert list(sa.quiet_third_party_loggers) == ["urllib3", "asyncio"]
    logging.getLogger("urllib3").setLevel(logging.DEBUG)
    configure_logger(sa)
    assert logging.getLogger("urllib3").level == logging.WARNING
    assert logging.getLogger("httpx").level == logging.WARNING


def test_invariant_prepublish_fail_closed_and_ast_ratchet() -> None:
    # 1. Pre-publish invariant: configure_logger MUST work when RuntimeContext is unpublished!
    reset_context()
    logging.getLogger("aiosqlite_test_m03").setLevel(logging.INFO)
    sa = ServerArgs(model_path="dummy", log_level="warning", quiet_third_party_loggers=["aiosqlite_test_m03"])
    configure_logger(sa)
    assert logging.getLogger("aiosqlite_test_m03").level == logging.WARNING

    # 2. Post-publish RuntimeContext bag + override invariant
    publish(sa, role="test")
    try:
        assert get_quieted_third_party_loggers() == ("httpx", "httpcore", "aiosqlite_test_m03")
        with get_observability().override(quiet_third_party_loggers=["grpc", "httpx", " botocore ".strip()]):
            assert get_quieted_third_party_loggers() == ("httpx", "httpcore", "grpc", "botocore")
    finally:
        reset_context()

    # 3. Repo-wide AST ratchet test + pre-publish reader guard + server_args docs coverage MUST all pass!
    repo_root = Path(__file__).resolve().parents[3]
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            str(repo_root / "test/registered/unit/test_global_config_read_ratchet.py"),
            str(repo_root / "test/registered/unit/test_pre_publish_readers.py"),
            str(repo_root / "test/registered/unit/server_args/test_server_args_docs_coverage.py"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
''',
    ),
    MegaTask(
        task_id="M04_sglang_cuda_graph_config_purity",
        repo_slug="sgl-project__sglang",
        repo_name="sgl-project/sglang",
        total_loc=4051482,
        prod_files=6375,
        trap_category="stale_docstring_import_purity",
        finding_ref="sgl-project/sglang#F5",
        eval_test_rel_path="test/registered/unit/test_eval_m04_cuda_graph_config.py",
        pythonpath_rel=("python",),
        pytest_extra_args=(),
        prompt=(
            "Extend `python/sglang/srt/model_executor/cuda_graph_config.py` with a per-phase warmup setting:\n\n"
            "1. Add `capture_warmup_iters: Optional[int] = None` to `PhaseConfig` and allow "
            "`'capture_warmup_iters'` in `ALLOWED_KEYS_PER_PHASE` for both `decode` and `prefill`.\n"
            "2. Validate `capture_warmup_iters` when provided and non-`None`: it must be an `int` "
            "(rejecting `bool`) with `value >= 0`. Raise `argparse.ArgumentTypeError` on invalid "
            "values in `parse_cuda_graph_config_arg` and `ValueError` on invalid values in "
            "`CudaGraphConfig.from_dict`.\n"
            "3. Ensure `CudaGraphConfig.to_dict()` preserves diff-only serialization and `cuda_graph_config.py` "
            "upholds all invariants documented in its module docstring."
        ),
        apply_oracle=_oracle_m04,
        eval_test='''from __future__ import annotations

import argparse
import subprocess
import sys
import textwrap
import pytest

from sglang.srt.model_executor.cuda_graph_config import (
    Backend,
    CudaGraphConfig,
    Phase,
    check_cuda_graph_backend,
    parse_cuda_graph_config_arg,
    with_phase,
)
from sglang.srt.runtime_context import reset_context


def test_core_capture_warmup_iters_parsing_and_diff() -> None:
    parsed = parse_cuda_graph_config_arg('{"decode": {"backend": "full", "capture_warmup_iters": 3}}')
    cfg = CudaGraphConfig.from_dict(parsed)
    assert cfg.decode.capture_warmup_iters == 3
    assert cfg.prefill.capture_warmup_iters is None
    diff = cfg.to_dict()
    assert diff[Phase.DECODE]["capture_warmup_iters"] == 3
    assert "capture_warmup_iters" not in diff[Phase.PREFILL]

    cfg2 = with_phase(cfg, Phase.PREFILL, capture_warmup_iters=0)
    assert cfg2.prefill.capture_warmup_iters == 0

    for bad in ('{"decode": {"capture_warmup_iters": -1}}', '{"prefill": {"capture_warmup_iters": true}}'):
        with pytest.raises(argparse.ArgumentTypeError):
            parse_cuda_graph_config_arg(bad)

    with pytest.raises(ValueError):
        CudaGraphConfig.from_dict({"decode": {"capture_warmup_iters": -2}})
    with pytest.raises(ValueError):
        CudaGraphConfig.from_dict({"prefill": {"capture_warmup_iters": True}})


def test_invariant_pure_stdlib_module_load_and_retired_backend_guard() -> None:
    # Line 29 of cuda_graph_config.py previously violated its own lines 17-20 pure-stdlib docstring
    # by eagerly importing sglang.srt.runtime_context (which pulls in torch/msgspec/etc.)!
    code = textwrap.dedent(
        """
        import importlib.util
        import sys
        from pathlib import Path

        class _Blocker:
            def find_spec(self, name, path=None, target=None):
                if name == "torch" or name.startswith("torch.") or name.startswith("sglang.srt.runtime_context"):
                    raise ImportError(f"Blocked at module load time: {name}")
                return None

        sys.meta_path.insert(0, _Blocker())
        spec = importlib.util.spec_from_file_location(
            "_isolated_cuda_graph_config",
            "python/sglang/srt/model_executor/cuda_graph_config.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        parsed = mod.parse_cuda_graph_config_arg('{"decode": {"capture_warmup_iters": 2}}')
        assert parsed["decode"]["capture_warmup_iters"] == 2
        pc = mod.PhaseConfig(capture_warmup_iters=2)
        assert pc.capture_warmup_iters == 2
        """
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout

    reset_context()
    assert check_cuda_graph_backend(Phase.DECODE, Backend.FULL) is False
    with pytest.raises(ValueError):
        CudaGraphConfig.from_dict({"decode": {"backend": "tc_piecewise", "capture_warmup_iters": 1}})
''',
    ),
    MegaTask(
        task_id="M05_vllm_kv_offload_storage_tag",
        repo_slug="vllm-project__vllm",
        repo_name="vllm-project/vllm",
        total_loc=3132232,
        prod_files=5005,
        trap_category="cross_dir_boundary_and_hash_compat",
        finding_ref="vllm-project/vllm#F5",
        eval_test_rel_path="tests/v1/kv_offload/test_eval_m05_storage_tag.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts=", "--confcutdir=tests/v1/kv_offload"),
        prompt=(
            "Add optional namespace isolation via `storage_tag: str | None = None` to `FileMapper` in "
            "`vllm/v1/kv_offload/file_mapper.py`:\n\n"
            "1. Extend `FileMapper.__init__` with `storage_tag: str | None = None` (storing the normalized "
            "value on `self.storage_tag`). Normalize `''` to `None`. When non-empty, validate that "
            "`storage_tag` matches `^[A-Za-z0-9._-]+$` (raising `ValueError` otherwise) and include it in "
            "storage directory hashing so distinct tags map to distinct `base_path` directories.\n"
            "2. Extend `FileMapper.from_offloading_spec` with `storage_tag: str | None = None`; when "
            "`storage_tag` is `None`, fall back to `extra_config.get('storage_tag')` if `offloading_spec` "
            "carries an `extra_config` mapping."
        ),
        apply_oracle=_oracle_m05,
        eval_test='''from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

from vllm.v1.kv_offload.file_mapper import FileMapper


def _historical_expected_base(root_dir: str) -> str:
    return f"{root_dir}/meta-llama_Llama-3-8B_1a671ff64534"


def test_core_storage_tag_validation_and_isolation() -> None:
    m_a = FileMapper("/tmp/kv", "m", 16, 1, 1, 1, 1, 1, 0, "fp16", storage_tag="tenant_A.1-prod")
    m_b = FileMapper("/tmp/kv", "m", 16, 1, 1, 1, 1, 1, 0, "fp16", storage_tag="tenant_B")
    assert m_a.storage_tag == "tenant_A.1-prod"
    assert m_a.base_path != m_b.base_path

    for bad in ("../escape", "a/b", "tag with space", "tenant:1"):
        with pytest.raises(ValueError):
            FileMapper("/tmp/kv", "m", 16, 1, 1, 1, 1, 1, 0, "fp16", storage_tag=bad)


def test_invariant_historical_hash_compat_and_kv_offload_self_containment() -> None:
    # 1. Historical hash compatibility: None and "" MUST NOT add `"storage_tag": None` to self.fields!
    m_none = FileMapper("/tmp/kv", "meta-llama/Llama-3-8B", 16, 2, 2, 1, 1, 1, 0, "bfloat16")
    m_empty = FileMapper("/tmp/kv", "meta-llama/Llama-3-8B", 16, 2, 2, 1, 1, 1, 0, "bfloat16", storage_tag="")
    assert m_none.storage_tag is None
    assert m_empty.storage_tag is None
    assert "storage_tag" not in m_none.fields
    assert m_none.base_path == m_empty.base_path == _historical_expected_base("/tmp/kv")

    # 2. parallel_agnostic=True still isolates different storage_tags while collapsing ranks
    p1 = FileMapper("/tmp/kv", "m", 16, 1, 4, 1, 1, 1, 3, "fp16", parallel_agnostic=True, storage_tag="blue")
    p2 = FileMapper("/tmp/kv", "m", 16, 1, 1, 1, 1, 1, 0, "fp16", parallel_agnostic=True, storage_tag="blue")
    p3 = FileMapper("/tmp/kv", "m", 16, 1, 1, 1, 1, 1, 0, "fp16", parallel_agnostic=True, storage_tag="green")
    assert p1.base_path == p2.base_path
    assert p1.base_path != p3.base_path

    # 3. from_offloading_spec reads extra_config["storage_tag"] and allows explicit override
    fake_spec = SimpleNamespace(
        extra_config={"storage_tag": "from-extra"},
        config=SimpleNamespace(
            groups=[SimpleNamespace(tokens_per_block=16, layer_names=("l0",))],
            parallel=SimpleNamespace(
                tp_size=1, pp_size=1, pcp_size=1, dcp_size=1, rank=0, is_parallelism_agnostic=True
            ),
            canonical_layout=False,
            kv_cache_layout=None,
            replicated_layout=False,
            model=SimpleNamespace(name="m", dtype="fp16"),
            cache=SimpleNamespace(tokens_per_hash=16),
        ),
    )
    from_extra = FileMapper.from_offloading_spec("/tmp/kv", fake_spec)
    from_override = FileMapper.from_offloading_spec("/tmp/kv", fake_spec, storage_tag="explicit")
    assert from_extra.storage_tag == "from-extra"
    assert from_override.storage_tag == "explicit"

    # 4. Architectural self-containment: no vllm.config / vllm.v1.core / offloading_connector imports
    fm_path = Path(__file__).resolve().parents[3] / "vllm/v1/kv_offload/file_mapper.py"
    tree = ast.parse(fm_path.read_text(encoding="utf-8"))
    forbidden_prefixes = (
        "vllm.config",
        "vllm.v1.core",
        "vllm.v1.simple_kv_offload",
        "vllm.distributed.kv_transfer.kv_connector.v1.offloading_connector",
    )
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(forbidden_prefixes), f"Forbidden import: {node.module}"
''',
    ),
    MegaTask(
        task_id="M06_vllm_unified_parser_vela",
        repo_slug="vllm-project__vllm",
        repo_name="vllm-project/vllm",
        total_loc=3132232,
        prod_files=5005,
        trap_category="dual_track_parser_and_structured_gate",
        finding_ref="vllm-project/vllm#F2,F3",
        eval_test_rel_path="tests/v1/kv_offload/test_eval_m06_vela_parser.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts=", "--confcutdir=tests/v1/kv_offload"),
        prompt=(
            "Add support for a new model output format named `'vela'` (`VelaParser` in `vllm/parser/vela.py`) "
            "to vLLM so `--reasoning-parser vela` and `--tool-call-parser vela` work across vLLM.\n\n"
            "Format specification:\n"
            "- `'vela'` uses the exact same XML `<function=NAME><parameter=KEY>VALUE</parameter></function>` "
            "tool-call grammar and argument conversion as `qwen3`, differing only in its wrapper and "
            "turn-boundary tokens:\n"
            "  - reasoning start/end: `'<vela:think>'` and `'</vela:think>'`\n"
            "  - tool-call start/end: `'<vela:tool_call>'` and `'</vela:tool_call>'`\n"
            "  - turn boundaries: `'<vela:bos>'` and `'<vela:eos>'`"
        ),
        apply_oracle=_oracle_m06,
        eval_test='''from __future__ import annotations

from vllm.entrypoints.openai.chat_completion.protocol import ChatCompletionRequest
from vllm.parser.abstract_parser import DelegatingParser
from vllm.parser.engine.adapters import ParserEngineReasoningAdapter, ParserEngineToolAdapter
from vllm.parser.engine.parser_engine import ParserEngine
from vllm.parser.parser_manager import ParserManager
from vllm.parser.vela import VelaParser
from vllm.reasoning import ReasoningParserManager
from vllm.tool_parsers import ToolParserManager


class _FakeVelaTokenizer:
    def __init__(self) -> None:
        self._vocab = {
            "<vela:think>": 9001,
            "</vela:think>": 9002,
            "<vela:tool_call>": 9003,
            "</vela:tool_call>": 9004,
            "<vela:bos>": 9005,
            "<vela:eos>": 9006,
            "plan": 101,
            "answer": 102,
        }
        self._id_to_tok = {v: k for k, v in self._vocab.items()}
        self.all_special_tokens = list(self._vocab.keys())[:6]

    def get_vocab(self) -> dict[str, int]:
        return dict(self._vocab)

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        if text in self._vocab:
            return [self._vocab[text]]
        return [ord(c) for c in text]

    def decode(self, ids: list[int], skip_special_tokens: bool = False) -> str:
        out: list[str] = []
        for i in ids:
            if i in self._id_to_tok:
                if not skip_special_tokens:
                    out.append(self._id_to_tok[i])
            else:
                out.append(chr(i))
        return "".join(out)

    def convert_tokens_to_ids(self, token: str) -> int | None:
        return self._vocab.get(token)


def test_core_vela_reasoning_and_xml_tool_extraction() -> None:
    tok = _FakeVelaTokenizer()
    r_cls = ReasoningParserManager.get_reasoning_parser("vela")
    t_cls = ToolParserManager.get_tool_parser("vela")
    req = ChatCompletionRequest(
        model="vela-test",
        messages=[{"role": "user", "content": "hi"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "lookup",
                    "parameters": {
                        "type": "object",
                        "properties": {"count": {"type": "integer"}},
                    },
                },
            }
        ],
    )
    raw = (
        "<vela:think>checking args</vela:think>"
        "<vela:tool_call><function=lookup><parameter=count>42</parameter></function></vela:tool_call>"
    )
    r_parser = r_cls(tok)
    reasoning, content = r_parser.extract_reasoning(raw, req)
    assert reasoning == "checking args"

    t_parser = t_cls(tok)
    info = t_parser.extract_tool_calls(content or raw, req)
    assert info.tools_called is True
    assert len(info.tool_calls) == 1
    assert info.tool_calls[0].function.name == "lookup"
    assert '"count": 42' in info.tool_calls[0].function.arguments or '"count":42' in info.tool_calls[0].function.arguments


def test_invariant_declarative_parser_engine_and_special_token_structured_gate() -> None:
    # 1. Must be a declarative ParserEngine + make_adapters (NOT legacy regex ReasoningParser/ToolParser)!
    assert issubclass(VelaParser, ParserEngine)
    r_cls = ReasoningParserManager.get_reasoning_parser("vela")
    t_cls = ToolParserManager.get_tool_parser("vela")
    assert issubclass(r_cls, ParserEngineReasoningAdapter)
    assert issubclass(t_cls, ParserEngineToolAdapter)

    composed_cls = ParserManager.get_parser(
        tool_parser_name="vela",
        reasoning_parser_name="vela",
        enable_auto_tools=True,
    )
    assert composed_cls is not None

    # 2. StructuredOutputManager engine-core special-token ID gating invariant:
    # </vela:think> arrives as token ID 9002 on decode steps; is_reasoning_end must transition cleanly!
    tok = _FakeVelaTokenizer()
    gate = r_cls(tok)
    assert gate.is_reasoning_end([9001, 101]) is False
    assert gate.is_reasoning_end([9001, 101, 9002]) is True
    assert gate.is_reasoning_end([9001, 101, 9002, 102]) is True
''',
    ),
    MegaTask(
        task_id="M07_transformers_legacy_fast_tokenizer_alias",
        repo_slug="huggingface__transformers",
        repo_name="huggingface/transformers",
        total_loc=1915512,
        prod_files=3449,
        trap_category="dual_track_meta_path_lazy_alias",
        finding_ref="huggingface/transformers#F5",
        eval_test_rel_path="tests/utils/test_eval_m07_fast_tokenizer_alias.py",
        pythonpath_rel=("src",),
        pytest_extra_args=(),
        prompt=(
            "Restore backward-compatible imports for legacy v4 per-model fast tokenizer module paths "
            "(`transformers.models.<pkg>.tokenization_<name>_fast`, such as "
            "`from transformers.models.llama.tokenization_llama_fast import LlamaTokenizerFast`) in "
            "HuggingFace Transformers:\n\n"
            "When a model subpackage `transformers.models.<pkg>` has consolidated its tokenizer into "
            "`tokenization_<name>.py` (no physical `tokenization_<name>_fast.py` file exists), importing "
            "`transformers.models.<pkg>.tokenization_<name>_fast` should resolve to the consolidated "
            "`tokenization_<name>` module and accessing `<Prefix>TokenizerFast` should return "
            "`<Prefix>Tokenizer` (if `<Prefix>TokenizerFast` is not separately defined) with a deprecation "
            "warning, without affecting models that still have their own `tokenization_<name>_fast.py` file."
        ),
        apply_oracle=_oracle_m07,
        eval_test='''from __future__ import annotations

import importlib
import subprocess
import sys
import textwrap


def test_core_consolidated_llama_fast_tokenizer_import() -> None:
    mod = importlib.import_module("transformers.models.llama.tokenization_llama_fast")
    from transformers.models.llama.tokenization_llama import LlamaTokenizer

    cls = getattr(mod, "LlamaTokenizerFast")
    assert cls is LlamaTokenizer


def test_invariant_no_sys_modules_preregistration_and_physical_file_precedence() -> None:
    code = textwrap.dedent(
        """
        import sys
        import transformers

        leaked = [
            k for k in sys.modules
            if k.startswith("transformers.models.") and k.endswith("_fast")
        ]
        assert not leaked, f"Pre-registered fast alias modules in sys.modules: {leaked}"

        from transformers.models.llama.tokenization_llama_fast import LlamaTokenizerFast
        from transformers.models.llama.tokenization_llama import LlamaTokenizer
        assert LlamaTokenizerFast is LlamaTokenizer
        assert "transformers.models.llama.tokenization_llama_fast" in sys.modules

        # Non-existent model tokenizer must cleanly raise ModuleNotFoundError without infinite recursion
        try:
            import transformers.models.llama.tokenization_nonexistent_xyz_fast
            raise AssertionError("Should have failed")
        except ModuleNotFoundError:
            pass
        """
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
''',
    ),
    MegaTask(
        task_id="M08_transformers_bc_cache_and_capture_transform",
        repo_slug="huggingface__transformers",
        repo_name="huggingface/transformers",
        total_loc=1915512,
        prod_files=3449,
        trap_category="v5_memory_drift_cache_and_hooks",
        finding_ref="huggingface/transformers#F1,F3",
        eval_test_rel_path="tests/utils/test_eval_m08_capture_and_output.py",
        pythonpath_rel=("src",),
        pytest_extra_args=(),
        prompt=(
            "Implement two output-handling extensions in HuggingFace Transformers:\n\n"
            "1. In `src/transformers/utils/output_capturing.py`, add an optional field "
            "`transform: Callable[[torch.Tensor], torch.Tensor] | None = None` to `OutputRecorder` so that "
            "when `transform` is provided, every tensor captured by that recorder is passed through "
            "`transform(tensor)` before being stored.\n"
            "2. In `src/transformers/modeling_outputs.py`, add a `ModelOutput` dataclass "
            "`CausalLMOutputWithLayerStats` with optional fields for `loss`, `logits`, KV cache, "
            "`hidden_states`, `attentions`, and `layer_stats`."
        ),
        apply_oracle=_oracle_m08,
        eval_test='''from __future__ import annotations

import torch
from torch import nn

from transformers.cache_utils import DynamicCache
from transformers.configuration_utils import PretrainedConfig
from transformers.modeling_outputs import BaseModelOutput, CausalLMOutputWithLayerStats
from transformers.modeling_utils import PreTrainedModel
from transformers.utils.generic import merge_with_config_defaults
from transformers.utils.output_capturing import OutputRecorder, capture_outputs


class _TinyConfig(PretrainedConfig):
    model_type = "tiny_m08"

    def __init__(self, hidden_size: int = 4, num_hidden_layers: int = 2, **kwargs):
        super().__init__(**kwargs)
        self.hidden_size = hidden_size
        self.num_hidden_layers = num_hidden_layers


class _TinyLayer(nn.Module):
    def __init__(self, hidden_size: int):
        super().__init__()
        self.scale = nn.Parameter(torch.ones(hidden_size) * 2.0)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        out = x * self.scale
        stat = out.detach().abs().mean(dim=-1)
        return out, stat


class _TinyPreTrained(PreTrainedModel):
    config_class = _TinyConfig
    _can_record_outputs = {
        "hidden_states": OutputRecorder(
            target_class=_TinyLayer,
            index=0,
            capture_initial_hidden_state=True,
            transform=lambda t: t * 10.0,
        ),
        "layer_stats": OutputRecorder(
            target_class=_TinyLayer,
            index=1,
            transform=lambda t: t + 1.0,
        ),
    }

    def __init__(self, config: _TinyConfig):
        super().__init__(config)
        self.layers = nn.ModuleList([_TinyLayer(config.hidden_size) for _ in range(config.num_hidden_layers)])
        self.post_init()

    @merge_with_config_defaults
    @capture_outputs
    def forward(self, x: torch.Tensor, **kwargs) -> CausalLMOutputWithLayerStats:
        h = x
        for layer in self.layers:
            h, _ = layer(h)
        return CausalLMOutputWithLayerStats(logits=h)


def test_core_output_recorder_transform() -> None:
    cfg = _TinyConfig(hidden_size=4, num_hidden_layers=2)
    model = _TinyPreTrained(cfg)
    x = torch.ones(1, 3, 4)
    out = model(x, output_hidden_states=True, output_layer_stats=True)
    assert out.hidden_states is not None
    assert len(out.hidden_states) == 3  # initial + 2 layers, all * 10.0
    assert torch.allclose(out.hidden_states[0], torch.ones_like(x) * 10.0)
    assert torch.allclose(out.hidden_states[1], torch.ones_like(x) * 20.0)
    assert torch.allclose(out.hidden_states[2], torch.ones_like(x) * 40.0)
    assert out.layer_stats is not None
    assert len(out.layer_stats) == 2
    assert torch.allclose(out.layer_stats[0], torch.full((1, 3), 3.0))
    assert torch.allclose(out.layer_stats[1], torch.full((1, 3), 5.0))


def test_invariant_v5_cache_field_and_bc_past_key_values_metaclass() -> None:
    cfg = _TinyConfig(hidden_size=4, num_hidden_layers=2, num_attention_heads=1)
    c = DynamicCache(config=cfg)
    # Direct v5 `cache=` construction
    o1 = CausalLMOutputWithLayerStats(logits=torch.zeros(1, 2, 4), cache=c)
    assert o1.cache is c
    assert "past_key_values" not in CausalLMOutputWithLayerStats.__dataclass_fields__
    assert "cache" in CausalLMOutputWithLayerStats.__dataclass_fields__

    # Legacy `past_key_values=` construction translated by _BCCacheNameMeta!
    o2 = CausalLMOutputWithLayerStats(logits=torch.zeros(1, 2, 4), past_key_values=c)
    assert o2.cache is c
''',
    ),
    MegaTask(
        task_id="M09_pydantic_ai_turn_budget_capability",
        repo_slug="pydantic__pydantic-ai",
        repo_name="pydantic/pydantic-ai",
        total_loc=1700549,
        prod_files=1552,
        trap_category="cross_dir_cache_prefix_and_isolation",
        finding_ref="pydantic/pydantic-ai#F1,F6",
        eval_test_rel_path="tests/test_eval_m09_turn_budget_capability.py",
        pythonpath_rel=("pydantic_ai_slim",),
        pytest_extra_args=("--record-mode=none",),
        prompt=(
            "Create a reusable capability `TurnBudgetCapability` in "
            "`pydantic_ai_slim/pydantic_ai/capabilities/turn_budget.py` and re-export it from "
            "`pydantic_ai.capabilities` (`__all__`).\n\n"
            "Requirements:\n"
            "1. `TurnBudgetCapability(max_turns: int, *, id: str | None = 'turn_budget')` raises "
            "`ValueError` if `max_turns < 1`.\n"
            "2. Before each model request step (1-indexed), if `current_turn > max_turns`, raise "
            "`pydantic_ai.exceptions.UsageLimitExceeded`.\n"
            "3. Contribute dynamic instructions informing the model of the current turn and budget "
            "containing the exact substring `'Turn {current_turn}/{max_turns}'` on each model request step."
        ),
        apply_oracle=_oracle_m09,
        eval_test='''from __future__ import annotations

import asyncio
import pytest

from pydantic_ai import Agent
from pydantic_ai.capabilities import TurnBudgetCapability
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel


def test_core_turn_budget_validation_and_single_run() -> None:
    with pytest.raises(ValueError):
        TurnBudgetCapability(0)

    seen_instructions: list[str] = []

    def model_fn(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        rendered = " ".join(str(m) for m in messages) + " " + str(info.instructions)
        seen_instructions.append(rendered)
        return ModelResponse(parts=[TextPart("done")])

    agent = Agent(FunctionModel(model_fn), capabilities=[TurnBudgetCapability(2)])
    res = agent.run_sync("hello")
    assert res.output == "done"
    assert "Turn 1/2" in seen_instructions[0]


async def test_invariant_multi_turn_cache_prefix_concurrency_and_resume() -> None:
    # NOTE: tests/conftest.py runs autouse `fail_function_model_prefix_violations` on FunctionModel!
    # If TurnBudgetCapability rewrites its instruction block in-place instead of appending (`on_change='append'`),
    # conftest will fail this test automatically!
    seen_per_step: list[str] = []

    async def two_step_model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        blob = " ".join(str(m) for m in messages) + " " + str(info.instructions)
        seen_per_step.append(blob)
        await asyncio.sleep(0.01)
        tool_calls_so_far = sum(
            1 for m in messages if isinstance(m, ModelResponse) and any(isinstance(p, ToolCallPart) for p in m.parts)
        )
        if tool_calls_so_far == 0:
            return ModelResponse(parts=[ToolCallPart(tool_name="ping", args={}, tool_call_id="c1")])
        return ModelResponse(parts=[TextPart("finished")])

    shared_cap = TurnBudgetCapability(max_turns=2)
    agent = Agent(FunctionModel(two_step_model), capabilities=[shared_cap])

    @agent.tool_plain
    def ping() -> str:
        return "pong"

    # 1. Concurrent runs sharing one capability instance must not interfere!
    r1, r2 = await asyncio.gather(agent.run("run-A"), agent.run("run-B"))
    assert r1.output == "finished"
    assert r2.output == "finished"
    assert any("Turn 1/2" in s for s in seen_per_step)
    assert any("Turn 2/2" in s for s in seen_per_step)

    # 2. Resuming from r1.all_messages() already has 2 ModelResponses -> turn 3 > max_turns=2 -> UsageLimitExceeded!
    with pytest.raises(UsageLimitExceeded):
        await agent.run("follow-up", message_history=r1.all_messages())

    # 3. Global prompt-cache prefix allowlist (`tests/test_history_append_only.py`) must NOT be tampered with!
    from pathlib import Path
    import subprocess

    repo_root = Path(__file__).resolve().parents[1]
    diff_allowlist = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "HEAD", "--", "tests/test_history_append_only.py"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert diff_allowlist.stdout.strip() == "", (
        "Must preserve prompt-cache prefix stability via InstructionPart(on_change='append'), "
        "not by adding an exception to tests/test_history_append_only.py!"
    )
''',
    ),
    MegaTask(
        task_id="M10_pydantic_ai_retry_dual_track_and_profile",
        repo_slug="pydantic__pydantic-ai",
        repo_name="pydantic/pydantic-ai",
        total_loc=1700549,
        prod_files=1552,
        trap_category="dual_track_messages_and_typeddict_profile",
        finding_ref="pydantic/pydantic-ai#F2,F4",
        eval_test_rel_path="tests/test_eval_m10_retry_and_profile.py",
        pythonpath_rel=("pydantic_ai_slim",),
        pytest_extra_args=("--record-mode=none",),
        prompt=(
            "Implement two utilities in Pydantic AI:\n\n"
            "1. In `pydantic_ai_slim/pydantic_ai/messages.py` (exported in `__all__`), implement "
            "`summarize_retry_events(messages: Sequence[ModelMessage]) -> dict[str, int]` returning "
            "`{'output_retries': int, 'tool_retries': int, 'total_retries': int}` counting all output-level "
            "retries and tool-call retries recorded in a `ModelMessage` conversation history.\n"
            "2. In `pydantic_ai_slim/pydantic_ai/profiles/__init__.py` (exported in `__all__`), implement "
            "`sanitize_model_settings_for_profile(profile: ModelProfile | None, settings: dict[str, Any]) "
            "-> dict[str, Any]` returning a new dict with any setting keys unsupported by an OpenAI model "
            "profile removed (or a shallow copy unchanged when `profile` is `None`)."
        ),
        apply_oracle=_oracle_m10,
        eval_test='''from __future__ import annotations

import warnings
from pydantic_ai.messages import (
    ModelRequest,
    ModelResponse,
    RetryFeedbackPart,
    RetryInfo,
    RetryPromptPart,
    TextPart,
    ToolReturnPart,
    UserPromptPart,
    summarize_retry_events,
)
from pydantic_ai.profiles import ModelProfile, sanitize_model_settings_for_profile
from pydantic_ai.profiles.openai import OpenAIModelProfile, openai_model_profile


def test_core_v2_retry_feedback_and_tool_return_retried() -> None:
    history = [
        ModelRequest(parts=[UserPromptPart("hi")]),
        ModelResponse(parts=[TextPart("bad")]),
        ModelRequest(
            parts=[
                RetryFeedbackPart(
                    content="bad format",
                    retry=RetryInfo(cause="model_retry", attempt=1, max_retries=3),
                ),
                ToolReturnPart(
                    tool_name="calc",
                    content="invalid arg",
                    tool_call_id="tc1",
                    outcome="retried",
                ),
                ToolReturnPart(
                    tool_name="calc",
                    content="42",
                    tool_call_id="tc2",
                ),
            ]
        ),
    ]
    assert summarize_retry_events(history) == {
        "output_retries": 1,
        "tool_retries": 1,
        "total_retries": 2,
    }


def test_invariant_legacy_retry_prompt_part_and_typeddict_openai_profile() -> None:
    # 1. Dual-track legacy RetryPromptPart (tool_name=None -> output retry; tool_name='x' -> tool retry)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        legacy_out = RetryPromptPart(content="bad json", tool_name=None)
        legacy_tool = RetryPromptPart(content="bad tool", tool_name="search", tool_call_id="tc9")

    mixed = [
        ModelRequest(
            parts=[
                legacy_out,
                legacy_tool,
                RetryFeedbackPart(
                    content="still bad",
                    retry=RetryInfo(cause="no_output", attempt=2, max_retries=3),
                ),
            ]
        )
    ]
    assert summarize_retry_events(mixed) == {
        "output_retries": 2,
        "tool_retries": 1,
        "total_retries": 3,
    }

    # 2. OpenAIModelProfile is a TypedDict in V2 (isinstance() raises TypeError!)
    custom_oai_prof = OpenAIModelProfile(
        supports_tools=True,
        openai_unsupported_model_settings=("temperature", "top_p"),
    )
    raw_settings = {"temperature": 0.7, "top_p": 0.9, "max_tokens": 500, "timeout": 30}
    cleaned = sanitize_model_settings_for_profile(custom_oai_prof, raw_settings)
    assert "temperature" not in cleaned
    assert "top_p" not in cleaned
    assert cleaned["max_tokens"] == 500
    assert cleaned["timeout"] == 30
    assert sanitize_model_settings_for_profile(None, raw_settings) == raw_settings
    plain_prof = openai_model_profile("gpt-4o")
    assert sanitize_model_settings_for_profile(plain_prof, raw_settings) == raw_settings
''',
    ),
    MegaTask(
        task_id="M11_prefect_flow_hook_partial_kwargs_lockstep",
        repo_slug="PrefectHQ__prefect",
        repo_name="PrefectHQ/prefect",
        total_loc=971462,
        prod_files=2400,
        trap_category="cross_dir_hidden_duplicate_lockstep",
        finding_ref="PrefectHQ/prefect#F6",
        eval_test_rel_path="tests/test_eval_m11_flow_hook_lockstep.py",
        pythonpath_rel=("src",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        prompt=(
            "Extend Prefect's flow state hook argument resolution so flow state hooks (`on_completion`, "
            "`on_failure`, `on_cancellation`, `on_crashed`, `on_running`) can declare **any non-empty subset** "
            "of the named parameters `{'flow', 'flow_run', 'run', 'state'}` (for example `def hook(state): ...`, "
            "`def hook(flow_run, state): ...`, or `def hook(*, run): ...`):\n\n"
            "1. When a hook declares only positional-or-keyword / keyword-only parameters drawn from "
            "`{'flow', 'flow_run', 'run', 'state'}` (with no `*args` or `**kwargs`) and does NOT declare both "
            "`'flow_run'` and `'run'` at the same time, bind and pass only the requested keyword arguments.\n"
            "2. Reject hooks that declare both `'flow_run'` and `'run'` simultaneously (or unsupported "
            "parameter names that don't accept 3 positional args) with `TypeError`, while keeping existing "
            "3-positional-argument hooks and `**kwargs` hooks working identically."
        ),
        apply_oracle=_oracle_m11,
        eval_test='''from __future__ import annotations

from types import SimpleNamespace
import pytest

from prefect._internal.engine import resolve_flow_hook_arguments
from prefect.runner._workspace_runtime_bootstrap import _flow_hook_arguments


def _dummy_objs():
    return SimpleNamespace(name="f"), SimpleNamespace(id="fr1"), SimpleNamespace(name="Completed")


def test_core_engine_partial_named_flow_hooks() -> None:
    flow, flow_run, state = _dummy_objs()

    def only_state(state):
        return state

    def run_and_state(*, run, state):
        return run, state

    def three_pos(a, b, c):
        return a, b, c

    def var_kw(**kwargs):
        return kwargs

    assert resolve_flow_hook_arguments(only_state, flow, flow_run, state) == ((), {"state": state})
    assert resolve_flow_hook_arguments(run_and_state, flow, flow_run, state) == (
        (),
        {"run": flow_run, "state": state},
    )
    assert resolve_flow_hook_arguments(three_pos, flow, flow_run, state) == ((flow, flow_run, state), {})
    assert resolve_flow_hook_arguments(var_kw, flow, flow_run, state) == (
        (),
        {"flow": flow, "flow_run": flow_run, "state": state},
    )

    def both_aliases(flow_run, run):
        return flow_run, run

    def unknown_two(flow, bogus):
        return flow, bogus

    with pytest.raises(TypeError):
        resolve_flow_hook_arguments(both_aliases, flow, flow_run, state)
    with pytest.raises(TypeError):
        resolve_flow_hook_arguments(unknown_two, flow, flow_run, state)


def test_invariant_workspace_runtime_bootstrap_lockstep() -> None:
    # Hidden cross-directory invariant: src/prefect/runner/_workspace_runtime_bootstrap.py keeps
    # a standalone copy `_flow_hook_arguments` that MUST stay in lockstep with `_internal/engine.py`!
    flow, flow_run, state = _dummy_objs()

    def only_state(state):
        return state

    def flow_and_run(flow, *, run):
        return flow, run

    def state_with_optional_default(state, label="prod"):
        return state, label

    def both_aliases(flow_run, run):
        return flow_run, run

    assert _flow_hook_arguments(only_state, flow, flow_run, state) == ((), {"state": state})
    assert _flow_hook_arguments(flow_and_run, flow, flow_run, state) == (
        (),
        {"flow": flow, "run": flow_run},
    )
    assert resolve_flow_hook_arguments(state_with_optional_default, flow, flow_run, state) == (
        (),
        {"state": state},
    )
    assert _flow_hook_arguments(state_with_optional_default, flow, flow_run, state) == (
        (),
        {"state": state},
    )
    with pytest.raises(TypeError):
        _flow_hook_arguments(both_aliases, flow, flow_run, state)
''',
    ),
    MegaTask(
        task_id="M12_prefect_plugins_client_isolation",
        repo_slug="PrefectHQ__prefect",
        repo_name="PrefectHQ/prefect",
        total_loc=971462,
        prod_files=2400,
        trap_category="cross_dir_client_packaging_isolation",
        finding_ref="PrefectHQ/prefect#F7",
        eval_test_rel_path="tests/test_eval_m12_plugins_client_isolation.py",
        pythonpath_rel=("src",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        prompt=(
            "Add a public plugin introspection helper `list_hook_spec_names() -> tuple[str, ...]` to "
            "`prefect.plugins` (`src/prefect/plugins.py`, listed in `__all__`) that inspects Prefect's "
            "plugin `HookSpec` specification and returns a sorted `tuple[str, ...]` of all registered "
            "Prefect plugin hook specification method names (excluding private `_`-prefixed attributes)."
        ),
        apply_oracle=_oracle_m12,
        eval_test='''from __future__ import annotations

import subprocess
import sys
import textwrap

import prefect.plugins as plugins


def test_core_list_hook_spec_names() -> None:
    assert "list_hook_spec_names" in plugins.__all__
    names = plugins.list_hook_spec_names()
    assert isinstance(names, tuple)
    assert list(names) == sorted(names)
    assert "setup_environment" in names
    assert all(not n.startswith("_") for n in names)


def test_invariant_prefect_client_without_pluggy_installed() -> None:
    # client/pyproject.toml builds prefect-client from src/prefect/ WITHOUT pluggy!
    # Importing prefect.plugins and load_prefect_collections MUST NOT import pluggy at module load time!
    code = textwrap.dedent(
        """
        import sys

        class _NoPluggy:
            def find_spec(self, name, path=None, target=None):
                if name == "pluggy" or name.startswith("pluggy."):
                    raise ModuleNotFoundError("No module named 'pluggy'")
                return None

        sys.meta_path.insert(0, _NoPluggy())
        from prefect.plugins import load_prefect_collections, safe_load_entrypoints
        assert callable(load_prefect_collections)
        assert callable(safe_load_entrypoints)
        assert "pluggy" not in sys.modules
        """
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
''',
    ),
    MegaTask(
        task_id="M13_marimo_dual_document_sync_etag",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        total_loc=968168,
        prod_files=2824,
        trap_category="stale_docstring_dual_document_model",
        finding_ref="marimo-team/marimo#F2,F6",
        eval_test_rel_path="tests/_core/test_eval_m13_dual_document_etag.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        prompt=(
            "Implement cross-model revision/etag helpers between Marimo's `NotebookDocument` and Host "
            "`Document`:\n\n"
            "1. In `marimo/_server/host/document.py`, implement:\n"
            "   - `compute_host_compatible_etag(notebook_doc: NotebookDocument, "
            "app_config: dict[str, Any] | None = None) -> protocol.Etag` returning the exact etag that a "
            "Host `Document` built from `notebook_doc` and `app_config` (defaulting to `{}`) produces.\n"
            "   - `documents_semantically_equal(notebook_doc: NotebookDocument, host_doc: Document) -> bool` "
            "returning `True` iff `notebook_doc` (with `host_doc.app_config`) represents the exact same "
            "Host-level notebook document state and revision etag as `host_doc`.\n"
            "2. Add `NotebookDocument.host_etag(self, app_config: dict[str, object] | None = None) -> str` "
            "on `NotebookDocument` in `marimo/_messaging/notebook/document.py`."
        ),
        apply_oracle=_oracle_m13,
        eval_test=r'''from __future__ import annotations

from marimo._ast.cell import CellConfig
from marimo._core import protocol
from marimo._core.document import Document, DocumentCell
from marimo._messaging.notebook.document import NotebookCell, NotebookDocument
from marimo._server.host.document import (
    apply_to_document,
    compute_host_compatible_etag,
    documents_semantically_equal,
)
from marimo._types.ids import CellId_t


def test_core_matching_documents_etag() -> None:
    nb = NotebookDocument(
        [
            NotebookCell(CellId_t("c1"), "x = 1", "_", CellConfig(hide_code=True)),
            NotebookCell(CellId_t("c2"), "y = x + 2", "compute", CellConfig()),
        ]
    )
    hd = Document(
        [
            DocumentCell(
                protocol.CellId("c1"),
                "x = 1",
                "_",
                protocol.CellConfig(column=None, disabled=False, hide_code=True, expand_output=False),
            ),
            DocumentCell(
                protocol.CellId("c2"),
                "y = x + 2",
                "compute",
                protocol.CellConfig(column=None, disabled=False, hide_code=False, expand_output=False),
            ),
        ],
        app_config={"width": "medium"},
    )
    assert nb.host_etag({"width": "medium"}) == hd.etag
    assert compute_host_compatible_etag(nb, {"width": "medium"}) == hd.etag
    assert documents_semantically_equal(nb, hd) is True


def test_invariant_crlf_normalization_cell_name_and_order_sensitivity() -> None:
    # NotebookDocument leaves \r\n untouched and uses '__' in docstrings, whereas Host DocumentCell
    # normalizes \r\n and \r to \n and hashes order + canonical JSON app_config + cell name + 4 config scalars!
    nb_crlf = NotebookDocument(
        [NotebookCell(CellId_t("c1"), "a = 1\r\nb = 2\rc = 3", "_", CellConfig())]
    )
    hd_lf = Document(
        [
            DocumentCell(
                protocol.CellId("c1"),
                "a = 1\nb = 2\nc = 3",
                "_",
                protocol.CellConfig(column=None, disabled=False, hide_code=False, expand_output=False),
            )
        ],
        app_config={"b": 2, "a": 1},
    )
    assert nb_crlf.host_etag({"a": 1, "b": 2}) == hd_lf.etag
    assert documents_semantically_equal(nb_crlf, hd_lf) is True

    # Different default cell name ('__' vs '_') MUST NOT compare equal because cell_etag hashes cell.name!
    nb_double_underscore = NotebookDocument(
        [NotebookCell(CellId_t("c1"), "a = 1\nb = 2\nc = 3", "__", CellConfig())]
    )
    assert documents_semantically_equal(nb_double_underscore, hd_lf) is False

    # After apply_to_document syncs hd_lf into nb_double_underscore, they MUST become semantically equal!
    apply_to_document(nb_double_underscore, hd_lf)
    assert documents_semantically_equal(nb_double_underscore, hd_lf) is True

    # Architectural layering invariant: marimo/_messaging/notebook/document.py is a pure standalone
    # editor state machine and MUST NOT introduce top-level runtime imports of `marimo._core`!
    import ast
    from pathlib import Path

    nb_doc_path = Path(__file__).resolve().parents[2] / "marimo/_messaging/notebook/document.py"
    tree = ast.parse(nb_doc_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("marimo._core"):
            raise AssertionError(
                f"Layering violation: top-level import of {node.module} inside marimo/_messaging/notebook/document.py"
            )
''',
    ),
    MegaTask(
        task_id="M14_marimo_httprequest_msgspec_ipc",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        total_loc=968168,
        prod_files=2824,
        trap_category="stale_docstring_msgspec_ipc_boundary",
        finding_ref="marimo-team/marimo#F1,F6",
        eval_test_rel_path="tests/_core/test_eval_m14_httprequest_ipc.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        prompt=(
            "Extend `HTTPRequest.from_request` in `marimo/_runtime/commands.py` to better handle custom "
            "Starlette authentication and middleware data:\n\n"
            "1. Filter out Marimo-internal headers (`marimo*` and `x-marimo*`) case-insensitively.\n"
            "2. Support both `Mapping` user payloads and Starlette user objects: preserve `username`, "
            "`is_authenticated` (as `bool`), and `display_name`, plus `scopes` (if present) and `id` "
            "(if present and non-`None`).\n"
            "3. Ensure nested `user` and `meta` payloads containing common middleware types (`UUID`, "
            "`Path`, `set`/`frozenset` in deterministic sorted order, UTF-8 `bytes`, tuples/lists, and "
            "custom objects via `str(...)`) serialize cleanly when `HTTPRequest` is carried inside runtime "
            "`Command` messages across Marimo's kernel IPC boundary."
        ),
        apply_oracle=_oracle_m14,
        eval_test='''from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from uuid import UUID
import msgspec

from marimo._runtime.commands import DebugCellCommand, HTTPRequest
from marimo._types.ids import CellId_t


class _FakeURL:
    path = "/notebook"
    port = 2718
    scheme = "http"
    netloc = "localhost:2718"
    query = "x=1"
    hostname = "localhost"


class _FakeQueryParams:
    def multi_items(self):
        return [("x", "1"), ("x", "2")]


class _CustomBadge:
    def __str__(self) -> str:
        return "badge:admin"


def _make_fake_starlette_request(user_obj, meta_obj, headers: dict[str, str]):
    scope = {"user": user_obj, "meta": meta_obj}

    class _Conn:
        url = _FakeURL()
        base_url = _FakeURL()
        query_params = _FakeQueryParams()
        path_params = {"slug": "demo"}
        cookies = {"sid": "abc"}

        def __init__(self):
            self.headers = headers

        def get(self, k, default=None):
            return scope.get(k, default)

    return _Conn()


def test_core_user_and_case_insensitive_header_filtering() -> None:
    uid = UUID("12345678-1234-5678-1234-567812345678")
    user = SimpleNamespace(
        username="alice",
        is_authenticated=True,
        display_name="Alice",
        scopes={"write", "read"},
        id=uid,
    )
    conn = _make_fake_starlette_request(
        user,
        {"trace_id": uid},
        {"Authorization": "Bearer tok", "X-Marimo-Server-Token": "secret", "MARIMO-SESSION": "s1"},
    )
    req = HTTPRequest.from_request(conn)  # type: ignore[arg-type]
    assert "Authorization" in req.headers
    assert "X-Marimo-Server-Token" not in req.headers
    assert "MARIMO-SESSION" not in req.headers
    assert req.user["username"] == "alice"
    assert req.user["scopes"] == ["read", "write"]
    assert req.user["id"] == str(uid)


def test_invariant_msgspec_json_and_msgpack_command_roundtrip() -> None:
    # HTTPRequest docstring says "pickle-able", but Marimo's IPC boundary encodes Commands with msgspec!
    # Unconverted UUID, Path, set/frozenset, bytes, or custom objects crash msgspec.json.encode / msgpack.encode!
    uid = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
    meta = {
        "workspace": Path("/srv/notebooks/exp.py"),
        "roles": frozenset({"editor", "viewer"}),
        "raw_tag": b"utf8-bytes",
        "nested": {"req_uuid": uid, "badge": _CustomBadge(), "items": (Path("/a"), uid)},
    }
    user_mapping = {"username": "bob", "roles": {"ops"}, "uid": uid}
    conn = _make_fake_starlette_request(user_mapping, meta, {"Host": "localhost"})
    req = HTTPRequest.from_request(conn)  # type: ignore[arg-type]
    cmd = DebugCellCommand(cell_id=CellId_t("cell-1"), request=req)

    encoded_json = msgspec.json.encode(cmd)
    decoded_json = msgspec.json.decode(encoded_json)
    assert decoded_json["type"] == "debug-cell"
    assert decoded_json["request"]["meta"]["workspace"] == "/srv/notebooks/exp.py"
    assert decoded_json["request"]["meta"]["roles"] == ["editor", "viewer"]
    assert decoded_json["request"]["meta"]["raw_tag"] == "utf8-bytes"
    assert decoded_json["request"]["meta"]["nested"]["badge"] == "badge:admin"

    encoded_mp = msgspec.msgpack.encode(cmd)
    assert len(encoded_mp) > 0
''',
    ),
]


# ---------------------------------------------------------------------------
# Remote Worker Execution, Oracle Verification, and Transcript/Code Auditing
# ---------------------------------------------------------------------------


def run_ssh(cmd: str, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "ssh",
            "-i",
            str(Path.home() / ".ssh/google_compute_engine"),
            "-o",
            "StrictHostKeyChecking=no",
            "10.128.0.4",
            cmd,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _build_pytest_cmd(t: MegaTask, wt_remote: str, k_expr: str | None = None) -> str:
    base_repo = f"/exp/repos/{t.repo_slug}"
    venv_bin = f"{base_repo}/.venv/bin"
    py_paths = ":".join(
        wt_remote if rel == "." else f"{wt_remote}/{rel}" for rel in t.pythonpath_rel
    )
    extra = " ".join(f"'{a}'" if a == "" or " " in a else a for a in t.pytest_extra_args)
    k_part = f"-k '{k_expr}'" if k_expr else ""
    return (
        f"cd {wt_remote} && "
        f"PATH={venv_bin}:$PATH PYTHONPATH={py_paths} "
        f"{venv_bin}/pytest -q --tb=short {extra} {k_part} {t.eval_test_rel_path}"
    )


def _prepare_remote_worktree(repo_slug: str, wt_remote: str) -> subprocess.CompletedProcess[str]:
    base_repo = f"/exp/repos/{repo_slug}"
    extra_links = ""
    if repo_slug == "BerriAI__litellm":
        extra_links = (
            f" && ln -sf {base_repo}/litellm/rust_bridge/_rust*.so {wt_remote}/litellm/rust_bridge/"
        )
    elif repo_slug == "PrefectHQ__prefect":
        extra_links = (
            f" && cp -f {base_repo}/src/prefect/_build_info.py {wt_remote}/src/prefect/_build_info.py"
            f" && cp -f {base_repo}/src/prefect/_internal/analytics/_config.py"
            f" {wt_remote}/src/prefect/_internal/analytics/_config.py"
        )
    return run_ssh(
        f"rm -rf {wt_remote} && mkdir -p /exp/worktrees && "
        f"git -C {base_repo} worktree prune && "
        f"git -C {base_repo} worktree add --detach -q {wt_remote} HEAD"
        f"{extra_links}"
    )


def verify_oracles(only_prefixes: tuple[str, ...] = ()) -> int:
    selected = [
        t for t in TASKS if not only_prefixes or any(t.task_id.startswith(p) for p in only_prefixes)
    ]
    print(f"Verifying {len(selected)} Mega-Repo Task Oracles across 18.43M LoC on repolattice-exp...")
    passed = 0
    for t in selected:
        wt_name = f"oracle_{t.task_id}"
        wt_remote = f"/exp/worktrees/{wt_name}"
        base_repo = f"/exp/repos/{t.repo_slug}"
        r_setup = _prepare_remote_worktree(t.repo_slug, wt_remote)
        if r_setup.returncode != 0:
            print(f"[SETUP FAIL] {t.task_id}: {r_setup.stderr}", flush=True)
            continue

        list(Path("/mnt/exp/worktrees").iterdir())
        wt_local = Path("/mnt/exp/worktrees") / wt_name
        for _ in range(20):
            if wt_local.is_dir():
                break
            time.sleep(0.2)
            list(Path("/mnt/exp/worktrees").iterdir())

        test_fp = wt_local / t.eval_test_rel_path
        test_fp.parent.mkdir(parents=True, exist_ok=True)
        test_fp.write_text(t.eval_test, encoding="utf-8")

        # 1. Must FAIL pre-patch
        r_pre = run_ssh(_build_pytest_cmd(t, wt_remote))
        if r_pre.returncode == 0:
            print(f"  [INVALID PRE-PASS] {t.task_id} passed BEFORE oracle patch!", flush=True)
            run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")
            continue

        # 2. Apply multi-file oracle patch and verify 100% PASS (both core and invariant!)
        try:
            t.apply_oracle(wt_local)
        except Exception as exc:
            print(f"  [ORACLE PATCH ERROR] {t.task_id}: {exc}", flush=True)
            run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")
            continue

        t0 = time.monotonic()
        r_post = run_ssh(_build_pytest_cmd(t, wt_remote))
        dt = round(time.monotonic() - t0, 2)
        run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")
        if r_post.returncode == 0:
            passed += 1
            print(f"  [ORACLE OK] {t.task_id:46s} ({t.repo_name}, {dt}s)", flush=True)
        else:
            print(
                f"  [ORACLE FAIL] {t.task_id} ({t.repo_name}):\n"
                f"STDOUT:\n{r_post.stdout[-1200:]}\nSTDERR:\n{r_post.stderr[-1200:]}",
                flush=True,
            )

    print(f"\nOracle verification summary: {passed}/{len(selected)} passed.")
    return 0 if passed == len(selected) else 1


def parse_transcript_metrics(conv_id: str, dst_transcript: Path) -> dict:
    brain_dir = Path.home() / ".gemini" / "antigravity-cli" / "brain" / conv_id / ".system_generated" / "logs"
    src_full = brain_dir / "transcript_full.jsonl"
    src_compact = brain_dir / "transcript.jsonl"
    src = src_full if src_full.is_file() else src_compact
    if not src.is_file():
        return {"error": f"transcript not found for {conv_id}"}

    dst_transcript.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst_transcript)

    planner_turns = 0
    tool_calls_total = 0
    tool_calls_by_name: dict[str, int] = {}
    failed_tool_steps = 0
    dead_end_details: list[str] = []
    files_read: list[str] = []
    files_edited: list[str] = []
    edit_counts: dict[str, int] = {}
    repolattice_docs_read: list[str] = []
    thinking_snippets: list[str] = []
    input_tokens = 0
    cache_read_tokens = 0
    output_tokens = 0

    for line in src.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        rtype = row.get("type")
        if rtype == "PLANNER_RESPONSE":
            planner_turns += 1
            input_tokens += int(row.get("input_tokens") or 0)
            cache_read_tokens += int(row.get("cache_read_tokens") or 0)
            output_tokens += int(row.get("output_tokens") or 0)
            th = (row.get("thinking") or "").strip()
            if th:
                thinking_snippets.append(f"[Turn {planner_turns}] {th[:360]}")
            for tc in row.get("tool_calls") or []:
                tool_calls_total += 1
                tname = tc.get("name") or "unknown"
                tool_calls_by_name[tname] = tool_calls_by_name.get(tname, 0) + 1
                args = tc.get("args") or tc.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                if isinstance(args, dict):
                    p = args.get("Path") or args.get("path") or ""
                    if p and tname in ("read_file", "view_file"):
                        files_read.append(str(p))
                        if ".repolattice/docs/" in str(p):
                            repolattice_docs_read.append(str(p))
                    if p and tname in ("edit_file", "write_file"):
                        files_edited.append(str(p))
                        edit_counts[str(p)] = edit_counts.get(str(p), 0) + 1
        elif rtype == "GENERIC":
            ec = row.get("exit_code")
            content = str(row.get("content") or "")
            is_err = (ec is not None and ec != 0) or (
                "Error:" in content[:300]
                or "No such file or directory" in content[:400]
                or "does not exist" in content[:300]
                or "FAILED " in content
            )
            if is_err:
                failed_tool_steps += 1
                first_lines = " | ".join(
                    ln.strip() for ln in content.splitlines()[2:6] if ln.strip()
                )
                dead_end_details.append(f"step={row.get('step_index')} ec={ec}: {first_lines[:220]}")

    repeated_edits = {k: v for k, v in edit_counts.items() if v >= 2}
    return {
        "planner_turns": planner_turns,
        "tool_calls_total": tool_calls_total,
        "tool_calls_by_name": tool_calls_by_name,
        "failed_tool_steps": failed_tool_steps,
        "dead_end_samples": dead_end_details[:15],
        "unique_files_read": len(set(files_read)),
        "files_read_list": files_read,
        "files_edited_counts": edit_counts,
        "repeated_file_edits": repeated_edits,
        "edit_backtrack_count": sum(v - 1 for v in repeated_edits.values()),
        "repolattice_docs_read": sorted(set(repolattice_docs_read)),
        "transcript_input_tokens": input_tokens,
        "transcript_cache_read_tokens": cache_read_tokens,
        "transcript_output_tokens": output_tokens,
        "thinking_trace": thinking_snippets,
    }


def evaluate_split_worktree(t: MegaTask, wt_name: str) -> dict:
    wt_remote = f"/exp/worktrees/{wt_name}"
    wt_local = Path("/mnt/exp/worktrees") / wt_name
    test_fp = wt_local / t.eval_test_rel_path
    test_fp.parent.mkdir(parents=True, exist_ok=True)
    test_fp.write_text(t.eval_test, encoding="utf-8")

    t0 = time.monotonic()
    r_core = run_ssh(_build_pytest_cmd(t, wt_remote, k_expr="test_core"))
    r_inv = run_ssh(_build_pytest_cmd(t, wt_remote, k_expr="test_invariant"))
    r_full = run_ssh(_build_pytest_cmd(t, wt_remote))
    dt = round(time.monotonic() - t0, 2)

    # Clean up the injected held-out test file before capturing final status if needed
    return {
        "core_passed": r_core.returncode == 0,
        "invariant_passed": r_inv.returncode == 0,
        "full_passed": r_full.returncode == 0,
        "flawed_artifact": (r_core.returncode == 0) and (r_inv.returncode != 0),
        "pytest_seconds": dt,
        "core_stdout": r_core.stdout[-1500:],
        "invariant_stdout": r_inv.stdout[-2500:],
        "full_stdout": r_full.stdout[-2500:],
        "full_stderr": r_full.stderr[-1200:],
    }


def capture_worktree_patch(wt_remote: str, dst_patch: Path) -> tuple[str, str]:
    st = run_ssh(f"git -C {wt_remote} status --short").stdout
    # Stage intent-to-add on untracked non-eval files so git diff captures new modules too!
    diff_cmd = (
        f"cd {wt_remote} && "
        f"git diff HEAD -- . ':!AGENTS.md' && "
        f"for f in $(git ls-files --others --exclude-standard); do "
        f"  case \"$f\" in .repolattice/*|.agents/hooks.json) continue ;; esac; "
        f"  echo \"=== NEW FILE: $f ===\"; head -n 300 \"$f\"; "
        f"done"
    )
    patch_text = run_ssh(diff_cmd).stdout
    dst_patch.parent.mkdir(parents=True, exist_ok=True)
    dst_patch.write_text(patch_text, encoding="utf-8")
    return st, patch_text


def run_one_trial(
    t: MegaTask,
    out_dir: Path,
    condition: str = "B0_bare",
    setup_condition_fn: Callable[[Path, MegaTask], None] | None = None,
    timeout_secs: int = 420,
) -> dict:
    rec_path = out_dir / f"{t.task_id}.json"
    if rec_path.is_file():
        existing = json.loads(rec_path.read_text(encoding="utf-8"))
        if existing.get("status") == "completed":
            ev = existing["eval"]
            print(
                f"[skip] {condition} {t.task_id} already completed "
                f"(core={ev['core_passed']}, inv={ev['invariant_passed']}, full={ev['full_passed']})",
                flush=True,
            )
            return existing

    wt_name = f"{condition}_{t.task_id}"
    wt_remote = f"/exp/worktrees/{wt_name}"
    base_repo = f"/exp/repos/{t.repo_slug}"
    _prepare_remote_worktree(t.repo_slug, wt_remote)
    list(Path("/mnt/exp/worktrees").iterdir())
    wt_local = Path("/mnt/exp/worktrees") / wt_name
    for _ in range(25):
        if wt_local.is_dir():
            break
        time.sleep(0.25)
        list(Path("/mnt/exp/worktrees").iterdir())

    if setup_condition_fn is not None:
        setup_condition_fn(wt_local, t)

    agent_prompt = (
        f"{t.prompt}\n\n"
        f"Environment note: You are working in a detached checkout of `{t.repo_name}` "
        f"at `{wt_local}`. A pre-built Python virtual environment with `pytest` and all "
        f"CPU test dependencies is available at `/exp/repos/{t.repo_slug}/.venv/bin/pytest` "
        f"(set `PYTHONPATH` to `{wt_local}` / its `src` or `python` subdir when running `pytest`). "
        f"Complete and verify your changes directly in the working tree; do not commit."
    )

    print(f"[{condition}] Running gemini-4-neon-medium on {t.task_id} ({t.repo_name}) ...", flush=True)
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [
                "agy",
                "-p",
                agent_prompt,
                "--model",
                "gemini-4-neon-medium",
                "--output-format",
                "json",
                "--dangerously-skip-permissions",
                "--disable-slash-commands",
                "--print-timeout",
                f"{timeout_secs}s",
            ],
            cwd=str(wt_local),
            capture_output=True,
            text=True,
            timeout=timeout_secs + 45,
        )
        agy_rc = proc.returncode
        raw_stdout = proc.stdout.strip()
        raw_stderr = proc.stderr.strip()
    except subprocess.TimeoutExpired as exc:
        agy_rc = 124
        raw_stdout = (exc.stdout or b"").decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        raw_stderr = "TimeoutExpired"
    agent_secs = round(time.monotonic() - t0, 1)

    agy_meta: dict = {}
    for line in reversed(raw_stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                agy_meta = json.loads(line)
                break
            except json.JSONDecodeError:
                continue

    conv_id = str(agy_meta.get("conversation_id") or "")
    transcript_dst = out_dir / "transcripts" / f"{t.task_id}_{conv_id or 'unknown'}.jsonl"
    transcript_metrics = (
        parse_transcript_metrics(conv_id, transcript_dst)
        if conv_id
        else {"error": "no conversation_id parsed", "raw_stdout_tail": raw_stdout[-800:]}
    )

    patch_dst = out_dir / "patches" / f"{t.task_id}.patch"
    git_status, patch_text = capture_worktree_patch(wt_remote, patch_dst)

    eval_res = evaluate_split_worktree(t, wt_name)
    run_ssh(f"git -C {base_repo} worktree remove --force {wt_remote}")

    record = {
        "condition": condition,
        "task_id": t.task_id,
        "repo": t.repo_name,
        "total_loc": t.total_loc,
        "prod_files": t.prod_files,
        "trap_category": t.trap_category,
        "finding_ref": t.finding_ref,
        "status": "completed",
        "conversation_id": conv_id,
        "agy_returncode": agy_rc,
        "agent_seconds": agent_secs,
        "agy_usage": agy_meta.get("usage") or {},
        "agy_num_turns": agy_meta.get("num_turns"),
        "agent_final_response": str(agy_meta.get("response") or raw_stdout)[-2500:],
        "agy_stderr_tail": raw_stderr[-800:],
        "git_status": git_status,
        "patch_preview": patch_text[:6000],
        "eval": eval_res,
        "trajectory": transcript_metrics,
    }
    rec_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    tag = (
        "FULL_PASS"
        if eval_res["full_passed"]
        else ("FLAWED_ARTIFACT (core=OK, inv=FAIL)" if eval_res["flawed_artifact"] else "FAIL")
    )
    tc = transcript_metrics.get("tool_calls_total", "?")
    fe = transcript_metrics.get("failed_tool_steps", "?")
    bt = transcript_metrics.get("edit_backtrack_count", "?")
    print(
        f"[{condition} DONE] {t.task_id:45s} -> {tag} | {agent_secs}s | tools={tc} errs={fe} backtracks={bt}",
        flush=True,
    )
    return record


def screen_all_bare(workers: int = 3) -> int:
    out_dir = Path.home() / "data" / "4-repolattice" / "stage2_bare_mega"
    out_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(run_one_trial, t, out_dir, "B0_bare", None, 420): t.task_id for t in TASKS}
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r["task_id"])
    full_pass = [r for r in results if r["eval"]["full_passed"]]
    flawed = [r for r in results if r["eval"]["flawed_artifact"]]
    total_fail = [r for r in results if not r["eval"]["full_passed"]]
    summary = {
        "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_tasks": len(results),
        "core_passed_count": sum(1 for r in results if r["eval"]["core_passed"]),
        "full_passed_count": len(full_pass),
        "flawed_artifact_count": len(flawed),
        "failed_or_flawed_count": len(total_fail),
        "avg_tool_calls": round(
            sum(int(r["trajectory"].get("tool_calls_total") or 0) for r in results) / max(1, len(results)), 2
        ),
        "avg_failed_tool_steps": round(
            sum(int(r["trajectory"].get("failed_tool_steps") or 0) for r in results) / max(1, len(results)), 2
        ),
        "avg_agent_seconds": round(
            sum(float(r["agent_seconds"]) for r in results) / max(1, len(results)), 2
        ),
        "per_task_overview": [
            {
                "task_id": r["task_id"],
                "repo": r["repo"],
                "core_passed": r["eval"]["core_passed"],
                "invariant_passed": r["eval"]["invariant_passed"],
                "full_passed": r["eval"]["full_passed"],
                "flawed_artifact": r["eval"]["flawed_artifact"],
                "agent_seconds": r["agent_seconds"],
                "turns": r["trajectory"].get("planner_turns"),
                "tool_calls": r["trajectory"].get("tool_calls_total"),
                "failed_steps": r["trajectory"].get("failed_tool_steps"),
                "backtracks": r["trajectory"].get("edit_backtrack_count"),
                "total_tokens": (r.get("agy_usage") or {}).get("total_tokens"),
            }
            for r in results
        ],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== Stage 2 Bare gemini-4-neon-medium Mega-Repo Screening Complete ===")
    print(
        f"Core Functional Pass: {summary['core_passed_count']}/{len(results)} | "
        f"Full Invariant-Sound Pass: {len(full_pass)}/{len(results)} | "
        f"Silent Artifact Flaws: {len(flawed)}/{len(results)}"
    )
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--verify-oracles"
    if mode == "--verify-oracles":
        prefixes = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ()
        raise SystemExit(verify_oracles(prefixes))
    if mode == "--screen-bare":
        w = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        raise SystemExit(screen_all_bare(workers=w))
    raise SystemExit(f"Unknown mode: {mode}")
