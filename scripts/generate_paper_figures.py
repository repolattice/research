#!/usr/bin/env python3
"""Generate 3 high-density, Tufte-style figures for the RepoLattice academic paper."""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D
import numpy as np

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.8,
        "axes.titlesize": 9.8,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.8,
        "axes.edgecolor": "#444444",
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": "#e5e5e5",
        "grid.linestyle": "-",
        "grid.linewidth": 0.6,
        "figure.dpi": 260,
    }
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = REPO_ROOT / "data" / "raw"
OUT_DIR = REPO_ROOT / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

TEAL = "#1f8a70"
DARK_TEAL = "#135e4c"
CORAL = "#d9534f"
AMBER = "#e09f3e"
SLATE = "#6c757d"
NAVY = "#2b4c7e"
LIGHT_CORAL = "#fdecea"
LIGHT_TEAL = "#e8f6f3"


def load_exp1() -> dict[str, dict[str, dict]]:
    base = DATA_RAW / "stage3_exp1"
    conds = [
        "B0_bare",
        "C2_sem_tree",
        "C1_dir_tree",
        "C3_multi_view",
        "C4_overlap_dag",
        "B1_monolithic_agents_md",
    ]
    out: dict[str, dict[str, dict]] = {}
    for c in conds:
        out[c] = {}
        for fp in sorted((base / c).glob("M*.json")):
            d = json.loads(fp.read_text(encoding="utf-8"))
            out[c][d["task_id"]] = d
    return out


