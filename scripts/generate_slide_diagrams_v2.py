#!/usr/bin/env python3
"""Generate clean, minimalist 2-color (Black + Academic Navy on pure White, zero gradients) diagrams."""
from __future__ import annotations

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

plt.rcParams.update(
    {
        "font.sans-serif": ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "figure.dpi": 260,
    }
)

OUT_DIR = Path(__file__).resolve().parent.parent / "figures" / "slides_v2"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Strict flat 2-color palette (Black/Gray + ONE Academic Navy on pure White, zero gradients)
INK = "#1A1A1A"
GRAY = "#555555"
LIGHT_GRAY = "#F4F6F8"
BORDER = "#B8C2CC"
NAVY = "#1B365D"
SOFT_NAVY = "#EDF2F7"
WHITE = "#FFFFFF"


def box(ax, x, y, w, h, fc=WHITE, ec=INK, lw=1.0, ls="-", zorder=2):
    p = mpatches.Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=zorder)
    ax.add_patch(p)
    return p


def arrow(ax, x1, y1, x2, y2, color=NAVY, lw=1.4, rad=0.0, ls="-", zorder=5):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops={
            "arrowstyle": "->,head_width=0.28,head_length=0.28",
            "color": color,
            "lw": lw,
            "ls": ls,
            "connectionstyle": f"arc3,rad={rad}",
        },
        zorder=zorder,
    )


def make_problem_2color() -> None:
    """Slide 2 visual: 3 repo-induced causes -> Agent edit -> Silent Artifact Flaws."""
    fig, ax = plt.subplots(figsize=(11.8, 4.7), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.0)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    # Left column: 3 root causes
    ax.text(1.75, 4.88, "仓库侧三大诱因", ha="center", va="center", fontsize=11.0, fontweight="bold", color=INK)
    causes = [
        (3.45, "局部视角盲区", "百万行仓库仅读 4–5 个文件\n看不到远处约束与同步副本"),
        (1.90, "仓内过期线索", "旧注释 / 旧说明文档失效\n在局部误导 Agent 做出错误假设"),
        (0.35, "预训练架构漂移", "旧版开源记忆与近期重构冲突\n沿用已废弃的接口或包结构"),
    ]
    for y, title, sub in causes:
        box(ax, 0.20, y, 3.10, 1.15, fc=LIGHT_GRAY, ec=BORDER, lw=1.0)
        ax.text(1.75, y + 0.84, title, ha="center", va="center", fontsize=10.2, fontweight="bold", color=INK)
        ax.text(1.75, y + 0.36, sub, ha="center", va="center", fontsize=8.3, color=GRAY, linespacing=1.3)
        arrow(ax, 3.32, y + 0.57, 4.35, 2.55, color=GRAY, lw=1.25)

    # Center box: Coding Agent
    box(ax, 4.38, 1.75, 2.35, 1.60, fc=WHITE, ec=INK, lw=1.4)
    ax.text(5.555, 2.86, "AI Coding Agent", ha="center", va="center", fontsize=10.5, fontweight="bold", color=INK)
    ax.text(5.555, 2.28, "局部检索 → 编写代码\n运行局部单元测试", ha="center", va="center", fontsize=8.5, color=GRAY, linespacing=1.35)

    # Right column: Split outcomes
    ax.text(9.80, 4.88, "评测结果分裂", ha="center", va="center", fontsize=11.0, fontweight="bold", color=NAVY)

    # Top right: Functional tests pass
    box(ax, 7.80, 3.22, 3.95, 1.28, fc=WHITE, ec=BORDER, lw=1.1)
    ax.text(9.775, 4.10, "√  用户功能测试：100% 通过", ha="center", va="center", fontsize=10.2, fontweight="bold", color=INK)
    ax.text(9.775, 3.58, "传统基准到此即判定「成功」", ha="center", va="center", fontsize=8.6, color=GRAY)

    # Bottom right: Hidden architectural/CI invariants broken
    box(ax, 7.80, 0.55, 3.95, 2.25, fc=SOFT_NAVY, ec=NAVY, lw=1.6)
    box(ax, 7.80, 2.26, 3.95, 0.54, fc=NAVY, ec=NAVY, lw=1.0, zorder=3)
    ax.text(9.775, 2.53, "×  隐性产物缺陷（Silent Artifact Flaws）", ha="center", va="center", fontsize=9.8, fontweight="bold", color=WHITE, zorder=4)
    ax.text(
        8.05,
        1.40,
        "1. 漏改跨目录同步副本（如 Prefect）\n"
        "2. 破坏隐藏 CI / 缓存前缀契约（如 Pydantic-AI）\n"
        "3. 违反零导入分层边界（如 Marimo / vLLM）\n"
        "4. 甚至篡改测试白名单绕过报错",
        ha="left",
        va="center",
        fontsize=8.6,
        color=NAVY,
        linespacing=1.48,
        zorder=4,
    )

    arrow(ax, 6.75, 2.85, 7.77, 3.82, color=GRAY, lw=1.3)
    arrow(ax, 6.75, 2.25, 7.77, 1.72, color=NAVY, lw=1.6)

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig_problem_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_problem_2color.png")


