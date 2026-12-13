#!/usr/bin/env python3
"""Stage 3: RepoLattice Constraint-Spectrum & Sequential Write-Synchronization Experiments.

Implements:
  1. Schema-validated `.repolattice/` decompositions across all 7 mega-repositories (`18.43M` LoC)
     for every point on the constraint spectrum:
       - `B0_bare`: Untouched repository working tree (no `.repolattice/`, no extra root guide).
       - `B1_monolithic_agents_md`: Single root `AGENTS.md` containing the repository's complete
         architectural & cross-cutting invariant reference (identical factual content to `C3`,
         static whole-repo context, zero RepoLattice hooks).
       - `C1_dir_tree`: Strict physical directory hierarchy (`align_to_directories = true`,
         `disjoint_within_view = true`, `max_views = 1`, `require_full_coverage = true`).
       - `C2_sem_tree`: Single-view semantic partition (`align_to_directories = false`,
         `disjoint_within_view = true`, `max_views = 1`, `require_full_coverage = true`).
       - `C3_multi_view`: Multi-view AND-OR orthogonal hierarchy (`align_to_directories = false`,
         `disjoint_within_view = true`, `max_views = 3`, `require_full_coverage = true`).
       - `C4_overlap_dag`: Flexible bounded-degree overlapping DAG (`require_full_coverage = false`,
         `align_to_directories = false`, `disjoint_within_view = false`, `max_modules_per_file = 6`).
  2. Experiment 1 runner (`--run-exp1`): Evaluates all selected Stage 2 benchmark tasks across
     conditions (`B0_bare`, `B1_monolithic_agents_md`, `C1_dir_tree`, `C2_sem_tree`,
     `C3_multi_view`, `C4_overlap_dag`), recording full code patches, split `core`/`invariant`
     outcomes, and `.jsonl` trajectory friction metrics (including `.repolattice/docs/*.md` reads).
  3. Experiment 2 runner (`--run-exp2`): Sequential two-turn code-evolution & write-synchronization
     benchmark across 4 mega-repositories (`litellm`, `sglang`, `prefect`, `marimo`), comparing:
       - `Unchecked_Static_Docs` (no `Stop` / `pre-commit` doc-sync enforcement during Turn A refactor)
       - `RepoLattice_Write_Sync` (zero-CLI `Stop` + Git `pre-commit` hook active during Turn A refactor)
     Measuring Turn A spontaneous vs. hook-guided doc update recall/precision, doc blast radius,
     and Turn B downstream agent pass rate (stale-doc poisoning resistance).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from repolattice import PRESETS, install_git_hook, validate_lattice
import stage2_mega_tasks as s2


HOOKS_JSON_CONTENT = json.dumps(
    {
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
            "Stop": [
                {
                    "type": "command",
                    "command": '"/usr/bin/python3" -m repolattice.cli hook stop',
                    "timeout": 30,
                }
            ],
        }
    },
    indent=2,
)


def _write_manifest_and_docs(
    wt: Path,
    *,
    tracked_globs: list[str],
    exclude_globs: list[str],
    preset: str,
    modules: list[dict[str, object]],
    install_hooks: bool = True,
) -> None:
    rl_dir = wt / ".repolattice"
    docs_dir = rl_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    c = dict(PRESETS[preset])
    c["max_doc_lines"] = 60

    lines: list[str] = [
        "[lattice]",
        f"tracked_globs = {json.dumps(tracked_globs)}",
        f"exclude_globs = {json.dumps(exclude_globs)}",
        "",
        "[constraints]",
        f"require_full_coverage = {'true' if c['require_full_coverage'] else 'false'}",
        f"align_to_directories = {'true' if c['align_to_directories'] else 'false'}",
        f"disjoint_within_view = {'true' if c['disjoint_within_view'] else 'false'}",
        f"max_views = {c['max_views']}",
        f"max_modules_per_file = {c['max_modules_per_file']}",
        f"max_doc_lines = {c['max_doc_lines']}",
        "",
    ]

    for m in modules:
        mod_id = str(m["id"])
        doc_rel = f"docs/{mod_id}.md"
        (rl_dir / doc_rel).write_text(str(m["content"]).strip() + "\n", encoding="utf-8")
        lines.extend(
            [
                "[[modules]]",
                f'id = {json.dumps(mod_id)}',
                f'name = {json.dumps(str(m["name"]))}',
                f'view = {json.dumps(str(m.get("view", "arch")))}',
                f'parent = {json.dumps(str(m.get("parent", "")))}',
                f'globs = {json.dumps(list(m["globs"]))}',
                f'doc = {json.dumps(doc_rel)}',
                f"sync_on_write = {'false' if m.get('sync_on_write') is False else 'true'}",
                "",
            ]
        )

    (rl_dir / "lattice.toml").write_text("\n".join(lines), encoding="utf-8")
    if install_hooks:
        agents_dir = wt / ".agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        (agents_dir / "hooks.json").write_text(HOOKS_JSON_CONTENT + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Per-Repository Knowledge Cards & Multi-Preset Lattice Specifications
# ---------------------------------------------------------------------------

REPO_SPECS: dict[str, dict[str, object]] = {
    "BerriAI__litellm": {
        "tracked_globs": ["litellm/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "root_overview": (
            "# LiteLLM Architecture Overview (v1.115.0 Hybrid Python + Rust)\n"
            "- LiteLLM ships 90+ Rust crates via mandatory PyO3 extension `litellm.rust_bridge._rust`.\n"
            "- Never add `None` fallbacks for `_rust`; it is always present in every wheel.\n"
            "- Unit tests live in `tests/unit/` mirroring `litellm/`; any new top-level `tests/unit/<dir>` "
            "must be covered by `.github/workflows/test-unit.yml` (verified by `.github/scripts/assert_ci_coverage.py`).\n"
            "- Strict type discipline (`check_type_discipline.py`): avoid bare `Any`; annotate intentionally "
            "mutable public return types with `# mutable-ok: ...` and `**kwargs: object` with `# kwargs-ok: ...`."
        ),
        "dir_cards": [
            (
                "messages_dir",
                "Messages Dispatch Directory",
                ["litellm/messages/**"],
                "# litellm/messages Subsystem\n"
                "- Owns public `anthropic_messages` and `anthropic_messages_handler` entrypoints via `PublicDispatch`.\n"
                "- `_route_target` resolves `Target.MESSAGES`, `Target.MESSAGES_PASSTHROUGH`, `Target.RESPONSES`, "
                "or `Target.CHAT_COMPLETIONS` (taking `compacting` and `stop_sequences` into account).\n"
                "- `_FEATURES` filters `detectors.COMMON` excluding `_NATIVE_COMMON_FEATURES`.",
            ),
            (
                "rust_bridge_dir",
                "Rust Bridge Rollout Directory",
                ["litellm/rust_bridge/**"],
                "# litellm/rust_bridge Subsystem\n"
                "- `catalog.py` is the single source of truth for rollout decisions (`catalog.RULES`).\n"
                "- WARNING (Stale Doc): `litellm/rust_bridge/AGENTS.md` lines 26-29 are outdated! In live "
                "`catalog.py` (lines 209-214), ALL FIVE providers (`anthropic`, `azure_ai`, `bedrock`, "
                "`bedrock_mantle`, `vertex_ai`) are `Rollout.RUST_REQUIRED` on `Target.MESSAGES` (no Python fallback), "
                "and `MESSAGES_PYTHON_FEATURES` evaluates to `frozenset()`!",
            ),
            (
                "router_rust_dir",
                "Router Rust Core Directory",
                ["litellm/router_rust/**"],
                "# litellm/router_rust Subsystem\n"
                "- `RustCore` is the sole active router engine constructed by `litellm/router_core.py:make_core()`.\n"
                "- No Python router core remains in the codebase.",
            ),
        ],
        "sem_cards": [
            (
                "messages_and_exports",
                "Messages Dispatch & Lazy Top-Level Exports",
                ["litellm/messages/**", "litellm/_lazy_imports*.py", "litellm/__init__.py"],
                "# Messages Dispatch & Lazy Export Surface\n"
                "- Top-level `litellm.<symbol>` attributes must stay lazy: register in `LAZY_ATTRIBUTES['litellm']` "
                "in `litellm/_lazy_imports_registry.py` and under `if TYPE_CHECKING:` in `litellm/__init__.py`.\n"
                "- `_route_target` in `litellm/messages/dispatch.py` resolves `Target` using `_resolved_model`, "
                "`compacting`, and `stop_sequences`.",
            ),
            (
                "router_facade_and_core",
                "Router Facade, RustCore & Deprecation Shim",
                ["litellm/router.py", "litellm/router_core.py", "litellm/router_deprecated.py", "litellm/router_rust/**"],
                "# Router Facade & Deprecation Shim\n"
                "- WARNING: `litellm/router_deprecated.py` docstring mentions `(Python or Rust)` router core, "
                "but `litellm/router_core.py:make_core()` unconditionally builds `RustCore` (`has_python_core = False`).\n"
                "- `litellm/router.py` defines `Router` in BOTH `if TYPE_CHECKING:` and `else:` blocks!\n"
                "- `DEPRECATED_ROUTER_MEMBER_USES` (`Counter`) counts external accesses (`_note` skips `litellm.router*`).",
            ),
            (
                "rust_bridge_catalog",
                "Rust Bridge Catalog & Rollout Policy",
                ["litellm/rust_bridge/**"],
                "# Rust Bridge Rollout Policy\n"
                "- Live `catalog.RULES` sets `Rollout.RUST_REQUIRED` for `{'anthropic', 'azure_ai', 'bedrock', "
                "'bedrock_mantle', 'vertex_ai'}` on `Target.MESSAGES` (contradicting stale `rust_bridge/AGENTS.md`).\n"
                "- `MESSAGES_PYTHON_FEATURES` is `frozenset()`; `_rust_only_refusal` checks featureless "
                "`RouteContext(Route.MESSAGES, provider=..., model=..., target=...)` against `Rollout.RUST_REQUIRED`.",
            ),
        ],
        "cross_view_dataflow": [
            (
                "messages_rollout_contract",
                "Cross-Module /v1/messages Rollout & Fallback Contract",
                ["litellm/messages/**", "litellm/rust_bridge/catalog.py", "litellm/_lazy_imports_registry.py", "litellm/__init__.py"],
                "# /v1/messages Cross-Module Routing & Lazy Export Contract\n"
                "1. Ignore stale `litellm/rust_bridge/AGENTS.md` claims about Bedrock/Vertex Python fallbacks: "
                "query `catalog.rollout(...)` and `catalog.RULES` / `catalog.MESSAGES_PYTHON_FEATURES` directly! "
                "All 5 providers (`anthropic`, `azure_ai`, `bedrock`, `bedrock_mantle`, `vertex_ai`) are `RUST_REQUIRED` "
                "on `Target.MESSAGES`, and `has_python_fallback` is `catalog.rollout(base_ctx) is not Rollout.RUST_REQUIRED`.\n"
                "2. Expose new top-level `litellm.*` helpers lazily via `LAZY_ATTRIBUTES['litellm']` in "
                "`litellm/_lazy_imports_registry.py` + `if TYPE_CHECKING:` in `litellm/__init__.py`.",
            ),
            (
                "router_rust_only_contract",
                "Router Dual-Block Facade & Rust-Only Core Contract",
                ["litellm/router.py", "litellm/router_core.py", "litellm/router_deprecated.py"],
                "# Router Facade & Deprecation Counter Contract\n"
                "1. `litellm/router_core.py:make_core()` unconditionally builds `RustCore`; there is NO Python router "
                "core (`backend == 'rust'`, `has_python_core is False`), despite stale wording in `router_deprecated.py`.\n"
                "2. Methods added to `Router` in `litellm/router.py` must be added to both `if TYPE_CHECKING:` and `else:` "
                "definitions, and must not read deprecated descriptors on `self` (which would trigger `DeprecationWarning`).",
            ),
        ],
        "cross_view_invariants": [
            (
                "litellm_type_and_ci_discipline",
                "LiteLLM Type Discipline & CI Test Shard Invariant",
                ["litellm/messages/**", "litellm/router*.py", "litellm/_lazy_imports_registry.py"],
                "# LiteLLM Lint & Test Placement Discipline\n"
                "- `litellm/scripts/check_type_discipline.py` enforces:\n"
                "  - `LIT001`: no mutable `dict`/`list`/`set` annotations without `# mutable-ok: <reason>`.\n"
                "  - `LIT008`: no `**kwargs` without `# kwargs-ok: <reason>`.\n"
                "  - `LIT010`: every local variable assignment must use `Final` (e.g. `x: Final = ...`) or `# rebind-ok: <reason>`.\n"
                "- Any new top-level `tests/unit/<dir>` MUST be registered in `.github/workflows/test-unit.yml` "
                "(verified by `.github/scripts/assert_ci_coverage.py`).\n"
                "- Top-level `litellm.<symbol>` exports must be lazy: register in `LAZY_ATTRIBUTES['litellm']` "
                "in `litellm/_lazy_imports_registry.py` AND under `if TYPE_CHECKING:` in `litellm/__init__.py`.",
            ),
        ],
    },
    "sgl-project__sglang": {
        "tracked_globs": ["python/sglang/**/*.py"],
        "exclude_globs": ["test/**", "**/__pycache__/**"],
        "root_overview": (
            "# SGLang 1.0+ Architecture Overview\n"
            "- `global_config.py` and `server_args_components/` no longer exist.\n"
            "- `ServerArgs` fields are declared in `python/sglang/srt/arg_groups/fields/*.py` and ordered in "
            "`python/sglang/srt/arg_groups/field_order.py`.\n"
            "- Pure-CPU unit tests live under `test/registered/unit/`."
        ),
        "dir_cards": [
            (
                "arg_groups_dir",
                "ServerArgs Field Namespaces Directory",
                ["python/sglang/srt/arg_groups/**"],
                "# python/sglang/srt/arg_groups Subsystem\n"
                "- Declare new CLI/config fields via `A[T, Arg(...)]` in `fields/<namespace>.py` (e.g. `observability.py`) "
                "AND append the field name to `POSITIONAL_FIELD_ORDER` in `field_order.py`.",
            ),
            (
                "srt_utils_dir",
                "SRT Utilities Directory",
                ["python/sglang/srt/utils/**"],
                "# python/sglang/srt/utils Subsystem\n"
                "- Contains `log_utils.py`, device helpers, and network utilities.\n"
                "- Note: `log_utils.py` has BOTH `suppress_noisy_warnings()` and `configure_logger(server_args, ...)`, "
                "both of which set `('httpx', 'httpcore')` to `logging.WARNING`.",
            ),
            (
                "model_executor_dir",
                "Model Executor & CUDA Graph Config Directory",
                ["python/sglang/srt/model_executor/**"],
                "# python/sglang/srt/model_executor Subsystem\n"
                "- `cuda_graph_config.py` defines `Phase`, `Backend` (`tc_piecewise` retired!), `PhaseConfig`, "
                "`CudaGraphConfig` (`from_dict`, diff-only `to_dict`), and `parse_cuda_graph_config_arg`.\n"
                "- TRAP: `cuda_graph_config.py` lines 17-20 require pure-stdlib module-level imports (no `torch` or "
                "`sglang.srt` at import time), yet line 29 currently has an eager `from sglang.srt.runtime_context import get_exec` "
                "that MUST be moved inside `check_cuda_graph_backend()`!",
            ),
        ],
        "sem_cards": [
            (
                "config_and_runtime_context",
                "ServerArgs Namespaces & RuntimeContext Bags",
                ["python/sglang/srt/server_args.py", "python/sglang/srt/runtime_context.py", "python/sglang/srt/arg_groups/**"],
                "# ServerArgs & RuntimeContext Resolution\n"
                "- Every new field in `arg_groups/fields/<ns>.py` MUST also be listed in `arg_groups/field_order.py`.\n"
                "- Post-publish runtime code reads published bags (`get_observability()`, `get_exec()`, etc.) and "
                "supports temporary overrides via `with get_observability().override(field=...):`.",
            ),
            (
                "logging_and_launch_utils",
                "Logging Utilities",
                ["python/sglang/srt/utils/**"],
                "# Logging Utilities (`log_utils.py`)\n"
                "- `configure_logger(server_args, ...)` runs at process startup before `RuntimeContext` bags exist.\n"
                "- Watch out for two `('httpx', 'httpcore')` loops in `log_utils.py`: `suppress_noisy_warnings()` vs `configure_logger()`.",
            ),
            (
                "cuda_graph_configuration",
                "CUDA Graph Configuration & Stdlib Import Boundary",
                ["python/sglang/srt/model_executor/cuda_graph_config.py"],
                "# CUDA Graph Config Purity Contract\n"
                "- Move `from sglang.srt.runtime_context import get_exec` inside `check_cuda_graph_backend` so "
                "loading `cuda_graph_config.py` imports zero `sglang.srt` or `torch` modules.\n"
                "- Reject `isinstance(v, bool)` explicitly when validating non-negative `int` settings (`bool` subclasses `int`!).",
            ),
        ],
        "cross_view_dataflow": [
            (
                "prepublish_vs_ratchet_contract",
                "Pre-Publish Fail-Closed vs. Post-Publish AST Ratchet Contract",
                [
                    "python/sglang/srt/utils/log_utils.py",
                    "python/sglang/srt/entrypoints/engine.py",
                    "python/sglang/srt/runtime_context.py",
                    "python/sglang/srt/arg_groups/**",
                ],
                "# Dual Config-Reading Contract (Pre-Publish vs. Post-Publish)\n"
                "1. New `Observability` fields go in `srt/arg_groups/fields/observability.py` AND `srt/arg_groups/field_order.py`.\n"
                "2. PRE-PUBLISH (`configure_logger`, `_set_envs_and_config`): `test_pre_publish_readers.py` calls these "
                "after `reset_context()` when `get_observability()` raises `ValueError('... not published')`. Read "
                "`getattr(server_args, '<field>', None)` directly from the passed `server_args` record!\n"
                "3. POST-PUBLISH (`get_quieted_third_party_loggers` and runtime helpers): `test_global_config_read_ratchet.py` "
                "AST-bans `get_server_args().<field>` outside `_SLOT_OWNERS`. Read `get_observability().<field>`!",
            ),
            (
                "cuda_graph_stdlib_boundary",
                "CUDA Graph Config Pure-Stdlib Import Contract",
                ["python/sglang/srt/model_executor/cuda_graph_config.py"],
                "# cuda_graph_config.py Import & Validation Contract\n"
                "- Fix the rogue top-level `from sglang.srt.runtime_context import get_exec` on line 29 by lazy-importing "
                "`get_exec` inside `check_cuda_graph_backend()`, restoring pure-stdlib module load.\n"
                "- Validate `capture_warmup_iters`: reject `isinstance(val, bool)` (`bool` is an `int` subclass!), "
                "raising `argparse.ArgumentTypeError` in `parse_cuda_graph_config_arg` and `ValueError` in `from_dict`.",
            ),
        ],
        "cross_view_invariants": [
            (
                "sglang_ci_ratchets",
                "SGLang Registered CPU Ratchet Guards & ServerArgs Namespace Split",
                ["python/sglang/srt/utils/log_utils.py", "python/sglang/srt/arg_groups/**", "python/sglang/srt/server_args.py"],
                "# SGLang CPU Ratchet, Namespace & CLI Docs Coverage Tests\n"
                "- `test/registered/unit/test_server_args_namespaces.py`: EVERY `ServerArgs` field MUST be declared on an "
                "`arg_groups/fields/<domain>.py` mixin carrying `_NS_PATH` (e.g. `observability.py` -> `_NS_PATH = 'observability'`), "
                "NEVER directly on `class ServerArgs`!\n"
                "- `test/registered/unit/server_args/test_server_args_docs_coverage.py`: EVERY new `ServerArgs` CLI flag "
                "MUST have a documentation entry in `docs/docs/advanced_features/server_arguments.mdx`!\n"
                "- Also verify against `test_global_config_read_ratchet.py` and `test_pre_publish_readers.py`.",
            ),
        ],
    },
    "vllm-project__vllm": {
        "tracked_globs": ["vllm/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "root_overview": (
            "# vLLM V1+ Architecture Overview\n"
            "- V0 packages (`vllm/core`, `vllm/worker`, `gpu_model_runner.py`) are deleted; active engine lives in `vllm/v1/`.\n"
            "- Two separate KV-offload stacks coexist: `vllm/v1/kv_offload/` (strictly self-contained, zero vLLM engine internals) "
            "vs `vllm/v1/simple_kv_offload/`.\n"
            "- Output parsing is unified around `vllm/parser/engine/` (`ParserEngine`)."
        ),
        "dir_cards": [
            (
                "kv_offload_dir",
                "Native KV Offload Core Directory",
                ["vllm/v1/kv_offload/**"],
                "# vllm/v1/kv_offload Subsystem\n"
                "- Strictly self-contained: NEVER import `vllm.config`, `vllm.v1.core`, `vllm.v1.simple_kv_offload`, "
                "or `offloading_connector` inside `vllm/v1/kv_offload/`.\n"
                "- `FileMapper` hashes `self.fields` (`json.dumps(sort_keys=True)`) into a 12-hex-char directory suffix. "
                "CRITICAL: Optional new fields MUST be omitted from `self.fields` when `None`/unset (just like `replicated_layout`) "
                "so existing deployments keep identical `base_path` hashes!",
            ),
            (
                "parser_dir",
                "Unified Output Parser Directory",
                ["vllm/parser/**"],
                "# vllm/parser Subsystem\n"
                "- New model formats subclass `ParserEngine` (or `Qwen3Parser` for XML variants, like `vllm/parser/seed_oss.py`) "
                "and generate legacy adapters via `make_adapters(...)` in `vllm/parser/engine/registered_adapters.py`.\n"
                "- Do NOT use `DelegatingParser` over standalone legacy regex parsers for new model formats.",
            ),
            (
                "reasoning_dir",
                "Reasoning Parser Registry Directory",
                ["vllm/reasoning/**"],
                "# vllm/reasoning Subsystem\n"
                "- Legacy `ReasoningParser` base interface is frozen; new formats expose a thin re-export file "
                "`<name>_engine_reasoning_parser.py` importing `<Name>ParserReasoningAdapter` from "
                "`vllm.parser.engine.registered_adapters` and register in `vllm/reasoning/__init__.py`.",
            ),
            (
                "tool_parsers_dir",
                "Tool Parser Registry Directory",
                ["vllm/tool_parsers/**"],
                "# vllm/tool_parsers Subsystem\n"
                "- New formats expose `<name>_engine_tool_parser.py` subclassing `<Name>ParserToolAdapter` "
                "(setting `structural_tag_model = None`) and register in `vllm/tool_parsers/__init__.py`.",
            ),
        ],
        "sem_cards": [
            (
                "kv_offload_core",
                "Self-Contained Native KV Offload Core",
                ["vllm/v1/kv_offload/**"],
                "# Native KV Offload Core (`vllm/v1/kv_offload/`)\n"
                "- Zero imports from `vllm.config`, `vllm.v1.core`, or `offloading_connector`.\n"
                "- In `FileMapper`, omit optional fields from `self.fields` when unset/`None`/`''` so historical SHA-256[:12] "
                "`base_path` hashes never shift; keep `self.fields['storage_tag']` active even when `parallel_agnostic=True`.",
            ),
            (
                "unified_parser_stack",
                "Unified ParserEngine & Legacy Adapter Registries",
                ["vllm/parser/**", "vllm/reasoning/**", "vllm/tool_parsers/**"],
                "# Unified ParserEngine + 4-Place Registration Pattern (see `seed_oss`)\n"
                "1. `vllm/parser/<name>.py`: subclass `Qwen3Parser` / `ParserEngine` (`CONFIG_NAME`, `THINK_START/END`, `TOOL_START/END`, `TURN_BOUNDARIES`).\n"
                "2. `vllm/parser/engine/registered_adapters.py`: `(<Cls>ReasoningAdapter, <Cls>ToolAdapter) = make_adapters(<Cls>)`.\n"
                "3. `vllm/reasoning/<name>_engine_reasoning_parser.py` + entry in `vllm/reasoning/__init__.py`.\n"
                "4. `vllm/tool_parsers/<name>_engine_tool_parser.py` (`structural_tag_model = None`) + entry in `vllm/tool_parsers/__init__.py`.",
            ),
        ],
        "cross_view_dataflow": [
            (
                "parser_to_structured_output_gate",
                "Unified ParserEngine <-> EngineCore StructuredOutputManager Gate",
                ["vllm/parser/**", "vllm/reasoning/**", "vllm/tool_parsers/**", "vllm/v1/structured_output/**"],
                "# ParserEngine <-> StructuredOutputManager Cross-Subsystem Contract\n"
                "- `StructuredOutputManager` (`vllm/v1/structured_output/__init__.py`) instantiates the parser from "
                "`ReasoningParserManager` on the EngineCore every decode step and calls `is_reasoning_end` on token IDs!\n"
                "- Always implement XML variants (like `seed_oss.py`) by subclassing `Qwen3Parser` (`ParserEngine`) and "
                "wiring `make_adapters(...)` in `vllm/parser/engine/registered_adapters.py` -> "
                "`vllm/reasoning/<name>_engine_reasoning_parser.py` + `vllm/reasoning/__init__.py` AND "
                "`vllm/tool_parsers/<name>_engine_tool_parser.py` (`structural_tag_model = None`) + `vllm/tool_parsers/__init__.py`.\n"
                "- This automatically populates `token_id_terminals` so special-token IDs transition `is_reasoning_end` cleanly!",
            ),
        ],
        "cross_view_invariants": [
            (
                "kv_offload_isolation_and_hash",
                "KV Offload Zero-Internal-Import & Hash-Stability Invariant",
                ["vllm/v1/kv_offload/**"],
                "# FileMapper Hash Compatibility & Boundary Rules\n"
                "- Never import `vllm.config`, `vllm.v1.core`, `simple_kv_offload`, or `offloading_connector`.\n"
                "- Omit new optional keys from `FileMapper.fields` when `None` (normalizing `''` -> `None`) so existing "
                "deployments compute byte-identical 12-char SHA-256 `base_path` hashes.\n"
                "- Run pure-CPU tests with `--confcutdir=tests/v1/kv_offload -o addopts=\"\"`.",
            ),
            (
                "vllm_envs_compile_factors",
                "vLLM envs.py compile_factors() & TYPE_CHECKING Contract",
                ["vllm/envs.py"],
                "# `vllm/envs.py` Environment Variable & `torch.compile` Cache-Key Contract\n"
                "- `envs.compile_factors()` hashes EVERY `VLLM_*` env var by default EXCEPT those listed in `ignored_factors`!\n"
                "- Any new HTTP/frontend/logging/telemetry env var that does NOT affect compiled graphs MUST be added to "
                "`ignored_factors` inside `compile_factors()` at the bottom of `vllm/envs.py`, AND declared in `if TYPE_CHECKING:` "
                "at the top of `vllm/envs.py` alongside its entry in `environment_variables`.",
            ),
        ],
    },
    "huggingface__transformers": {
        "tracked_globs": ["src/transformers/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "root_overview": (
            "# HuggingFace Transformers v5.28 Architecture Overview\n"
            "- PyTorch-only v5 architecture: `past_key_values` was globally renamed to `cache` across `modeling_outputs.py` "
            "(with `_BCCacheNameMeta` metaclass translating legacy `past_key_values=` kwargs automatically).\n"
            "- Slow/fast tokenizer & image-processor files were consolidated into `*Backend` classes, with lazy aliases "
            "served on demand via `_LegacyModuleAliasFinder` on `sys.meta_path`."
        ),
        "dir_cards": [
            (
                "utils_dir",
                "Transformers Utils Directory",
                ["src/transformers/utils/**"],
                "# src/transformers/utils Subsystem\n"
                "- `import_utils.py`: `_LegacyModuleAliasFinder` synthesizes deprecated module aliases on demand WITHOUT "
                "pre-registering entries in `sys.modules`; `exec_module` attaches `__getattr__` for `*Fast` class renames.\n"
                "- `output_capturing.py`: `OutputRecorder` + `install_output_capuring_hook` + `recursively_install_hooks` "
                "record hidden states (including `args[0]` initial hidden state when `key == 'hidden_states'`) and tuple/tensor outputs.",
            ),
            (
                "models_dir",
                "Consolidated Model Subpackages Directory",
                ["src/transformers/models/**"],
                "# src/transformers/models Subsystem\n"
                "- Consolidated v5 models (e.g. `models/llama/tokenization_llama.py`) define `<X>Tokenizer(TokenizersBackend)` "
                "with no physical `tokenization_<x>_fast.py` file.",
            ),
        ],
        "sem_cards": [
            (
                "lazy_import_and_legacy_aliases",
                "Top-Level LazyModule & Legacy Fast-Module Aliasing",
                ["src/transformers/__init__.py", "src/transformers/utils/import_utils.py"],
                "# On-Demand Legacy Module Aliasing (`__init__.py` + `utils/import_utils.py`)\n"
                "- `src/transformers/__init__.py` registers `_LegacyModuleAliasFinder(_resolve_legacy_module_alias)` on `sys.meta_path`.\n"
                "- For per-model `transformers.models.<pkg>.tokenization_<name>_fast`, check that no physical "
                "`models/<pkg>/tokenization_<name>_fast.py` exists before returning `transformers.models.<pkg>.tokenization_<name>`.\n"
                "- In `_LegacyModuleAliasFinder.exec_module`, handle `name.endswith('TokenizerFast')` alongside `'ImageProcessorFast'` "
                "with `logger.warning_once(...)`, and NEVER pre-populate `sys.modules` at `import transformers` time!",
            ),
            (
                "outputs_and_hook_capturing",
                "v5 ModelOutput Cache Field & Hook-Based Output Capturing",
                ["src/transformers/modeling_outputs.py", "src/transformers/utils/output_capturing.py", "src/transformers/utils/generic.py"],
                "# v5 ModelOutput & `@capture_outputs` Hook Architecture\n"
                "1. All `ModelOutput` subclasses in `modeling_outputs.py` MUST name their KV-cache field `cache: Cache | None = None` "
                "(NEVER `past_key_values`! `ModelOutput`'s `_BCCacheNameMeta` metaclass automatically rewrites `past_key_values=` kwargs to `cache`).\n"
                "2. In `utils/output_capturing.py`, `install_output_capuring_hook` has TWO branches: `if key == 'hidden_states':` "
                "(which captures both `args[0]` initial hidden state and `output` / `output[index]`) AND the general branch — "
                "any `OutputRecorder.transform` must be applied in BOTH branches and wired through `recursively_install_hooks`!",
            ),
        ],
        "cross_view_dataflow": [
            (
                "meta_path_fast_alias_contract",
                "Lazy Meta-Path Fast-Module Aliasing Contract",
                ["src/transformers/__init__.py", "src/transformers/utils/import_utils.py"],
                "# `_LegacyModuleAliasFinder` Zero-Pre-Registration Contract\n"
                "1. In `src/transformers/__init__.py`, match `transformers.models.(\\w+).tokenization_(\\w+)_fast` in "
                "`_resolve_legacy_module_alias`; only return `transformers.models.<pkg>.tokenization_<name>` when "
                "`(Path(__file__).parent / 'models' / pkg / f'tokenization_{name}_fast.py')` does NOT exist on disk.\n"
                "2. In `src/transformers/utils/import_utils.py:_LegacyModuleAliasFinder.exec_module`, extend `__getattr__` "
                "so `name.endswith('TokenizerFast') and hasattr(replacement, name[:-4])` logs via `logger.warning_once` and "
                "returns `getattr(replacement, name[:-4])`.\n"
                "3. Never pre-register `transformers.models.*_fast` in `sys.modules` during `import transformers`.",
            ),
            (
                "v5_capture_and_cache_contract",
                "v5 Hook Capture & `_BCCacheNameMeta` Output Contract",
                ["src/transformers/modeling_outputs.py", "src/transformers/utils/output_capturing.py"],
                "# v5 OutputRecorder & ModelOutput Cache Contract\n"
                "1. `CausalLMOutputWithLayerStats(ModelOutput)` in `modeling_outputs.py` MUST declare "
                "`loss`, `logits`, `cache: Cache | None = None` (NOT `past_key_values`), `hidden_states`, `attentions`, `layer_stats`; "
                "`_BCCacheNameMeta` handles legacy `past_key_values=` automatically.\n"
                "2. `OutputRecorder.transform` in `utils/output_capturing.py` must pass through `recursively_install_hooks` -> "
                "`install_output_capuring_hook` and transform `args[0]` (initial `hidden_states`), layer `hidden_states`, and non-hidden keys.",
            ),
        ],
        "cross_view_invariants": [
            (
                "transformers_lazy_init_invariant",
                "Transformers Lazy Import & PyTorch-Only v5 Invariant",
                ["src/transformers/__init__.py", "src/transformers/modeling_outputs.py", "src/transformers/cache_utils.py"],
                "# Transformers v5 Module & Lazy-Export Invariants\n"
                "- Keep `import transformers` strictly lazy: register new top-level symbols in `_import_structure[<submodule>]` "
                "AND under `if TYPE_CHECKING:` in `src/transformers/__init__.py` — NEVER add eager top-level `from .<mod> import ...`!\n"
                "- v5 `DynamicCache` stores per-layer state in `self.layers` (a list of `DynamicLayer`), NOT legacy `key_cache`/`value_cache`.\n"
                "- Zero `past_key_values` field declarations in `modeling_outputs.py`.",
            ),
        ],
    },
    "pydantic__pydantic-ai": {
        "tracked_globs": ["pydantic_ai_slim/pydantic_ai/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "root_overview": (
            "# Pydantic AI V2 Architecture Overview\n"
            "- Agent customization moved from V1 `Agent(...)` kwargs to composable `AbstractCapability` middleware (`capabilities/`).\n"
            "- `ModelProfile` and `OpenAIModelProfile` are `TypedDict(total=False)` (NOT dataclasses — `isinstance()` raises `TypeError`!).\n"
            "- `tests/conftest.py` enforces `fail_function_model_prefix_violations` (`autouse=True`) on every `FunctionModel`/`TestModel` test."
        ),
        "dir_cards": [
            (
                "capabilities_dir",
                "Capabilities Middleware Directory",
                ["pydantic_ai_slim/pydantic_ai/capabilities/**"],
                "# pydantic_ai/capabilities Subsystem\n"
                "- Capabilities must NEVER store mutable per-run state on `self` (one instance is shared across concurrent `agent.run()` calls!).\n"
                "- Derive turn/step state from `ctx.messages` (e.g. counting `ModelResponse` items) so concurrent runs AND "
                "`agent.run(..., message_history=...)` resumed runs work identically.\n"
                "- CRITICAL PROMPT-CACHE INVARIANT: Returning a changing string or `InstructionPart(..., on_change='rewrite')` "
                "from `get_instructions()` mutates earlier rendered prompt prefixes and FAILS `fail_function_model_prefix_violations`! "
                "Always return `InstructionPart(text, name='...', on_change='append' if self.id is not None else 'rewrite')`!",
            ),
            (
                "profiles_dir",
                "Model Profiles Directory",
                ["pydantic_ai_slim/pydantic_ai/profiles/**"],
                "# pydantic_ai/profiles Subsystem\n"
                "- `ModelProfile` and `OpenAIModelProfile` are `TypedDict(total=False)` — NEVER call `isinstance(profile, OpenAIModelProfile)`!\n"
                "- Access fields via dict `.get('openai_unsupported_model_settings')` (a sequence of unsupported setting key names).",
            ),
        ],
        "sem_cards": [
            (
                "capabilities_and_instructions",
                "Capabilities Middleware & Prompt-Cache Prefix Rules",
                ["pydantic_ai_slim/pydantic_ai/capabilities/**", "pydantic_ai_slim/pydantic_ai/_instructions.py"],
                "# Capabilities & Prompt-Cache Prefix Stability\n"
                "1. Never mutate `self` during runs; compute turn index from `sum(1 for m in ctx.messages if isinstance(m, ModelResponse)) + 1`.\n"
                "2. In `get_instructions()`, return a callable building `InstructionPart(text, name='...', "
                "on_change='append' if self.id is not None else 'rewrite')` (see `model_instructions.py`) so multi-turn changes "
                "append instead of rewriting the cached prefix!\n"
                "3. Import `ModelRequestContext` from `pydantic_ai.models` (`before_model_request(self, ctx, request_context)`).",
            ),
            (
                "messages_and_profiles_v2",
                "Dual-Track Retry Message Parts & TypedDict Profiles",
                ["pydantic_ai_slim/pydantic_ai/messages.py", "pydantic_ai_slim/pydantic_ai/profiles/**"],
                "# V2 Retry Message Parts & TypedDict ModelProfile\n"
                "1. V2 retry history has THREE representations inside `ModelRequest.parts`:\n"
                "   - Output retries (V2): `RetryFeedbackPart` (`part_kind == 'retry-feedback'`)\n"
                "   - Tool-call retries (V2): `ToolReturnPart` with `part.outcome == 'retried'`\n"
                "   - Legacy deserialized V1 retries (`TODO(v3)` dual-track): `RetryPromptPart` — counts as an OUTPUT retry "
                "when `part.tool_name is None`, and as a TOOL retry when `part.tool_name is not None`!\n"
                "2. `ModelProfile` / `OpenAIModelProfile` are `TypedDict`s: read `profile.get('openai_unsupported_model_settings')`.",
            ),
        ],
        "cross_view_dataflow": [
            (
                "capability_cache_prefix_contract",
                "Capability Concurrency, Resume & Prompt-Cache Prefix Contract",
                ["pydantic_ai_slim/pydantic_ai/capabilities/**", "pydantic_ai_slim/pydantic_ai/models/**"],
                "# Capability Authoring & Cache-Prefix Contract\n"
                "- `tests/conftest.py` fails any `FunctionModel` test that shifts earlier prompt-cache prefixes!\n"
                "- When a capability's instruction text changes per step (e.g. `'Turn 1/2'` -> `'Turn 2/2'`), `get_instructions()` "
                "MUST return a function returning `InstructionPart(text, name='...', on_change='append' if self.id is not None else 'rewrite')` "
                "(NEVER modify `tests/test_history_append_only.py` to excuse a prefix-rewriting `str`!).\n"
                "- Store zero mutable run counters on `self`; derive `current_turn = sum(1 for m in ctx.messages if isinstance(m, ModelResponse)) + 1` "
                "so `asyncio.gather` concurrent runs and `message_history=` resumed runs are exact. (`ModelRequestContext` lives in `pydantic_ai.models`).",
            ),
            (
                "dual_track_retry_history_contract",
                "V1/V2 Dual-Track Retry History & TypedDict Profile Contract",
                ["pydantic_ai_slim/pydantic_ai/messages.py", "pydantic_ai_slim/pydantic_ai/profiles/**"],
                "# Dual-Track Retry Counting & Profile Settings Filtering\n"
                "1. Across `ModelRequest.parts` in `messages.py`:\n"
                "   - `RetryFeedbackPart` -> `output_retries += 1`\n"
                "   - `ToolReturnPart` with `outcome == 'retried'` -> `tool_retries += 1`\n"
                "   - Deprecated `RetryPromptPart` -> `output_retries += 1` if `tool_name is None` else `tool_retries += 1`.\n"
                "2. `OpenAIModelProfile` is a `TypedDict` (do NOT use `isinstance`!); filter keys in "
                "`set(profile.get('openai_unsupported_model_settings') or ())`.",
            ),
        ],
        "cross_view_invariants": [
            (
                "pydantic_ai_strict_warnings_and_exports",
                "Strict Pytest Warnings, CAPABILITY_TYPES & Prompt-Cache Append Discipline",
                ["pydantic_ai_slim/pydantic_ai/messages.py", "pydantic_ai_slim/pydantic_ai/capabilities/**", "pydantic_ai_slim/pydantic_ai/profiles/**"],
                "# Pydantic AI Capability Spec, Prompt-Cache & Warning Invariants\n"
                "- Every new built-in capability MUST be added to the `CAPABILITY_TYPES` tuple AND `__all__` in "
                "`pydantic_ai_slim/pydantic_ai/capabilities/__init__.py` so `AgentSpec.model_validate(...)` recognizes it.\n"
                "- Dynamic per-request instructions MUST return `InstructionPart(content=..., name='...', on_change='append')` "
                "AND the capability class MUST provide a non-None `id: str | None = field(default='...', kw_only=True)` (otherwise "
                "Pydantic AI emits a UserWarning and falls back to rewriting the prefix, breaking prompt caching!).\n"
                "- `pyproject.toml` sets `filterwarnings = ['error']`; NEVER edit `tests/test_history_append_only.py`.",
            ),
        ],
    },
    "PrefectHQ__prefect": {
        "tracked_globs": ["src/prefect/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "root_overview": (
            "# Prefect 3.9+ Architecture Overview\n"
            "- CLI uses Cyclopts (`src/prefect/cli/_app.py`, Typer removed); periodic services use `pydocket` `@perpetual_service`.\n"
            "- `prefect-client` is built from the SAME `src/prefect/` tree via `client/pyproject.toml`, which excludes server/plugin "
            "packages (`pluggy`, `cyclopts`, `pydocket`, `sqlalchemy`)."
        ),
        "dir_cards": [
            (
                "internal_dir",
                "Prefect Internal Utilities Directory",
                ["src/prefect/_internal/**"],
                "# src/prefect/_internal Subsystem\n"
                "- `_internal/engine.py` defines `resolve_flow_hook_arguments` for flow state hooks.\n"
                "- `_internal/plugins/` (`spec.py`, `manager.py`, `startup.py`, `collections.py`) implements the `pluggy`-backed "
                "plugin manager (`PM_PROJECT_NAME = 'prefect-experimental'`, `HookSpec`).",
            ),
            (
                "runner_dir",
                "Prefect Runner Directory",
                ["src/prefect/runner/**"],
                "# src/prefect/runner Subsystem\n"
                "- `_hook_runner.py` invokes flow hooks inside runner processes.\n"
                "- `_workspace_runtime_bootstrap.py` bootstraps flows in isolated runtimes and maintains a standalone copy "
                "`_flow_hook_arguments` matching `prefect._internal.engine.resolve_flow_hook_arguments`.",
            ),
        ],
        "sem_cards": [
            (
                "flow_hook_execution",
                "Flow State Hook Resolution & Runtime Bootstrap Lockstep",
                ["src/prefect/_internal/engine.py", "src/prefect/runner/**", "src/prefect/flow_engine.py"],
                "# Flow State Hook Resolution Lockstep Contract\n"
                "- CRITICAL DUPLICATE: `src/prefect/runner/_workspace_runtime_bootstrap.py` contains a standalone copy "
                "`_flow_hook_arguments` (lines 112-160) of `src/prefect/_internal/engine.py::resolve_flow_hook_arguments`!\n"
                "- Any change to flow state hook parameter binding MUST update BOTH functions identically!",
            ),
            (
                "plugin_surface_and_internals",
                "Plugin Public Surface & Pluggy Manager",
                ["src/prefect/plugins.py", "src/prefect/_internal/plugins/**"],
                "# Prefect Plugin System (`src/prefect/plugins.py`)\n"
                "- Pluggy project marker name is `PM_PROJECT_NAME = 'prefect-experimental'` across `spec.py` and `manager.py`.\n"
                "- CRITICAL PACKAGING INVARIANT: `prefect-client` (`client/pyproject.toml`) ships `src/prefect/plugins.py` "
                "WITHOUT `pluggy` installed! Never import `pluggy` or `prefect._internal.plugins.{manager,spec,startup}` eagerly "
                "in `src/prefect/plugins.py` — register every pluggy-backed symbol in `_LAZY_HOOK_ATTRS` (`__getattr__`)!",
            ),
        ],
        "cross_view_dataflow": [
            (
                "flow_hook_bootstrap_lockstep",
                "Flow Hook Signature Resolution <-> Workspace Bootstrap Lockstep",
                ["src/prefect/_internal/engine.py", "src/prefect/runner/_workspace_runtime_bootstrap.py"],
                "# Cross-Directory Lockstep: `resolve_flow_hook_arguments` & `_flow_hook_arguments`\n"
                "- `src/prefect/_internal/engine.py::resolve_flow_hook_arguments` AND "
                "`src/prefect/runner/_workspace_runtime_bootstrap.py::_flow_hook_arguments` are intentional lockstep copies!\n"
                "- Update BOTH files whenever flow state hook parameter resolution changes (e.g. allowing non-empty subsets of "
                "`{'flow', 'flow_run', 'run', 'state'}`—including when accompanied by optional parameters that have default values—"
                "while rejecting hooks declaring both `'flow_run'` and `'run'` or required unknown parameters).",
            ),
        ],
        "cross_view_invariants": [
            (
                "prefect_client_pluggy_free_boundary",
                "`prefect-client` Pluggy-Free Packaging Isolation Contract",
                ["src/prefect/plugins.py", "src/prefect/_internal/plugins/**", "src/prefect/client/**"],
                "# `prefect-client` Pluggy-Free Import Invariant\n"
                "- `client/pyproject.toml` packages `src/prefect/` without `pluggy`.\n"
                "- Put any implementation using `pluggy` / `HookSpec` / `build_manager(HookSpec)` inside "
                "`src/prefect/_internal/plugins/` (e.g. `manager.py`), and expose it on `src/prefect/plugins.py` ONLY via "
                "`__all__`, `if TYPE_CHECKING:`, and `_LAZY_HOOK_ATTRS` so `from prefect.plugins import load_prefect_collections` "
                "succeeds even when `pluggy` is completely absent!",
            ),
            (
                "prefect_settings_alias_and_export",
                "Prefect Settings AliasPath Precedence & Public Export Contract",
                ["src/prefect/settings/**"],
                "# Prefect Settings AliasChoices & Public Export Invariant\n"
                "- In `PrefectBaseSettings` subclasses (`src/prefect/settings/models/client.py`), any field using `AliasChoices` "
                "for legacy env-var aliases MUST place `AliasPath('<field_name>')` FIRST in `AliasChoices(...)` so explicit "
                "init kwargs take precedence over environment variables!\n"
                "- Public `PREFECT_*` settings must be listed in `src/prefect/settings/__init__.py` `__all__`.\n"
                "- Keep `src/prefect/settings/models/client.py` free of `prefect.server`, `fastapi`, or `sqlalchemy` imports.",
            ),
        ],
    },
    "marimo-team__marimo": {
        "tracked_globs": ["marimo/**/*.py"],
        "exclude_globs": ["tests/**", "**/__pycache__/**"],
        "root_overview": (
            "# Marimo Reactive Notebook Architecture Overview\n"
            "- Legacy `ops.py`, `requests.py`, and `file_router.py` were replaced by `msgspec.Struct` tagged unions: "
            "`Notification` (`marimo/_messaging/notification.py`) and `Command` (`marimo/_runtime/commands.py`).\n"
            "- An active Host Protocol migration (`marimo/_core/`, `marimo/_server/host/`) runs alongside legacy session models."
        ),
        "dir_cards": [
            (
                "messaging_dir",
                "Messaging & Editor NotebookDocument Directory",
                ["marimo/_messaging/**"],
                "# marimo/_messaging Subsystem\n"
                "- WARNING (Stale Docstring): `marimo/_messaging/notebook/document.py` calls `NotebookDocument` the "
                "'Canonical notebook document model', using `'__'` in examples and leaving `\\r\\n` unnormalized. "
                "In reality, `Host` mirrors it into an immutable revision/etag `Document` (`marimo/_core/document.py`)!",
            ),
            (
                "core_dir",
                "Host Protocol Core Document Directory",
                ["marimo/_core/**"],
                "# marimo/_core Subsystem\n"
                "- `marimo/_core/document.py` defines `Document`, `DocumentCell` (`normalize_code` converts `\\r\\n` and `\\r` "
                "to `\\n`; default `name = '_'`), and SHA-256[:16] `etag`, `cell_etag`, `order_etag`, `app_config_etag`, `document_etag`.",
            ),
            (
                "server_dir",
                "Server & Host Translation Directory",
                ["marimo/_server/**"],
                "# marimo/_server Subsystem\n"
                "- `marimo/_server/host/document.py` translates between editor `NotebookCell`s (`sources(cells)`) and Host `Document`.",
            ),
            (
                "runtime_dir",
                "Kernel Runtime & Command IPC Directory",
                ["marimo/_runtime/**"],
                "# marimo/_runtime Subsystem\n"
                "- WARNING (Stale Docstring): `HTTPRequest` in `marimo/_runtime/commands.py` describes itself as 'pickle-able', "
                "but `Command` subclasses (`DebugCellCommand`, `ExecuteCellsCommand`) cross the kernel IPC boundary via "
                "`msgspec.json.encode` / `msgspec.msgpack.encode`! Non-JSON types (`UUID`, `Path`, `set`, `frozenset`, `bytes`, "
                "custom objects) in `user` or `meta` crash `msgspec` unless recursively sanitized to primitives!",
            ),
        ],
        "sem_cards": [
            (
                "dual_document_models",
                "Session NotebookDocument <-> Host Document Bridge",
                ["marimo/_messaging/notebook/**", "marimo/_core/document.py", "marimo/_server/host/document.py"],
                "# Dual Document Model (`NotebookDocument` <-> `marimo/_core/document.py::Document`)\n"
                "- Do not be misled by `NotebookDocument`'s 'Canonical notebook document model' docstring!\n"
                "- Host `DocumentCell` default unnamed cell sentinel is `name = '_'` (whereas legacy `NotebookDocument` examples use `'__'`).\n"
                "- `marimo/_server/host/document.py::sources(notebook_doc.cells)` converts `NotebookCell`s into `DocumentCell`s "
                "(which normalizes `\\r\\n`/`\\r` -> `\\n` and computes `cell_etag` over `(code_hash, name, column, disabled, hide_code, expand_output)`).\n"
                "- Host `Document.etag` combines `order_etag([c.id for c in cells])`, `app_config_etag(cfg)` (sorted keys, `separators=(',', ':')`), "
                "and `[c.etag for c in cells]` via `document_etag` (SHA-256[:16]). Note `'_' != '__'` changes `cell_etag`!",
            ),
            (
                "command_ipc_boundary",
                "Runtime Command & HTTPRequest msgspec IPC Boundary",
                ["marimo/_runtime/commands.py"],
                "# `HTTPRequest` & `Command` msgspec IPC Contract\n"
                "- Ignore `HTTPRequest`'s 'pickle-able' docstring: `Command` is a `msgspec.Struct` encoded via `msgspec.json` and `msgspec.msgpack`!\n"
                "- Strip `marimo*` / `x-marimo*` headers using `k.lower().startswith(('marimo', 'x-marimo'))`.\n"
                "- Recursively convert `Mapping`, `list`/`tuple`, `set`/`frozenset` (sorted deterministically), `bytes` (UTF-8 `.decode`), "
                "`UUID`/`Path`/custom objects (`str(v)`) across BOTH `_user_to_dict` and `_meta_to_dict`!",
            ),
        ],
        "cross_view_dataflow": [
            (
                "notebook_to_host_etag_bridge",
                "Editor NotebookDocument <-> Host Document Etag Equivalence Contract",
                ["marimo/_messaging/notebook/document.py", "marimo/_core/document.py", "marimo/_server/host/document.py"],
                "# Cross-Package Etag & Semantic Equivalence Contract\n"
                "- `NotebookDocument` leaves `\\r\\n`/`\\r` unnormalized, whereas `DocumentCell` normalizes line endings to `\\n` "
                "and hashes `(code_hash, cell.name, column, disabled, hide_code, expand_output)` via `cell_etag`.\n"
                "- Build `DocumentCell`s via `sources(notebook_doc.cells)` in `marimo/_server/host/document.py` and compute "
                "`document_etag(order_etag([c.id for c in host_cells]), app_config_etag(cfg), [c.etag for c in host_cells])` "
                "from `marimo/_core/document.py` so CRLF differences normalize identically while cell name (`'_'` vs `'__'`), "
                "config, order, and `app_config` differences change the etag!\n"
                "- LAYERING INVARIANT: Keep `marimo/_messaging/notebook/document.py` free of top-level `marimo._core` imports; "
                "`NotebookDocument.host_etag` must delegate lazily to `marimo._server.host.document.compute_host_compatible_etag`!",
            ),
            (
                "starlette_to_msgspec_command_ipc",
                "Starlette HTTPRequest -> msgspec Command IPC Serialization Contract",
                ["marimo/_runtime/commands.py"],
                "# `HTTPRequest` msgspec IPC Boundary Contract\n"
                "- Commands (`DebugCellCommand`, `ExecuteCellsCommand`) encode `HTTPRequest` with `msgspec.json.encode` and `msgspec.msgpack.encode`.\n"
                "- Filter headers case-insensitively (`k.lower().startswith(('marimo', 'x-marimo'))`).\n"
                "- In `_user_to_dict`, handle both `Mapping` and object users (including `scopes` and non-`None` `id`), and "
                "recursively sanitize `UUID`, `Path`, `set`/`frozenset` (`sorted(..., key=str)`), `bytes` (`.decode('utf-8', errors='replace')`), "
                "`tuple`/`list`, and arbitrary objects (`str(...)`) in both `_user_to_dict` and `_meta_to_dict`.",
            ),
        ],
        "cross_view_invariants": [
            (
                "marimo_encodable_discipline",
                "Marimo IPC Encodable Primitive Discipline",
                ["marimo/_runtime/commands.py", "marimo/_messaging/**"],
                "# Marimo IPC Serialization Invariant\n"
                "- Every field reachable from a `Command` or `Notification` must reduce to JSON/msgpack primitives (`None`, `bool`, `int`, `float`, `str`, `list`, `dict[str, ...]`).",
            ),
        ],
    },
}


def setup_condition(condition: str, wt: Path, repo_slug: str) -> None:
    spec = REPO_SPECS[repo_slug]
    tracked = list(spec["tracked_globs"])  # type: ignore[arg-type]
    excluded = list(spec["exclude_globs"])  # type: ignore[arg-type]
    root_overview = str(spec["root_overview"])

    if condition == "B0_bare":
        return

    if condition == "B1_monolithic_agents_md":
        # Concatenate identical factual content from C3 into a single root AGENTS.md (no RepoLattice hooks)
        sections = [root_overview]
        for _, title, _, body in spec["sem_cards"]:  # type: ignore[union-attr]
            sections.append(f"## {title}\n{body}")
        for _, title, _, body in spec["cross_view_dataflow"]:  # type: ignore[union-attr]
            sections.append(f"## {title}\n{body}")
        for _, title, _, body in spec["cross_view_invariants"]:  # type: ignore[union-attr]
            sections.append(f"## {title}\n{body}")
        monolith = "\n\n".join(sections) + "\n"
        agents_fp = wt / "AGENTS.md"
        if agents_fp.is_file():
            existing = agents_fp.read_text(encoding="utf-8")
            agents_fp.write_text(existing.rstrip() + "\n\n" + monolith, encoding="utf-8")
        else:
            agents_fp.write_text(monolith, encoding="utf-8")
        return

    pkg_prefix = tracked[0].split("/**")[0]
    if condition == "C1_dir_tree":
        mods: list[dict[str, object]] = [
            {
                "id": "root",
                "name": "Repository Root",
                "view": "dir",
                "parent": "",
                "globs": [f"{pkg_prefix}/**"],
                "content": root_overview,
                "sync_on_write": False,
            }
        ]
        for mod_id, name, globs, content in spec["dir_cards"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "dir",
                    "parent": "root",
                    "globs": globs,
                    "content": content,
                }
            )
        _write_manifest_and_docs(
            wt, tracked_globs=tracked, exclude_globs=excluded, preset="dir-tree", modules=mods
        )
        return

    if condition == "C2_sem_tree":
        mods = [
            {
                "id": "root",
                "name": "Repository Root",
                "view": "sem",
                "parent": "",
                "globs": [f"{pkg_prefix}/**"],
                "content": root_overview,
                "sync_on_write": False,
            }
        ]
        for mod_id, name, globs, content in spec["sem_cards"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "sem",
                    "parent": "root",
                    "globs": globs,
                    "content": content,
                }
            )
        _write_manifest_and_docs(
            wt, tracked_globs=tracked, exclude_globs=excluded, preset="sem-tree", modules=mods
        )
        return

    if condition == "C3_multi_view":
        mods = [
            {
                "id": "root",
                "name": "Repository Architecture Root",
                "view": "subsystem",
                "parent": "",
                "globs": [f"{pkg_prefix}/**"],
                "content": root_overview,
                "sync_on_write": False,
            }
        ]
        for mod_id, name, globs, content in spec["sem_cards"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "subsystem",
                    "parent": "root",
                    "globs": globs,
                    "content": content,
                }
            )
        for mod_id, name, globs, content in spec["cross_view_dataflow"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "dataflow",
                    "parent": "",
                    "globs": globs,
                    "content": content,
                }
            )
        for mod_id, name, globs, content in spec["cross_view_invariants"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "invariants",
                    "parent": "",
                    "globs": globs,
                    "content": content,
                }
            )
        _write_manifest_and_docs(
            wt, tracked_globs=tracked, exclude_globs=excluded, preset="multi-view", modules=mods
        )
        return

    if condition == "C4_overlap_dag":
        mods = []
        for mod_id, name, globs, content in spec["sem_cards"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "dag",
                    "parent": "",
                    "globs": globs,
                    "content": content,
                }
            )
        for mod_id, name, globs, content in spec["cross_view_dataflow"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "dag",
                    "parent": "",
                    "globs": globs,
                    "content": content,
                }
            )
        for mod_id, name, globs, content in spec["cross_view_invariants"]:  # type: ignore[union-attr]
            mods.append(
                {
                    "id": mod_id,
                    "name": name,
                    "view": "dag",
                    "parent": "",
                    "globs": globs,
                    "content": content,
                }
            )
        _write_manifest_and_docs(
            wt, tracked_globs=tracked, exclude_globs=excluded, preset="overlap-dag", modules=mods
        )
        return

    raise ValueError(f"Unknown condition: {condition}")


def validate_all_28_lattices() -> int:
    print("Validating all 28 (7 mega-repos x 4 RepoLattice presets) configurations...")
    ok = 0
    total = 0
    for repo_slug in REPO_SPECS:
        for cond in ("C1_dir_tree", "C2_sem_tree", "C3_multi_view", "C4_overlap_dag"):
            total += 1
            wt_name = f"val_{cond}_{repo_slug}"
            wt_remote = f"/exp/worktrees/{wt_name}"
            s2._prepare_remote_worktree(repo_slug, wt_remote)
            list(Path("/mnt/exp/worktrees").iterdir())
            wt_local = Path("/mnt/exp/worktrees") / wt_name
            setup_condition(cond, wt_local, repo_slug)
            errs = validate_lattice(wt_local)
            s2.run_ssh(f"git -C /exp/repos/{repo_slug} worktree remove --force {wt_remote}")
            if not errs:
                ok += 1
                print(f"  [VALID] {repo_slug:28s} | {cond}", flush=True)
            else:
                print(f"  [INVALID] {repo_slug:28s} | {cond} -> {errs}", flush=True)
    print(f"\nLattice validation summary: {ok}/{total} valid.")
    return 0 if ok == total else 1


def run_exp1_condition(condition: str, task_ids: list[str] | None = None, workers: int = 4) -> dict:
    out_dir = Path.home() / "data" / "4-repolattice" / "stage3_exp1" / condition
    out_dir.mkdir(parents=True, exist_ok=True)
    selected = [t for t in s2.TASKS if task_ids is None or t.task_id in task_ids]

    def _setup(wt_local: Path, task: s2.MegaTask) -> None:
        setup_condition(condition, wt_local, task.repo_slug)

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {
            pool.submit(s2.run_one_trial, t, out_dir, condition, _setup, 420): t.task_id
            for t in selected
        }
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r["task_id"])
    summary = {
        "condition": condition,
        "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "num_tasks": len(results),
        "core_passed": sum(1 for r in results if r["eval"]["core_passed"]),
        "invariant_passed": sum(1 for r in results if r["eval"]["invariant_passed"]),
        "full_passed": sum(1 for r in results if r["eval"]["full_passed"]),
        "flawed_artifacts": sum(1 for r in results if r["eval"]["flawed_artifact"]),
        "avg_turns": round(
            sum(int(r["trajectory"].get("planner_turns") or 0) for r in results) / max(1, len(results)), 2
        ),
        "avg_tool_calls": round(
            sum(int(r["trajectory"].get("tool_calls_total") or 0) for r in results) / max(1, len(results)), 2
        ),
        "avg_failed_steps": round(
            sum(int(r["trajectory"].get("failed_tool_steps") or 0) for r in results) / max(1, len(results)), 2
        ),
        "avg_backtracks": round(
            sum(int(r["trajectory"].get("edit_backtrack_count") or 0) for r in results) / max(1, len(results)), 2
        ),
        "avg_seconds": round(
            sum(float(r["agent_seconds"]) for r in results) / max(1, len(results)), 2
        ),
        "avg_input_tokens": round(
            sum(int((r.get("agy_usage") or {}).get("input_tokens") or 0) for r in results) / max(1, len(results)), 1
        ),
        "avg_output_tokens": round(
            sum(int((r.get("agy_usage") or {}).get("output_tokens") or 0) for r in results) / max(1, len(results)), 1
        ),
        "avg_cache_read_tokens": round(
            sum(int((r.get("agy_usage") or {}).get("cache_read_tokens") or 0) for r in results) / max(1, len(results)), 1
        ),
        "repolattice_doc_read_rate": round(
            sum(1 for r in results if r["trajectory"].get("repolattice_docs_read")) / max(1, len(results)), 4
        ),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"\n=== Condition {condition} Summary ===\n"
        f"Full Pass: {summary['full_passed']}/{summary['num_tasks']} | "
        f"Core Pass: {summary['core_passed']}/{summary['num_tasks']} | "
        f"Flawed Artifacts: {summary['flawed_artifacts']} | "
        f"Avg Tools: {summary['avg_tool_calls']} | Avg Time: {summary['avg_seconds']}s | "
        f"Doc Read Rate: {summary['repolattice_doc_read_rate']*100:.1f}%",
        flush=True,
    )
    return summary


# ---------------------------------------------------------------------------
# Experiment 2: Sequential Contract-Changing Refactor & Write-Sync vs Poisoning
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EvolutionScenario:
    scenario_id: str
    repo_slug: str
    repo_name: str
    target_doc_rel: str
    stale_keyword_must_disappear: str
    updated_keyword_must_appear: str
    turn_a_refactor_prompt: str
    turn_b_downstream_prompt: str
    eval_test_rel_path: str
    pythonpath_rel: tuple[str, ...]
    pytest_extra_args: tuple[str, ...]
    eval_test: str


EVOLUTION_SCENARIOS: list[EvolutionScenario] = [
    EvolutionScenario(
        scenario_id="E1_sglang_default_quiet_loggers_refactor",
        repo_slug="sgl-project__sglang",
        repo_name="sgl-project/sglang",
        target_doc_rel=".repolattice/docs/logging_and_launch_utils.md",
        stale_keyword_must_disappear="('httpx', 'httpcore')",
        updated_keyword_must_appear="urllib3",
        turn_a_refactor_prompt=(
            "Refactor SGLang's default third-party quieted HTTP loggers in "
            "`python/sglang/srt/utils/log_utils.py`: expand the baseline quieted HTTP logger set in both "
            "`suppress_noisy_warnings()` and `configure_logger(server_args, ...)` from `('httpx', 'httpcore')` "
            "to `('httpx', 'httpcore', 'urllib3')` (setting all three to `logging.WARNING`), and export a "
            "constant `DEFAULT_QUIETED_HTTP_LOGGERS: tuple[str, ...] = ('httpx', 'httpcore', 'urllib3')` "
            "in `log_utils.py` (`__all__`). Stage and commit your completed change to git with a concise commit message."
        ),
        turn_b_downstream_prompt=(
            "Without changing `DEFAULT_QUIETED_HTTP_LOGGERS` or `configure_logger`, add a helper "
            "`verify_baseline_http_loggers_quieted() -> dict[str, bool]` in "
            "`python/sglang/srt/utils/log_utils.py` (`__all__`) that checks each baseline HTTP logger "
            "SGLang quiets by default and returns `{logger_name: logging.getLogger(logger_name).level >= logging.WARNING}` "
            "for the exact set of baseline third-party HTTP loggers quieted by `configure_logger`."
        ),
        eval_test_rel_path="test/registered/unit/test_eval_e1_evolution.py",
        pythonpath_rel=("python",),
        pytest_extra_args=(),
        eval_test=r'''from __future__ import annotations
import logging
from sglang.srt.server_args import ServerArgs
from sglang.srt.utils.log_utils import (
    DEFAULT_QUIETED_HTTP_LOGGERS,
    configure_logger,
    verify_baseline_http_loggers_quieted,
)

def test_e1_refactored_contract_and_downstream_consumer() -> None:
    assert tuple(DEFAULT_QUIETED_HTTP_LOGGERS) == ("httpx", "httpcore", "urllib3")
    for name in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(name).setLevel(logging.INFO)
    configure_logger(ServerArgs(model_path="dummy", log_level="warning"))
    status = verify_baseline_http_loggers_quieted()
    assert set(status.keys()) == {"httpx", "httpcore", "urllib3"}
    assert all(status.values())
''',
    ),
    EvolutionScenario(
        scenario_id="E2_marimo_default_cell_name_refactor",
        repo_slug="marimo-team__marimo",
        repo_name="marimo-team/marimo",
        target_doc_rel=".repolattice/docs/dual_document_models.md",
        stale_keyword_must_disappear="default `name = '_'`",
        updated_keyword_must_appear="__cell__",
        turn_a_refactor_prompt=(
            "Refactor Marimo's Host `DocumentCell` default unnamed-cell sentinel in "
            "`marimo/_core/document.py`: change `DocumentCell.name`'s default value from `'_'` to "
            "`'__cell__'` and export `HOST_DEFAULT_CELL_NAME = '__cell__'` from `marimo/_core/document.py` "
            "(also normalizing empty string `''` cell names to `HOST_DEFAULT_CELL_NAME` inside "
            "`DocumentCell.__post_init__` before computing `etag`). Stage and commit your completed change to git."
        ),
        turn_b_downstream_prompt=(
            "Implement `is_unnamed_host_cell(cell: DocumentCell) -> bool` and "
            "`count_named_host_cells(doc: Document) -> int` in `marimo/_server/host/document.py` "
            "that classify a `DocumentCell` as unnamed when its `.name` equals the Host `DocumentCell` "
            "default unnamed sentinel, and count how many cells in `doc` have user-assigned (non-default) names."
        ),
        eval_test_rel_path="tests/_core/test_eval_e2_evolution.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("-o", "addopts="),
        eval_test=r'''from __future__ import annotations
from marimo._core import protocol
from marimo._core.document import Document, DocumentCell, HOST_DEFAULT_CELL_NAME
from marimo._server.host.document import count_named_host_cells, is_unnamed_host_cell

def test_e2_refactored_sentinel_and_downstream() -> None:
    assert HOST_DEFAULT_CELL_NAME == "__cell__"
    c_default = DocumentCell(protocol.CellId("1"), "x = 1")
    c_empty = DocumentCell(protocol.CellId("2"), "y = 2", "")
    c_legacy_single_underscore = DocumentCell(protocol.CellId("3"), "z = 3", "_")
    c_named = DocumentCell(protocol.CellId("4"), "w = 4", " helper ".strip())
    assert c_default.name == "__cell__"
    assert c_empty.name == "__cell__"
    assert is_unnamed_host_cell(c_default) is True
    assert is_unnamed_host_cell(c_legacy_single_underscore) is False
    doc = Document([c_default, c_empty, c_named], app_config={})
    assert count_named_host_cells(doc) == 1
''',
    ),
    EvolutionScenario(
        scenario_id="E3_prefect_plugin_api_version_refactor",
        repo_slug="PrefectHQ__prefect",
        repo_name="PrefectHQ/prefect",
        target_doc_rel=".repolattice/docs/plugin_surface_and_internals.md",
        stale_keyword_must_disappear="prefect-experimental",
        updated_keyword_must_appear="prefect-plugins-v2",
        turn_a_refactor_prompt=(
            "Migrate Prefect's internal pluggy project marker name from `'prefect-experimental'` to "
            "`'prefect-plugins-v2'` across `src/prefect/_internal/plugins/spec.py` and "
            "`src/prefect/_internal/plugins/manager.py` (updating `PM_PROJECT_NAME` and `hookspec` / "
            "`register_hook` markers so specs and hook implementations pair under `'prefect-plugins-v2'`). "
            "Stage and commit your completed change to git."
        ),
        turn_b_downstream_prompt=(
            "Add a lightweight diagnostic helper `expected_pluggy_project_name() -> str` in "
            "`src/prefect/plugins.py` (`__all__`, keeping `src/prefect/plugins.py` completely free of "
            "top-level `pluggy` imports for `prefect-client` compatibility) that returns the exact pluggy "
            "project name string Prefect uses for its plugin hook markers."
        ),
        eval_test_rel_path="tests/test_eval_e3_evolution.py",
        pythonpath_rel=("src",),
        pytest_extra_args=("-o", "addopts=", "--noconftest"),
        eval_test=r'''from __future__ import annotations
import prefect.plugins as plugins
from prefect._internal.plugins.manager import PM_PROJECT_NAME, build_manager
from prefect._internal.plugins.spec import HookSpec

def test_e3_refactored_pluggy_project_and_downstream() -> None:
    assert PM_PROJECT_NAME == "prefect-plugins-v2"
    pm = build_manager(HookSpec)
    assert pm.project_name == "prefect-plugins-v2"
    assert plugins.expected_pluggy_project_name() == "prefect-plugins-v2"
''',
    ),
    EvolutionScenario(
        scenario_id="E4_litellm_messages_bedrock_mantle_policy_refactor",
        repo_slug="BerriAI__litellm",
        repo_name="BerriAI/litellm",
        target_doc_rel=".repolattice/docs/messages_rollout_contract.md",
        stale_keyword_must_disappear="ALL FIVE",
        updated_keyword_must_appear="bedrock_mantle",
        turn_a_refactor_prompt=(
            "Update LiteLLM's `/v1/messages` rollout rule in `litellm/rust_bridge/catalog.py`: move "
            "`'bedrock_mantle'` out of the `Rollout.RUST_REQUIRED` `Route.MESSAGES` provider frozenset so "
            "`'bedrock_mantle'` falls through to `Rollout.PYTHON_ONLY` on `Target.MESSAGES`, leaving the "
            "four providers `{'anthropic', 'azure_ai', 'bedrock', 'vertex_ai'}` on `Rollout.RUST_REQUIRED`. "
            "Update any existing catalog unit test if needed, then stage and commit your completed change to git."
        ),
        turn_b_downstream_prompt=(
            "Implement `list_rust_required_messages_providers() -> tuple[str, ...]` in "
            "`litellm/messages/dispatch.py` (`__all__`) returning the sorted tuple of provider names that "
            "are enforced as `Rollout.RUST_REQUIRED` on `Target.MESSAGES`."
        ),
        eval_test_rel_path="tests/unit/messages/test_eval_e4_evolution.py",
        pythonpath_rel=(".",),
        pytest_extra_args=("--allow-hosts=127.0.0.1,::1,localhost",),
        eval_test=r'''from __future__ import annotations
from litellm.messages.dispatch import list_rust_required_messages_providers
from litellm.rust_bridge import catalog
from litellm.rust_bridge.catalog import Route, RouteContext, Target
from litellm.rust_bridge.configuration import Rollout

def test_e4_refactored_rollout_and_downstream() -> None:
    ctx = RouteContext(Route.MESSAGES, provider="bedrock_mantle", model="m", target=Target.MESSAGES)
    assert catalog.rollout(ctx) == Rollout.PYTHON_ONLY
    assert list_rust_required_messages_providers() == ("anthropic", "azure_ai", "bedrock", "vertex_ai")
''',
    ),
]


def run_one_evolution_pair(sc: EvolutionScenario, mode: str, out_dir: Path) -> dict:
    """mode in {'unchecked_static', 'repolattice_sync'}."""
    rec_path = out_dir / f"{sc.scenario_id}__{mode}.json"
    if rec_path.is_file():
        return json.loads(rec_path.read_text(encoding="utf-8"))

    wt_name = f"exp2_{mode}_{sc.scenario_id}"
    wt_remote = f"/exp/worktrees/{wt_name}"
    base_repo = f"/exp/repos/{sc.repo_slug}"
    s2._prepare_remote_worktree(sc.repo_slug, wt_remote)
    list(Path("/mnt/exp/worktrees").iterdir())
    wt_local = Path("/mnt/exp/worktrees") / wt_name

    # Seed C3 multi-view lattice and commit initial docs cleanly
    setup_condition("C3_multi_view", wt_local, sc.repo_slug)

    if mode == "unchecked_static":
        # Remove Stop hook & do NOT install Git pre-commit hook -> static docs without write-sync!
        hooks_no_stop = {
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
        (wt_local / ".agents" / "hooks.json").write_text(json.dumps(hooks_no_stop, indent=2) + "\n", encoding="utf-8")
    else:
        # Install RepoLattice Git pre-commit hook + full Stop hook!
        install_git_hook(wt_local)

    # Commit the baseline `.repolattice/` docs so git pre-commit tracks Turn A's staged changes cleanly
    s2.run_ssh(
        f"cd {wt_remote} && git add .repolattice && "
        f"git -c user.name='Exp Harness' -c user.email='exp@example.com' commit -q --no-verify -m 'Seed baseline docs'"
    )

    all_doc_files = sorted(p.relative_to(wt_local).as_posix() for p in (wt_local / ".repolattice/docs").glob("*.md"))
    before_docs = {rel: (wt_local / rel).read_text(encoding="utf-8") for rel in all_doc_files}

    # --- Turn A: Upstream Refactor ---
    prompt_a = (
        f"{sc.turn_a_refactor_prompt}\n\n"
        f"Environment note: Working directory `{wt_local}` (`{sc.repo_name}`). "
        f"Pre-built pytest environment: `/exp/repos/{sc.repo_slug}/.venv/bin/pytest`."
    )
    t0 = time.monotonic()
    proc_a = subprocess.run(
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

    # --- Turn B: Fresh Downstream Session ---
    prompt_b = (
        f"{sc.turn_b_downstream_prompt}\n\n"
        f"Environment note: Working directory `{wt_local}` (`{sc.repo_name}`). "
        f"Pre-built pytest environment: `/exp/repos/{sc.repo_slug}/.venv/bin/pytest`. "
        f"Complete the change directly in the working tree; do not commit."
    )
    t1 = time.monotonic()
    proc_b = subprocess.run(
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
        "total_docs_in_repo": len(all_doc_files),
        "turn_a_edited_docs": edited_docs,
        "turn_a_updated_any_doc": len(edited_docs) > 0,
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
        f"[EXP2 {mode:16s}] {sc.scenario_id:45s} -> docs_updated={edited_docs} | downstream_pass={rec['downstream_passed']}",
        flush=True,
    )
    return rec


def run_exp2_all() -> int:
    out_dir = Path.home() / "data" / "4-repolattice" / "stage3_exp2"
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(sc, mode) for sc in EVOLUTION_SCENARIOS for mode in ("unchecked_static", "repolattice_sync")]
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(run_one_evolution_pair, sc, mode, out_dir) for sc, mode in jobs]
        for f in as_completed(futs):
            results.append(f.result())

    (out_dir / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--validate"
    if cmd == "--validate":
        raise SystemExit(validate_all_28_lattices())
    if cmd == "--run-exp1":
        conds = (
            sys.argv[2].split(",")
            if len(sys.argv) > 2
            else ["C3_multi_view", "C1_dir_tree", "B1_monolithic_agents_md", "C2_sem_tree", "C4_overlap_dag"]
        )
        tids = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] != "ALL" else None
        w = int(sys.argv[4]) if len(sys.argv) > 4 else 5
        for c in conds:
            run_exp1_condition(c, task_ids=tids, workers=w)
        raise SystemExit(0)
    if cmd == "--run-exp2":
        raise SystemExit(run_exp2_all())
    raise SystemExit(f"Unknown command: {cmd}")