def make_fig1(exp1: dict[str, dict[str, dict]]) -> None:
    """Fig 1: (A) Pure visual outcome/timeout/cards tile matrix, (B) Accuracy-vs-Cache Pareto, (C) Paired cache delta."""
    conds = [
        "B0_bare",
        "C2_sem_tree",
        "C1_dir_tree",
        "C3_multi_view",
        "C4_overlap_dag",
        "B1_monolithic_agents_md",
    ]
    short_conds = ["Bare", "C2\nSem", "C1\nDir", "C3\nMulti", "C4\nDAG", "Mono\n(7c)"]
    tids = sorted(exp1["B0_bare"].keys())
    n = len(tids)

    # Order tasks so the 5 bare-failing tasks appear cleanly at top
    bare_fail = [t for t in tids if not exp1["B0_bare"][t]["eval"]["full_passed"]]
    bare_pass = [t for t in tids if exp1["B0_bare"][t]["eval"]["full_passed"]]
    ordered = bare_fail + bare_pass

    repo_short = {
        "BerriAI/litellm": "LiteLLM",
        "sgl-project/sglang": "SGLang",
        "vllm-project/vllm": "vLLM",
        "huggingface/transformers": "HF-TF",
        "pydantic/pydantic-ai": "Pyd-AI",
        "PrefectHQ/prefect": "Prefect",
        "marimo-team/marimo": "Marimo",
    }
    ylbls = [f"{t[:3]} {repo_short[exp1['B0_bare'][t]['repo']]}" for t in ordered]

    fig = plt.figure(figsize=(13.2, 4.7))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1.25, 1.05], wspace=0.28)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])

    # --- Panel A: Visual Tile Matrix (Color=Pass/Flaw, Ring=Timeout, Dot Size=Cards Read) ---
    for i, t in enumerate(ordered):
        for j, c in enumerate(conds):
            rec = exp1[c][t]
            ok = bool(rec["eval"]["full_passed"])
            to = bool(rec.get("status") == "timeout" or rec.get("agy_returncode") == -9 or rec.get("agent_seconds", 0) >= 419)
            docs = len(rec["trajectory"].get("repolattice_docs_read") or [])
            face = TEAL if ok else CORAL
            rect = mpatches.FancyBboxPatch(
                (j - 0.43, i - 0.40),
                0.86,
                0.80,
                boxstyle="round,pad=0.02,rounding_size=0.08",
                facecolor=face,
                edgecolor="white",
                linewidth=0.9,
                alpha=0.92 if ok else 0.95,
            )
            ax1.add_patch(rect)
            if docs > 0:
                ax1.scatter(j, i, s=8 + docs * 7, color="white", alpha=0.88, zorder=4, edgecolors="none")
            if to:
                ax1.scatter(j, i, s=44, facecolors="none", edgecolors="#111111", linewidths=1.1, zorder=5)

    # Subtle separator between the 5 bare-failing and 15 bare-passing tasks
    ax1.axhline(len(bare_fail) - 0.5, color="#222222", linestyle="--", linewidth=0.9, zorder=6)
    ax1.set_xlim(-0.55, len(conds) - 0.45)
    ax1.set_ylim(n - 0.45, -0.55)
    ax1.set_xticks(range(len(conds)))
    ax1.set_xticklabels(short_conds, fontsize=7.8)
    ax1.set_yticks(range(n))
    ax1.set_yticklabels(ylbls, fontsize=7.1)
    ax1.spines["left"].set_visible(False)
    ax1.spines["bottom"].set_visible(False)
    ax1.tick_params(length=0)
    ax1.set_title("(a) Per-Task Outcome Matrix (n = 20)")

    leg_a = [
        mpatches.Patch(facecolor=TEAL, label="Pass"),
        mpatches.Patch(facecolor=CORAL, label="Silent flaw"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#666666", markersize=4.5, label="Cards read (size)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="none", markeredgecolor="#111111", markeredgewidth=1.0, markersize=5.5, label="Timeout"),
    ]
    ax1.legend(handles=leg_a, loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=7.3, handletextpad=0.4, columnspacing=0.9)

    # --- Panel B: Accuracy vs. Mean Cache-Read Pareto Frontier (with Output Token size & trajectory arrows) ---
    pareto_conds = ["B0_bare", "C2_sem_tree", "C1_dir_tree", "C3_multi_view", "C4_overlap_dag", "B1_monolithic_agents_md"]
    p_names = ["Bare", "Sem-Tree (C2)", "Dir-Tree (C1)", "Multi-View (C3)", "Overlap-DAG (C4)", "Mono (7-card)"]
    p_cols = [SLATE, AMBER, "#e67e22", TEAL, DARK_TEAL, NAVY]
    p_markers = ["o", "s", "D", "^", "P", "v"]

    xs = [np.mean([exp1[c][t]["agy_usage"]["cache_read_tokens"] for t in tids]) / 1e6 for c in pareto_conds]
    ys = [sum(1 for t in tids if exp1[c][t]["eval"]["full_passed"]) / n * 100.0 for c in pareto_conds]
    outs = [np.mean([exp1[c][t]["agy_usage"]["output_tokens"] for t in tids]) / 1e3 for c in pareto_conds]
    tos = [sum(1 for t in tids if (exp1[c][t].get("status") == "timeout" or exp1[c][t].get("agy_returncode") == -9 or exp1[c][t].get("agent_seconds", 0) >= 419)) for c in pareto_conds]

    # Single-partition ceiling band
    ax2.axhspan(70, 90, color=LIGHT_CORAL, alpha=0.42, zorder=0)
    ax2.axhline(90.0, color=CORAL, linestyle=":", linewidth=1.0, zorder=1)

    # Trajectory arrows from Bare to C3 and C4
    for idx in [3, 4]:
        ax2.annotate(
            "",
            xy=(xs[idx], ys[idx]),
            xytext=(xs[0], ys[0]),
            arrowprops={"arrowstyle": "->", "color": p_cols[idx], "lw": 1.15, "alpha": 0.55, "shrinkA": 7, "shrinkB": 8, "connectionstyle": "arc3,rad=0.12"},
            zorder=2,
        )

    offsets = {
        0: (0.00, -3.4, "center"),
        1: (0.02, -3.0, "right"),
        2: (0.01, -3.2, "right"),
        3: (-0.01, 2.2, "left"),
        4: (0.02, 2.2, "right"),
        5: (0.00, -3.5, "center"),
    }
    for i in range(len(pareto_conds)):
        sz = 45 + (outs[i] - 12.0) * 28
        ax2.scatter(xs[i], ys[i], s=sz, color=p_cols[i], marker=p_markers[i], edgecolor="white", linewidth=0.9, zorder=4)
        dx, dy, ha = offsets[i]
        ax2.text(xs[i] + dx, ys[i] + dy, f"{p_names[i]}", fontsize=7.6, fontweight="bold" if i in (3, 4) else "normal", color=p_cols[i], ha=ha)

    ax2.set_xlim(1.83, 1.14)
    ax2.set_ylim(70, 106)
    ax2.grid(True, zorder=0)
    ax2.set_xlabel("Mean Cache-Read Tokens (M, lower → better)")
    ax2.set_ylabel("Invariant-Sound Accuracy (%)")
    ax2.set_title("(b) Accuracy–Cost Pareto Frontier")

    # --- Panel C: Per-Task Paired Token Savings Distribution vs. Bare (Box + Strip) ---
    comp_conds = ["C2_sem_tree", "C1_dir_tree", "C3_multi_view", "C4_overlap_dag"]
    comp_lbls = ["C2", "C1", "C3", "C4"]
    comp_cols = [AMBER, "#e67e22", TEAL, DARK_TEAL]
    deltas_cache = []
    deltas_out = []
    for c in comp_conds:
        dc = [(exp1[c][t]["agy_usage"]["cache_read_tokens"] - exp1["B0_bare"][t]["agy_usage"]["cache_read_tokens"]) / exp1["B0_bare"][t]["agy_usage"]["cache_read_tokens"] * 100.0 for t in tids]
        do = [(exp1[c][t]["agy_usage"]["output_tokens"] - exp1["B0_bare"][t]["agy_usage"]["output_tokens"]) / exp1["B0_bare"][t]["agy_usage"]["output_tokens"] * 100.0 for t in tids]
        deltas_cache.append(dc)
        deltas_out.append(do)

    ax3.axhline(0.0, color="#333333", linestyle="--", linewidth=0.9, zorder=1)
    ax3.axhspan(-75, 0, color=LIGHT_TEAL, alpha=0.38, zorder=0)
    pos = np.arange(len(comp_conds))

    bp = ax3.boxplot(
        deltas_out,
        positions=pos,
        widths=0.45,
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "#111111", "linewidth": 1.4},
        whiskerprops={"color": "#555555", "linewidth": 0.9},
        capprops={"color": "#555555", "linewidth": 0.9},
    )
    for patch, col in zip(bp["boxes"], comp_cols):
        patch.set_facecolor(col)
        patch.set_alpha(0.35)
        patch.set_edgecolor(col)
        patch.set_linewidth(1.0)

    rng = np.random.default_rng(42)
    for i, (vals, col) in enumerate(zip(deltas_out, comp_cols)):
        jitter = rng.uniform(-0.14, 0.14, size=len(vals))
        ax3.scatter(np.full(len(vals), i) + jitter, vals, s=16, color=col, alpha=0.82, edgecolors="white", linewidth=0.35, zorder=4)
        mean_v = float(np.mean(vals))
        ax3.scatter(i, mean_v, s=38, color="#111111", marker="D", zorder=5)

    ax3.set_xticks(pos)
    ax3.set_xticklabels(comp_lbls, fontsize=8.2)
    ax3.set_ylim(-65, 55)
    ax3.set_ylabel("Output Token Change vs. Bare (%)")
    ax3.set_xlabel("Constraint Regime")
    ax3.grid(axis="y", zorder=0)
    ax3.set_title("(c) Paired Output Token Shift")
    leg_c = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=TEAL, markersize=5, label="Individual task"),
        Line2D([0], [0], marker="D", color="w", markerfacecolor="#111111", markersize=5, label="Mean shift"),
    ]
    ax3.legend(handles=leg_c, loc="upper right", frameon=False, fontsize=7.3)

    fig.savefig(OUT_DIR / "paper_fig1_spectrum_and_efficiency.png", dpi=260, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved paper_fig1_spectrum_and_efficiency.png")


def make_fig2() -> None:
    """Fig 2: (a) Dual-track Byte-Offset Truncation Cliff plot, (b) Context Scaling O(N) vs O(K), (c) Wall-clock shift."""
    base = DATA_RAW / "stage3_exp3_v2"
    b1_recs = {json.loads(p.read_text())["task_id"]: json.loads(p.read_text()) for p in sorted((base / "B1_full_scale_alpha").glob("M*.json"))}
    c3_recs = {json.loads(p.read_text())["task_id"]: json.loads(p.read_text()) for p in sorted((base / "C3_full_scale_v013").glob("M*.json"))}
    tids = sorted(b1_recs.keys())

    card_keys = {
        "M03_sglang_prepublish_and_ratchet_loggers": ("sglang_ci_ratchets", "M03"),
        "M09_pydantic_ai_turn_budget_capability": ("capability_cache_prefix_contract", "M09"),
        "M11_prefect_flow_hook_partial_kwargs_lockstep": ("flow_hook_bootstrap_lockstep", "M11"),
        "M13_marimo_dual_document_sync_etag": ("notebook_to_host_etag_bridge", "M13"),
        "M15_litellm_type_discipline_and_ci_shard": ("litellm_type_and_ci_discipline", "M15"),
        "M16_vllm_envs_audit_tag_compile_factor": ("vllm_envs_compile_factors", "M16"),
        "M17_sglang_server_args_namespace_and_docs": ("sglang_ci_ratchets", "M17"),
        "M18_pydantic_ai_spec_registered_capability": ("pydantic_ai_strict_warnings_and_exports", "M18"),
        "M19_transformers_lazy_cache_export": ("transformers_lazy_init_invariant", "M19"),
        "M20_prefect_client_setting_alias_and_export": ("prefect_settings_alias_and_export", "M20"),
    }

    fig = plt.figure(figsize=(13.0, 3.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.55, 1.15, 0.95], wspace=0.30)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])

    # --- Panel A: Dual-Track Byte-Offset Cliff Plot ---
    ax1.axvspan(24.0, 132.0, color=LIGHT_CORAL, alpha=0.55, zorder=0)
    ax1.axvline(24.0, color=CORAL, linestyle="--", linewidth=1.3, zorder=2)

    # Slight vertical jitter for overlapping offsets (e.g. M03/M17 at 92.1KB, M13/M16 at 27.1KB, M09/M18 at 80KB)
    jit_map = {"M03": 0.11, "M17": -0.11, "M13": 0.11, "M16": -0.11, "M09": 0.11, "M18": -0.11}
    for t in tids:
        ckey, short = card_keys[t]
        off_kb = b1_recs[t]["doc_stats"]["active_card_alpha_offsets"].get(ckey, {}).get("char_offset", 0) / 1000.0
        dy = jit_map.get(short, 0.0)
        b1_ok = bool(b1_recs[t]["full_passed"])
        c3_ok = bool(c3_recs[t]["full_passed"])
        # Vertical connector
        ax1.plot([off_kb, off_kb], [0.0 + dy, 1.0 + dy], color="#cccccc", linewidth=0.8, zorder=1)
        # Monolithic track (y=0)
        if b1_ok:
            ax1.scatter(off_kb, 0.0 + dy, s=54, color=NAVY, marker="o", edgecolor="white", linewidth=0.7, zorder=4)
        else:
            ax1.scatter(off_kb, 0.0 + dy, s=64, color=CORAL, marker="X", edgecolor="white", linewidth=0.5, zorder=5)
        # RepoLattice track (y=1)
        ax1.scatter(off_kb, 1.0 + dy, s=54, color=TEAL if c3_ok else CORAL, marker="o", edgecolor="white", linewidth=0.7, zorder=4)

    ax1.set_yticks([0.0, 1.0])
    ax1.set_yticklabels(["Monolithic\n(60-subsys)", "RepoLattice\n(60-subsys)"], fontsize=8.4)
    ax1.set_ylim(-0.45, 1.48)
    ax1.set_xlim(0, 130)
    ax1.set_xlabel("Invariant Card Offset in Alphabetical Root File (KB)")
    ax1.grid(axis="x", zorder=0)
    ax1.set_title("(a) Outcome vs. Offset (~24 KB Truncation Zone)")
    leg1 = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=TEAL, markersize=6, label="Pass (RepoLattice)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=NAVY, markersize=6, label="Pass (Monolithic)"),
        Line2D([0], [0], marker="X", color="w", markerfacecolor=CORAL, markersize=7, label="Silent flaw"),
    ]
    ax1.legend(handles=leg1, loc="lower center", bbox_to_anchor=(0.5, -0.34), ncol=3, frameon=False, fontsize=7.3, handletextpad=0.35, columnspacing=0.9)

    # --- Panel B: Loaded Context vs. Total Subsystems (O(N) vs O(K)) ---
    mods = np.array([7, 15, 30, 45, 60])
    mono_total_kb = mods * 2.33  # ~140 KB at 60 modules
    mono_eff_kb = np.minimum(mono_total_kb, 24.0)
    rl_kb = np.array([3.2, 3.22, 3.25, 3.26, 3.28])  # ~3.55 -> 3.60 cards * ~0.9 KB

    ax2.plot(mods, mono_total_kb, color=CORAL, linestyle=":", linewidth=1.4, label="Root file size O(N)")
    ax2.plot(mods, mono_eff_kb, color=CORAL, linewidth=2.0, marker="s", markersize=4.5, label="Root window (24 KB cap)")
    ax2.fill_between(mods, mono_eff_kb, mono_total_kb, where=mono_total_kb > 24.0, color=CORAL, alpha=0.14)
    ax2.plot(mods, rl_kb, color=TEAL, linewidth=2.2, marker="o", markersize=5.0, label="RepoLattice loaded O(K)")
    ax2.set_xlabel("Documented Subsystems (|M|)")
    ax2.set_ylabel("Documentation Size (KB)")
    ax2.set_xlim(4, 64)
    ax2.set_ylim(0, 152)
    ax2.grid(True, zorder=0)
    ax2.legend(loc="upper left", frameon=False, fontsize=7.2)
    ax2.set_title("(b) Context Scaling: O(N) vs. O(K)")

    # --- Panel C: Paired Wall-Clock Latency Slopegraph (Monolithic vs RepoLattice at 60 Subsystems) ---
    b1_w = [b1_recs[t]["wall_seconds"] for t in tids]
    c3_w = [c3_recs[t]["wall_seconds"] for t in tids]
    for bw, cw in zip(b1_w, c3_w):
        col = TEAL if cw <= bw else "#bbbbbb"
        ax3.plot([0, 1], [bw, cw], color=col, linewidth=1.0, alpha=0.72, zorder=2)
        ax3.scatter([0, 1], [bw, cw], s=22, color=col, zorder=3)
    ax3.plot([0, 1], [np.mean(b1_w), np.mean(c3_w)], color="#111111", linewidth=2.3, marker="D", markersize=5.5, zorder=5, label="Mean")
    ax3.set_xticks([0, 1])
    ax3.set_xticklabels(["Mono\n(60c)", "C3\n(60c)"], fontsize=8.4)
    ax3.set_xlim(-0.25, 1.25)
    ax3.set_ylim(210, 445)
    ax3.set_ylabel("Wall-Clock Time (s)")
    ax3.grid(axis="y", zorder=0)
    ax3.set_title("(c) Latency Shift (n = 10)")

    fig.savefig(OUT_DIR / "paper_fig2_scaling_cliff.png", dpi=260, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved paper_fig2_scaling_cliff.png")


def make_fig3() -> None:
    """Fig 3: (a) Cold-Start Non-Monotonic Curve (Exp 4), (b) Discrete Card Waffle Blast Radius (Exp 2), (c) Staleness Slopegraph (Exp 2B)."""
    fig = plt.figure(figsize=(13.0, 3.5))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.15, 1.20, 0.95], wspace=0.32)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])

    # --- Panel A: Cold-Start Authoring Tier Progression (Non-Monotonic Dip) ---
    e4_base = DATA_RAW / "stage3_exp4_bootstrap"
    s_pass = sum(json.loads(p.read_text())["full_passed"] for p in sorted((e4_base / "C3_zero_token_static").glob("M*.json")))
    d_pass = sum(json.loads(p.read_text())["full_passed"] for p in sorted((e4_base / "C3_auto_deepseek").glob("M*.json")))

    tiers = ["Bare\n($0)", "Static\n($0, 0 tok)", "Static+LLM\n($0.001)", "Curated\n(Sync)"]
    vals = [0.0, s_pass / 5 * 100.0, d_pass / 5 * 100.0, 100.0]
    cols = [SLATE, NAVY, AMBER, TEAL]
    x = np.arange(4)

    ax1.plot(x, vals, color="#555555", linewidth=1.6, linestyle="-", zorder=2)
    ax1.fill_between(x, 0, vals, color=TEAL, alpha=0.09, zorder=1)
    for i in range(4):
        ax1.scatter(x[i], vals[i], s=78, color=cols[i], edgecolor="white", linewidth=1.0, zorder=4)
    # Subtle dip highlight between Static (60%) and Static+LLM (40%)
    ax1.plot([1, 2], [vals[1], vals[2]], color=CORAL, linewidth=2.2, zorder=3)

    ax1.set_xticks(x)
    ax1.set_xticklabels(tiers, fontsize=7.8)
    ax1.set_ylim(-8, 114)
    ax1.set_ylabel("Hard-Task Flaw Recovery (%)")
    ax1.grid(axis="y", zorder=0)
    ax1.set_title("(a) Cold-Start Recovery (n = 5)")

    # --- Panel B: Discrete Card-Grid Blast Radius (Exp 2 E1-E4 vs Monolithic) ---
    exp2_dir = DATA_RAW / "stage3_exp2"
    scens = [
        ("E1_sglang_default_quiet_loggers_refactor", "SGLang"),
        ("E2_marimo_default_cell_name_refactor", "Marimo"),
        ("E3_prefect_plugin_api_version_refactor", "Prefect"),
        ("E4_litellm_messages_bedrock_mantle_policy_refactor", "LiteLLM"),
    ]
    for row_idx, (sid, label) in enumerate(scens):
        rec = json.loads((exp2_dir / f"{sid}__repolattice_sync.json").read_text())
        tot = rec["total_docs_in_repo"]
        edited = len(rec["turn_a_edited_docs"])
        y_base = len(scens) - 1 - row_idx
        # Draw monolithic bar (top slim bar) = 100% of that repo's documentation touched
        ax2.add_patch(mpatches.FancyBboxPatch((0.06, y_base + 0.14), tot - 0.12, 0.22, boxstyle="round,pad=0.02,rounding_size=0.06", facecolor=CORAL, alpha=0.78, edgecolor="none"))
        # Draw discrete card tiles (bottom row)
        for k in range(tot):
            col = TEAL if k < edited else "#e2e6ea"
            ax2.add_patch(mpatches.FancyBboxPatch((k + 0.06, y_base - 0.30), 0.86, 0.36, boxstyle="round,pad=0.02,rounding_size=0.07", facecolor=col, edgecolor="white", linewidth=0.7))

    ax2.set_xlim(-0.15, 7.25)
    ax2.set_ylim(-0.55, len(scens) - 0.35)
    ax2.set_yticks(range(len(scens)))
    ax2.set_yticklabels([lbl for _, lbl in reversed(scens)], fontsize=8.4)
    ax2.set_xlabel("Module Cards in Repository (each tile = 1 card)")
    ax2.spines["left"].set_visible(False)
    ax2.tick_params(axis="y", length=0)
    ax2.set_title("(b) Refactor Write-Sync Blast Radius")
    leg2 = [
        mpatches.Patch(facecolor=CORAL, alpha=0.78, label="Monolithic (100%)"),
        mpatches.Patch(facecolor=TEAL, label="Edited card"),
        mpatches.Patch(facecolor="#e2e6ea", label="Untouched card"),
    ]
    ax2.legend(handles=leg2, loc="lower center", bbox_to_anchor=(0.5, -0.30), ncol=3, frameon=False, fontsize=7.0, handletextpad=0.35, columnspacing=0.7)

    # --- Panel C: Controlled Stale-vs.-Synced Latency Slopegraph (Exp 2B) ---
    exp2b_dir = DATA_RAW / "stage3_exp2b_poisoning"
    p_ids = [
        "P1_marimo_etag_24hex_poison",
        "P2_vllm_filemapper_16hex_poison",
        "P3_marimo_stripped_headers_poison",
        "P4_litellm_vertex_policy_poison",
    ]
    synced_s, stale_s = [], []
    for pid in p_ids:
        r_sync = json.loads((exp2b_dir / f"{pid}__repolattice_synced_docs.json").read_text())
        r_stale = json.loads((exp2b_dir / f"{pid}__stale_unchecked_docs.json").read_text())
        synced_s.append(r_sync["wall_seconds"])
        stale_s.append(r_stale["wall_seconds"])
        col = CORAL if r_stale["wall_seconds"] > r_sync["wall_seconds"] else SLATE
        ax3.plot([0, 1], [r_sync["wall_seconds"], r_stale["wall_seconds"]], color=col, linewidth=1.3, alpha=0.82, zorder=2)
        ax3.scatter([0, 1], [r_sync["wall_seconds"], r_stale["wall_seconds"]], s=34, color=col, edgecolor="white", linewidth=0.6, zorder=4)

    ax3.plot([0, 1], [np.mean(synced_s), np.mean(stale_s)], color="#111111", linewidth=2.4, marker="D", markersize=5.5, zorder=5)
    ax3.set_xticks([0, 1])
    ax3.set_xticklabels(["Synced\nCards", "Stale\nCards"], fontsize=8.4)
    ax3.set_xlim(-0.25, 1.25)
    ax3.set_ylim(55, 180)
    ax3.set_ylabel("Downstream Wall Time (s)")
    ax3.grid(axis="y", zorder=0)
    ax3.set_title("(c) Staleness Latency Penalty")

    fig.savefig(OUT_DIR / "paper_fig3_lifecycle_economics.png", dpi=260, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved paper_fig3_lifecycle_economics.png")


if __name__ == "__main__":
    exp1 = load_exp1()
    make_fig1(exp1)
    make_fig2()
    make_fig3()
    print("All 3 Tufte-style paper figures generated successfully.")