def make_prior_problems_2color() -> None:
    """Slide 3 visual: Left = Monolithic AGENTS.md 24KB cliff; Right = RepoGraph & LLM summaries."""
    fig, ax = plt.subplots(figsize=(11.8, 4.75), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.0)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    # Left panel: Monolithic AGENTS.md ~24 KB truncation cliff
    box(ax, 0.15, 0.25, 5.85, 4.75, fc=WHITE, ec=NAVY, lw=1.3)
    box(ax, 0.15, 4.46, 5.85, 0.54, fc=NAVY, ec=NAVY, lw=1.0, zorder=3)
    ax.text(3.075, 4.73, "方案 1：单体根文档（AGENTS.md / CLAUDE.md）", ha="center", va="center", fontsize=9.8, fontweight="bold", color=WHITE, zorder=4)

    # Stacked file bar showing 120-155 KB vs 24 KB cutoff
    bx, bw = 0.55, 2.35
    # Top visible ~24 KB slice
    box(ax, bx, 3.22, bw, 0.82, fc=SOFT_NAVY, ec=NAVY, lw=1.2)
    ax.text(bx + bw / 2, 3.63, "前 ~10 个子系统\n(~24 KB 全量注入)", ha="center", va="center", fontsize=8.3, fontweight="bold", color=NAVY, linespacing=1.25)

    # Bottom truncated ~100-130 KB slice
    box(ax, bx, 0.72, bw, 2.42, fc=LIGHT_GRAY, ec=BORDER, lw=1.0, ls="--")
    ax.text(bx + bw / 2, 2.05, "其余 ~50 个子系统\n(约 100–130 KB)\n\n× 全部静默截断丢失", ha="center", va="center", fontsize=8.6, color=GRAY, linespacing=1.35)

    # Cutoff line
    ax.plot([0.38, 3.12], [3.18, 3.18], color=NAVY, lw=1.8, ls="--", zorder=5)
    ax.text(1.75, 0.48, "等价写全 60 子系统（各 ~2 KB）即达 120–155 KB", ha="center", va="center", fontsize=7.6, color=GRAY)

    # Callouts right of the stacked bar
    ax.text(3.20, 3.74, "容量二难：", ha="left", va="center", fontsize=8.8, fontweight="bold", color=NAVY)
    ax.text(3.20, 3.22, "1. 写短了 (<24 KB)\n    装不下几十个子系统细粒度约束", ha="left", va="center", fontsize=8.2, color=INK, linespacing=1.28)
    ax.text(3.20, 2.26, "2. 写全了 (120–155 KB)\n    撞上 ~24 KB 截断线，尾部全丢\n    且首轮塞满 O(N) 无关噪音", ha="left", va="center", fontsize=8.2, fontweight="bold", color=NAVY, linespacing=1.28)
    ax.text(3.20, 1.18, "3. 单点 100% 写冲突\n    所有改动争抢同一文件，极易过期", ha="left", va="center", fontsize=8.2, color=INK, linespacing=1.28)
    arrow(ax, 3.16, 3.18, 2.95, 3.18, color=NAVY, lw=1.4)

    # Right panel top: Code Graph / Symbol Index
    box(ax, 6.35, 2.75, 5.50, 2.25, fc=WHITE, ec=BORDER, lw=1.1)
    box(ax, 6.35, 4.46, 5.50, 0.54, fc=LIGHT_GRAY, ec=BORDER, lw=1.0, zorder=3)
    ax.text(9.10, 4.73, "方案 2：静态代码图 / 符号索引（RepoGraph 等）", ha="center", va="center", fontsize=9.6, fontweight="bold", color=INK, zorder=4)
    ax.text(
        6.62,
        3.60,
        "做法：离线构建函数调用图、导入依赖图\n"
        "问题 1：只含语法边，无法表达规范契约\n"
        "   （如 CI 门禁、缓存前缀规则、跨目录副本）\n"
        "问题 2：仅辅助读代码，无写后文档同步机制",
        ha="left",
        va="center",
        fontsize=8.6,
        color=INK,
        linespacing=1.45,
    )

    # Right panel bottom: Full-repo LLM summary
    box(ax, 6.35, 0.25, 5.50, 2.20, fc=WHITE, ec=BORDER, lw=1.1)
    box(ax, 6.35, 1.91, 5.50, 0.54, fc=LIGHT_GRAY, ec=BORDER, lw=1.0, zorder=3)
    ax.text(9.10, 2.18, "方案 3：全仓 LLM 自动总结（DeepWiki 等）", ha="center", va="center", fontsize=9.6, fontweight="bold", color=INK, zorder=4)
    ax.text(
        6.62,
        1.08,
        "做法：提前用 LLM 通读仓库生成高层概述\n"
        "问题 1：冷启动 Token 成本高，重构后迅速过期\n"
        "问题 2：浅层改写模糊具体边界条件，反降精度\n"
        "   （Gloaguen et al., 2026 及本实验均证实）",
        ha="left",
        va="center",
        fontsize=8.6,
        color=INK,
        linespacing=1.45,
    )

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig_prior_problems_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_prior_problems_2color.png")


def make_topology_2color() -> None:
    """Slide 4 visual: Minimalist 2-color C1-C4 topology comparison on pure white."""
    fig, axes = plt.subplots(1, 4, figsize=(12.0, 3.65), facecolor=WHITE)
    titles = [
        ("C1 物理目录树", "单视图 · 对齐文件夹", False),
        ("C2 语义单树", "单视图 · 块内互斥", False),
        ("C3 多视图 (AND-OR)", "子系统树 + 不变量视图", True),
        ("C4 受限重叠 DAG", "允许重叠 · 免建根卡", True),
    ]
    for idx, (ax, (title, sub, ok)) in enumerate(zip(axes, titles)):
        ax.set_facecolor(WHITE)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 8.2)
        ax.axis("off")

        ec_outer = NAVY if ok else BORDER
        lw_outer = 1.5 if ok else 1.0
        box(ax, 0.18, 0.18, 9.64, 7.84, fc=WHITE, ec=ec_outer, lw=lw_outer)
        box(ax, 0.18, 6.82, 9.64, 1.20, fc=NAVY if ok else LIGHT_GRAY, ec=ec_outer, lw=lw_outer, zorder=3)
        ax.text(5.0, 7.60, title, ha="center", va="center", fontsize=10.2, fontweight="bold", color=WHITE if ok else INK, zorder=4)
        ax.text(5.0, 7.08, sub, ha="center", va="center", fontsize=8.0, color="#DCE6F2" if ok else GRAY, zorder=4)

        # Two physical folders A, B
        box(ax, 0.75, 1.95, 3.75, 2.35, fc=LIGHT_GRAY, ec=BORDER, lw=0.9, zorder=2)
        box(ax, 5.50, 1.95, 3.75, 2.35, fc=LIGHT_GRAY, ec=BORDER, lw=0.9, zorder=2)
        ax.text(2.62, 3.96, "目录 A", ha="center", va="center", fontsize=8.2, color=GRAY, zorder=3)
        ax.text(7.38, 3.96, "目录 B", ha="center", va="center", fontsize=8.2, color=GRAY, zorder=3)

        # 4 files: inner 2 share a cross-directory invariant
        pts = [(1.65, 2.85, False), (3.60, 2.85, True), (6.40, 2.85, True), (8.35, 2.85, False)]
        for fx, fy, inv in pts:
            ax.scatter(
                fx,
                fy,
                s=100 if inv else 62,
                color=NAVY if (inv and ok) else (INK if inv else "#9AA5B1"),
                marker="^" if inv else "o",
                zorder=5,
            )

        if idx in (0, 1):
            box(ax, 3.55, 5.25, 2.90, 0.82, fc=LIGHT_GRAY, ec=GRAY, lw=0.9, zorder=3)
            ax.text(5.0, 5.66, "根总览卡", ha="center", va="center", fontsize=8.2, color=INK, zorder=4)
            ax.plot([4.4, 2.62], [5.25, 4.30], color=GRAY, lw=1.0, zorder=2)
            ax.plot([5.6, 7.38], [5.25, 4.30], color=GRAY, lw=1.0, zorder=2)
            if idx == 1:
                ax.plot([5.0, 5.0], [1.82, 4.45], color=GRAY, ls=":", lw=1.4, zorder=4)
            ax.plot([3.60, 6.40], [2.85, 2.85], color=INK, ls="--", lw=1.3, zorder=4)
            foot = "× 跨目录约束无处安放" if idx == 0 else "× 仍受单划分天花板限制"
            ax.text(5.0, 0.95, foot, ha="center", va="center", fontsize=8.3, color=GRAY)
        elif idx == 2:
            box(ax, 0.75, 5.25, 3.50, 0.82, fc=LIGHT_GRAY, ec=GRAY, lw=0.9, zorder=3)
            ax.text(2.50, 5.66, "视图1: 子系统树", ha="center", va="center", fontsize=8.0, color=INK, zorder=4)
            box(ax, 4.75, 5.25, 4.50, 0.82, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
            ax.text(7.00, 5.66, "视图2: 跨切面不变量", ha="center", va="center", fontsize=8.0, fontweight="bold", color=NAVY, zorder=4)
            box(ax, 2.95, 2.30, 4.10, 1.12, fc=SOFT_NAVY, ec=NAVY, lw=1.3, zorder=3)
            arrow(ax, 7.00, 5.22, 5.00, 3.45, color=NAVY, lw=1.3)
            ax.text(5.0, 0.95, "√ 独立视图精准绑定跨目录文件", ha="center", va="center", fontsize=8.3, fontweight="bold", color=NAVY)
        else:
            box(ax, 1.75, 5.25, 6.50, 0.82, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
            ax.text(5.0, 5.66, "受限重叠契约卡（无根总览卡）", ha="center", va="center", fontsize=8.0, fontweight="bold", color=NAVY, zorder=4)
            box(ax, 2.95, 2.30, 4.10, 1.12, fc=SOFT_NAVY, ec=NAVY, lw=1.3, zorder=3)
            arrow(ax, 5.00, 5.22, 5.00, 3.45, color=NAVY, lw=1.3)
            ax.text(5.0, 0.95, "√ 灵活覆盖且零根卡维护噪音", ha="center", va="center", fontsize=8.3, fontweight="bold", color=NAVY)

    plt.tight_layout(pad=0.35)
    fig.savefig(OUT_DIR / "fig_topology_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_topology_2color.png")


def make_vllm_structure_2color() -> None:
    """Slide 5 visual: Zero-crossing sandwich layout of real vllm-project/vllm multi-view card hierarchy."""
    fig, ax = plt.subplots(figsize=(12.0, 5.45), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 5.85)
    ax.axis("off")

    # 6 aligned column x-ranges (left, width) across all 3 bands -> ZERO line crossings!
    cols = [
        (0.35, 1.95, "vllm/v1/\nkv_offload/**", "kv_offload\n_dir.md"),
        (2.48, 1.62, "vllm/\nparser/**", "parser\n_dir.md"),
        (4.28, 1.62, "vllm/\nreasoning/**", "reasoning\n_dir.md"),
        (6.08, 1.72, "vllm/\ntool_parsers/**", "tool_parsers\n_dir.md"),
        (7.98, 1.85, "vllm/v1/\nstructured_output/**", "structured_output\n(+56 子系统卡)"),
        (10.01, 1.84, "vllm/\nenvs.py", "envs_dir.md\n(配置与环境)"),
    ]
    centers = [x + w / 2 for x, w, _, _ in cols]

    # =========================================================================
    # BAND 1 (TOP): View 1 — Subsystem Directory Tree
    # =========================================================================
    box(ax, 0.15, 3.48, 11.90, 2.24, fc=WHITE, ec=BORDER, lw=1.1)
    box(ax, 0.15, 5.26, 11.90, 0.46, fc=LIGHT_GRAY, ec=BORDER, lw=1.0, zorder=3)
    ax.text(6.10, 5.49, "视图 1：子系统层级树（覆盖 vllm/** · 共 60 张目录/子系统卡）", ha="center", va="center", fontsize=9.3, fontweight="bold", color=INK, zorder=4)

    # Root card centered
    box(ax, 4.30, 4.56, 3.60, 0.56, fc=LIGHT_GRAY, ec=INK, lw=1.1, zorder=3)
    ax.text(6.10, 4.92, "root.md（仓库总览 · vllm/**）", ha="center", va="center", fontsize=8.6, fontweight="bold", color=INK, zorder=4)
    ax.text(6.10, 4.68, "V1 引擎架构 · 双 KV-offload 栈 · 统一 ParserEngine", ha="center", va="center", fontsize=7.2, color=GRAY, zorder=4)

    # Child directory cards aligned above each physical column
    for (x, w, _, card_lab), cx in zip(cols, centers):
        box(ax, x, 3.62, w, 0.62, fc=WHITE, ec=INK, lw=0.95, zorder=3)
        ax.text(cx, 3.93, card_lab, ha="center", va="center", fontsize=7.6, color=INK, linespacing=1.18, zorder=4)
        ax.plot([6.10, cx], [4.56, 4.24], color=GRAY, lw=0.95, zorder=2)

    # =========================================================================
    # BAND 2 (MIDDLE): Physical vLLM Source Files
    # =========================================================================
    box(ax, 0.15, 2.24, 11.90, 0.94, fc=LIGHT_GRAY, ec=BORDER, lw=1.0)
    ax.text(
        6.10,
        3.04,
        "vllm-project/vllm 物理源码目录（3.13M LoC · 5,005 个 Python 文件）",
        ha="center",
        va="center",
        fontsize=8.0,
        fontweight="bold",
        color=GRAY,
        bbox={"boxstyle": "square,pad=0.12", "facecolor": LIGHT_GRAY, "edgecolor": "none"},
        zorder=5,
    )

    for (x, w, dir_lab, _), cx in zip(cols, centers):
        box(ax, x, 2.34, w, 0.54, fc=WHITE, ec=INK, lw=1.0, zorder=3)
        ax.text(cx, 2.61, dir_lab, ha="center", va="center", fontsize=7.5, fontweight="bold", color=INK, linespacing=1.14, zorder=4)
        # Straight vertical binding line from View 1 child card -> physical dir
        ax.plot([cx, cx], [3.62, 2.88], color=GRAY, ls=":", lw=1.15, zorder=2)

    # =========================================================================
    # BAND 3 (BOTTOM): View 2 — Cross-Cutting Invariants & Dataflow (NAVY)
    # Cards on top, Navy banner on bottom -> straight uninterrupted arrows UP!
    # =========================================================================
    box(ax, 0.15, 0.66, 11.90, 1.26, fc=WHITE, ec=NAVY, lw=1.4)
    box(ax, 0.15, 0.66, 11.90, 0.42, fc=NAVY, ec=NAVY, lw=1.0, zorder=3)
    ax.text(6.10, 0.87, "视图 2：跨切面不变量与数据流视图（精准绑定关键文件，每卡 ≤60 行）", ha="center", va="center", fontsize=9.1, fontweight="bold", color=WHITE, zorder=4)

    # Card 1 under Col 0 (kv_offload)
    c1_x, c1_w = cols[0][0], cols[0][1]
    box(ax, c1_x, 1.18, c1_w, 0.64, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
    ax.text(c1_x + c1_w / 2, 1.60, "kv_offload_isolation\n_and_hash.md", ha="center", va="center", fontsize=7.4, fontweight="bold", color=NAVY, linespacing=1.12, zorder=4)
    ax.text(c1_x + c1_w / 2, 1.28, "零导入 + 哈希兼容", ha="center", va="center", fontsize=6.9, color=INK, zorder=4)
    arrow(ax, centers[0], 1.83, centers[0], 2.33, color=NAVY, lw=1.45)

    # Card 2 spanning Cols 1..4 (parser + reasoning + tool_parsers + structured_output)
    c2_x = cols[1][0]
    c2_w = (cols[4][0] + cols[4][1]) - c2_x
    box(ax, c2_x, 1.18, c2_w, 0.64, fc=SOFT_NAVY, ec=NAVY, lw=1.35, zorder=3)
    ax.text(c2_x + c2_w / 2, 1.60, "parser_to_structured_output.md（一张卡同时绑定 4 个目录）", ha="center", va="center", fontsize=8.3, fontweight="bold", color=NAVY, zorder=4)
    ax.text(c2_x + c2_w / 2, 1.31, "Qwen3Parser + make_adapters 4 处同步注册 → 自动填充 token_id_terminals", ha="center", va="center", fontsize=7.5, color=INK, zorder=4)
    for idx in (1, 2, 3, 4):
        arrow(ax, centers[idx], 1.83, centers[idx], 2.33, color=NAVY, lw=1.45)

    # Card 3 under Col 5 (envs.py)
    c3_x, c3_w = cols[5][0], cols[5][1]
    box(ax, c3_x, 1.18, c3_w, 0.64, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
    ax.text(c3_x + c3_w / 2, 1.60, "vllm_envs_compile\n_factors.md", ha="center", va="center", fontsize=7.4, fontweight="bold", color=NAVY, linespacing=1.12, zorder=4)
    ax.text(c3_x + c3_w / 2, 1.28, "编译缓存键排除契约", ha="center", va="center", fontsize=6.9, color=INK, zorder=4)
    arrow(ax, centers[5], 1.83, centers[5], 2.33, color=NAVY, lw=1.45)

    # Bottom takeaway strip: On-demand O(K) example
    box(ax, 0.15, 0.08, 11.90, 0.44, fc=SOFT_NAVY, ec=NAVY, lw=1.0)
    ax.text(
        6.10,
        0.30,
        "按需加载示例：修改 vllm/parser/seed_oss.py → 仅加载 root.md + parser_dir.md + parser_to_structured_output.md（3 卡，跳过其余 58 卡）",
        ha="center",
        va="center",
        fontsize=8.2,
        fontweight="bold",
        color=NAVY,
    )

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig_vllm_structure_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_vllm_structure_2color.png")


def make_bootstrap_example_2color() -> None:
    """Slide 6 visual: Concrete zero-token static bootstrap examples — raw repo evidence -> generated files."""
    fig, ax = plt.subplots(figsize=(12.2, 5.45), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 5.85)
    ax.axis("off")

    # =========================================================================
    # LEFT COLUMN: 4 Raw Repository Static Evidences (Real Examples)
    # =========================================================================
    ax.text(2.58, 5.62, "输入：仓内原始静态依据（纯 Python / AST，0 Token）", ha="center", va="center", fontsize=9.8, fontweight="bold", color=INK)

    evidences = [
        (
            4.38,
            1.02,
            "1. 目录结构（git ls-files）",
            "例（Prefect）：src/prefect/_internal/** (78 文件)\n"
            "              src/prefect/runner/** (26 文件)",
            False,
        ),
        (
            3.16,
            1.04,
            "2. AST 导入图（单向零导入边界）",
            "例（Pydantic-AI）：capabilities → agent 导入边 = 0\n"
            "  （而 agent 依赖 capabilities → 严禁反向导入）",
            False,
        ),
        (
            1.92,
            1.06,
            "3. 跨目录函数 AST 相似度（参数 + 字面量）",
            "例（Prefect）：_internal/engine.py::resolve_flow_hook_arguments\n"
            "  <-> runner/_workspace_runtime_bootstrap.py::_flow_hook_arguments (0.73)",
            True,
        ),
        (
            0.22,
            1.52,
            "4. CI 门禁测试反向索引 + pyproject.toml",
            "例（SGLang）：test_global_config_read_ratchet.py\n"
            "              test_pre_publish_readers.py / test_server_args_docs_coverage.py\n"
            "例（Pydantic-AI）：tests/test_history_append_only.py\n"
            "配置规则：pyproject.toml 含 filterwarnings = ['error']",
            True,
        ),
    ]

    for y, h, title, body, hi in evidences:
        ec = NAVY if hi else BORDER
        box(ax, 0.12, y, 4.92, h, fc=WHITE, ec=ec, lw=1.25 if hi else 1.0, zorder=2)
        box(ax, 0.12, y + h - 0.34, 4.92, 0.34, fc=SOFT_NAVY if hi else LIGHT_GRAY, ec=ec, lw=1.0, zorder=3)
        ax.text(0.24, y + h - 0.17, title, ha="left", va="center", fontsize=8.4, fontweight="bold", color=NAVY if hi else INK, zorder=4)
        ax.text(0.24, y + (h - 0.34) / 2, body, ha="left", va="center", fontsize=7.35, color=INK, linespacing=1.35, zorder=4)

    # =========================================================================
    # RIGHT COLUMN: Concrete Auto-Generated Files (.repolattice/)
    # =========================================================================
    ax.text(9.05, 5.62, "输出：自动生成的结构清单与卡片文件（1.5–4 秒，0 美元）", ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY)

    # Top Right Panel: Generated lattice.toml (actual schema output)
    box(ax, 5.82, 3.55, 6.46, 1.85, fc=WHITE, ec=INK, lw=1.15, zorder=2)
    box(ax, 5.82, 5.04, 6.46, 0.36, fc=LIGHT_GRAY, ec=INK, lw=1.0, zorder=3)
    ax.text(5.96, 5.22, "生成文件 A：.repolattice/lattice.toml（自动划分多视图结构）", ha="left", va="center", fontsize=8.4, fontweight="bold", color=INK, zorder=4)
    toml_txt = (
        '[[modules]]                       # View 1: subsystem (from #1)\n'
        'id = "sub_internal"  parent = "root"  view = "subsystem"\n'
        'globs = ["src/prefect/_internal/**"]  doc = "docs/sub_internal.md"\n\n'
        '[[modules]]                       # View 2: invariants (from #2-#4)\n'
        'id = "static_invariants"  view = "invariants"  sync_on_write = true\n'
        'globs = ["src/prefect/_internal/**", "src/prefect/runner/**"]\n'
        'doc = "docs/static_invariants.md"'
    )
    ax.text(5.96, 4.28, toml_txt, ha="left", va="center", fontsize=7.35, family="DejaVu Sans Mono", color=INK, linespacing=1.28, zorder=4)

    # Bottom Right Panel: Generated static_invariants.md (real verbatim lines from Exp 4!)
    box(ax, 5.82, 0.22, 6.46, 3.12, fc=WHITE, ec=NAVY, lw=1.45, zorder=2)
    box(ax, 5.82, 2.96, 6.46, 0.38, fc=NAVY, ec=NAVY, lw=1.0, zorder=3)
    ax.text(5.96, 3.15, "生成文件 B：.repolattice/docs/static_invariants.md（真实生成内容摘录）", ha="left", va="center", fontsize=8.4, fontweight="bold", color=WHITE, zorder=4)

    md_sections = [
        (2.58, "## Static Import Layering Boundaries",
         "pydantic_ai.capabilities has 0 top-level imports from pydantic_ai.agent — keep decoupled!"),
        (1.94, "## Cross-Directory Lockstep Functions (Keep in Sync!)",
         "src/prefect/_internal/engine.py::resolve_flow_hook_arguments\n"
         "<-> src/prefect/runner/_workspace_runtime_bootstrap.py::_flow_hook_arguments (sim=0.73)"),
        (0.92, "## Enforced CI Guardrail & Policy Test Files (Inspect & Run!)",
         "test_global_config_read_ratchet.py: Runtime config reads use namespace accessors.\n"
         "test_pre_publish_readers.py: Launch path runs before publish (no config bag).\n"
         "tests/test_history_append_only.py: Every capability keeps requests append-only.\n"
         "pyproject.toml treats warnings as errors (filterwarnings = ['error'])."),
    ]
    for sy, shdr, sbody in md_sections:
        ax.text(5.96, sy + 0.18, shdr, ha="left", va="center", fontsize=7.6, fontweight="bold", color=NAVY, zorder=4)
        ax.text(6.04, sy - (0.34 if sbody.count("\n") >= 3 else (0.16 if "\n" in sbody else 0.08)), sbody, ha="left", va="center", fontsize=7.15, color=INK, linespacing=1.30, zorder=4)

    # Clean connecting arrows from Left Evidences -> Right Generated Files
    arrow(ax, 5.06, 4.88, 5.79, 4.72, color=GRAY, lw=1.35)      # Dir -> lattice.toml
    arrow(ax, 5.06, 3.68, 5.79, 2.68, color=NAVY, lw=1.35)      # Import graph -> Layering
    arrow(ax, 5.06, 2.45, 5.79, 2.02, color=NAVY, lw=1.45)      # Lockstep -> Lockstep
    arrow(ax, 5.06, 0.98, 5.79, 0.98, color=NAVY, lw=1.55)      # CI tests -> Guardrails

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig_bootstrap_example_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_bootstrap_example_2color.png")


def make_setup_funnel_2color() -> None:
    """Slide 7 top visual: 4-step benchmark construction funnel."""
    fig, ax = plt.subplots(figsize=(12.0, 1.55), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 1.65)
    ax.axis("off")

    steps = [
        (0.10, 2.55, "1. 30天结构剧变初筛", "574 个高活跃仓库", False),
        (3.15, 2.55, "2. 前沿模型盲测审计", "20 仓库记忆漂移量化", False),
        (6.20, 2.75, "3. 终选 7 个百万行仓库", "18.43M LoC · 28,998 文件", True),
        (9.45, 2.65, "4. 双轨无提示评测", "20 金标任务 · 190 次试验", True),
    ]
    for x, w, title, sub, hi in steps:
        box(ax, x, 0.18, w, 1.28, fc=SOFT_NAVY if hi else LIGHT_GRAY, ec=NAVY if hi else BORDER, lw=1.3 if hi else 1.0)
        ax.text(x + w / 2, 1.04, title, ha="center", va="center", fontsize=9.4, fontweight="bold", color=NAVY if hi else INK)
        ax.text(x + w / 2, 0.54, sub, ha="center", va="center", fontsize=8.5, color=INK if hi else GRAY)

    arrow(ax, 2.68, 0.82, 3.12, 0.82, color=NAVY, lw=1.5)
    arrow(ax, 5.73, 0.82, 6.17, 0.82, color=NAVY, lw=1.5)
    arrow(ax, 8.98, 0.82, 9.42, 0.82, color=NAVY, lw=1.5)

    plt.tight_layout(pad=0.1)
    fig.savefig(OUT_DIR / "fig_setup_funnel_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_setup_funnel_2color.png")


def make_exp_pipeline_2color() -> None:
    """Slide 8 visual: Clean 2-color experimental dependency flowchart with concise results."""
    fig, ax = plt.subplots(figsize=(12.1, 5.25), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(-0.28, 5.55)
    ax.axis("off")

    def node(x, y, w, h, header, body, result="", highlight=False):
        ec = NAVY if highlight else INK
        lw = 1.5 if highlight else 1.0
        box(ax, x, y, w, h, fc=WHITE, ec=ec, lw=lw, zorder=2)
        hdr_h = 0.45
        box(ax, x, y + h - hdr_h, w, hdr_h, fc=NAVY if highlight else LIGHT_GRAY, ec=ec, lw=lw, zorder=3)
        ax.text(
            x + w / 2,
            y + h - hdr_h / 2,
            header,
            ha="center",
            va="center",
            fontsize=8.8,
            fontweight="bold",
            color=WHITE if highlight else INK,
            zorder=4,
        )
        if result:
            n_res_lines = result.count("\n") + 1
            res_h = 0.62 if n_res_lines <= 2 else 0.86
            ax.text(x + 0.14, y + res_h + (h - hdr_h - res_h) / 2, body, ha="left", va="center", fontsize=7.9, color=GRAY, linespacing=1.34, zorder=4)
            box(ax, x + 0.08, y + 0.07, w - 0.16, res_h - 0.05, fc=SOFT_NAVY if highlight else LIGHT_GRAY, ec="none", lw=0, zorder=3)
            ax.text(x + 0.14, y + res_h / 2 + 0.03, result, ha="left", va="center", fontsize=8.0, fontweight="bold", color=NAVY if highlight else INK, linespacing=1.28, zorder=4)
        else:
            ax.text(x + 0.14, y + (h - hdr_h) / 2, body, ha="left", va="center", fontsize=8.0, color=INK, linespacing=1.38, zorder=4)

    def dep_arrow(x1, y1, x2, y2, label="", lx=None, ly=None, rad=0.0):
        arrow(ax, x1, y1, x2, y2, color=NAVY, lw=1.4, rad=rad)
        if label:
            tx = (x1 + x2) / 2 if lx is None else lx
            ty = (y1 + y2) / 2 if ly is None else ly
            ax.text(
                tx,
                ty,
                label,
                ha="center",
                va="center",
                fontsize=7.5,
                color=NAVY,
                bbox={"boxstyle": "square,pad=0.14", "facecolor": WHITE, "edgecolor": "none", "alpha": 0.94},
                zorder=6,
            )

    # Column 1 (Left): Stage 1 & Stage 2
    node(
        0.12,
        3.48,
        2.78,
        1.90,
        "Stage 1 · 仓库筛选",
        "574 仓库 30天结构剧变初筛\n→ 20 仓库盲测漂移审计\n→ 终选 7 个百万行仓库\n   (18.43M LoC)",
        highlight=False,
    )
    node(
        0.12,
        0.42,
        2.78,
        2.22,
        "Stage 2 · 基准与基线",
        "20 个无提示多文件任务\n拆分：功能测试 / 架构不变量\n运行 Bare 裸模型基线",
        result="Bare 通过 15/20 (75%)\n暴露 5 道隐性缺陷难题",
        highlight=False,
    )
    dep_arrow(1.51, 3.48, 1.51, 2.67, label="7 仓库 + 陷阱清单", lx=1.51, ly=3.08)

    # Column 2 (Middle): Exp 1, Exp 4, Exp 2
    node(
        4.08,
        3.50,
        3.68,
        1.88,
        "Exp 1 · 约束谱系对比 (120 试验)",
        "20 任务 × 6 条件 (Bare / C1–C4 / 小单体7卡)\n对比单视图天花板与零 CLI 采纳",
        result="C3/C4 20/20 (100%, p=0.0236) | C1/C2 85–90%\n采纳率 100% · 输出 -10.6% · 缓存 -17.3%",
        highlight=True,
    )
    node(
        4.08,
        1.82,
        3.68,
        1.42,
        "Exp 4 · 冷启动成本对比 (10 试验)",
        "5 难题：零成本静态分析 vs 浅层 LLM 摘要",
        result="零 Token 静态恢复 60% (3/5)\n反超 DeepSeek 摘要 40% (2/5)",
        highlight=True,
    )
    node(
        4.08,
        0.20,
        3.68,
        1.38,
        "Exp 2 · 代码演进与写同步 (32 试验)",
        "多轮重构局部写同步 + 过期文档对照",
        result="仅改 1–2 卡 (24% vs 单体 100%)\n过期文档使任务耗时 +9.7%~+49.9%",
        highlight=False,
    )

    # Column 3 (Right): Exp 3
    node(
        8.76,
        2.55,
        3.32,
        2.55,
        "Exp 3 · 60 子系统扩展 (20 试验)",
        "动机：Exp 1 中 7 卡小单体未触上限\n真实 60 子系统 (120–155 KB)\n对比单体 AGENTS.md vs C3",
        result="单体撞上 ~24 KB 截断跌至 60%\n(4 难题 0/4) | C3 保持 100% (p=0.0433)\n仅读 3.6/60 卡 (6.0%) 且快 21.6s",
        highlight=True,
    )

    # Dependency edges
    dep_arrow(2.90, 2.08, 4.06, 4.38, label="20 金标任务", lx=3.36, ly=3.55, rad=-0.08)
    dep_arrow(2.90, 1.56, 4.06, 2.50, label="5 道难题", lx=3.48, ly=2.16)
    dep_arrow(2.90, 0.88, 4.06, 0.86, label="真实契约", lx=3.48, ly=0.66)
    dep_arrow(7.76, 4.44, 8.74, 4.18, label="小单体未触上限\n+ 10 代表任务", lx=8.25, ly=4.72)
    dep_arrow(7.76, 2.52, 8.74, 3.16, label="静态提取\n60 子系统", lx=8.26, ly=2.60)

    ax.text(
        12.08,
        -0.12,
        "注：有向边 A → B 表示实验 B 依赖实验 A 产出的数据或发现；累计 190 次受控试验（含 Exp 3 初探 8 次）。",
        ha="right",
        va="center",
        fontsize=7.6,
        color=GRAY,
    )

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig_exp_pipeline_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_exp_pipeline_2color.png")


if __name__ == "__main__":
    make_problem_2color()
    make_prior_problems_2color()
    make_topology_2color()
    make_vllm_structure_2color()
    make_bootstrap_example_2color()
    make_setup_funnel_2color()
    make_exp_pipeline_2color()
    print("All 7 minimalist 2-color diagrams generated successfully.")
