#!/usr/bin/env python3
"""Generate 3 crisp, Keynote-grade schematic diagrams for the RepoLattice presentation deck."""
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

OUT_DIR = Path(__file__).resolve().parent.parent / "figures" / "slides"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#16324F"
TEAL = "#1F8A70"
DARK_TEAL = "#135E4C"
LIGHT_TEAL = "#E6F4F0"
CORAL = "#D9534F"
LIGHT_CORAL = "#FDECEC"
AMBER = "#E09F3E"
LIGHT_AMBER = "#FEF6E6"
SLATE = "#52606D"
LIGHT_GRAY = "#F1F5F9"
BORDER = "#CBD5E1"
BG = "#F8F9FA"


def rounded_box(ax, x, y, w, h, fc, ec, lw=1.2, r=0.12, alpha=1.0, zorder=2):
    patch = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.02,rounding_size={r}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        alpha=alpha,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def make_mono_vs_lattice() -> None:
    """Slide 3 visual: Monolithic AGENTS.md truncation cliff vs. RepoLattice O(K) pointer lookup."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.1), facecolor=BG)
    for ax in (ax1, ax2):
        ax.set_facecolor(BG)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 7.2)
        ax.axis("off")

    # Left: Monolithic AGENTS.md
    ax1.text(5.0, 6.85, "单体根文档 AGENTS.md（60 子系统，120–155 KB）", ha="center", va="top", fontsize=11.5, fontweight="bold", color=CORAL)
    # Big tall document block
    rounded_box(ax1, 0.5, 0.6, 4.3, 5.7, "white", CORAL, lw=1.5, r=0.16)
    # Visible top 20% (~24 KB)
    rounded_box(ax1, 0.72, 4.85, 3.86, 1.25, LIGHT_TEAL, TEAL, lw=1.0, r=0.10, zorder=3)
    ax1.text(2.65, 5.65, "前 ~24 KB（约 15–20% 模块）", ha="center", va="center", fontsize=8.8, fontweight="bold", color=DARK_TEAL, zorder=4)
    ax1.text(2.65, 5.18, "进入首轮上下文窗口", ha="center", va="center", fontsize=8.0, color=SLATE, zorder=4)

    # Truncation line
    ax1.plot([0.35, 5.05], [4.62, 4.62], color=CORAL, linestyle="--", linewidth=1.8, zorder=5)
    ax1.text(2.65, 4.35, "── ~24 KB 平台根指令上限（静默截断）──", ha="center", va="center", fontsize=8.0, fontweight="bold", color=CORAL, zorder=5)

    # Truncated bottom 80%
    rounded_box(ax1, 0.72, 0.85, 3.86, 3.22, LIGHT_CORAL, CORAL, lw=1.0, r=0.10, zorder=3)
    for idx, lbl in enumerate(["子系统 #12  Marimo 层级边界  [丢失]", "子系统 #33  Pydantic-AI 缓存契约 [丢失]", "子系统 #34  SGLang CI 文档门禁 [丢失]", "子系统 #52  Prefect 同步副本  [丢失]"]):
        yy = 3.55 - idx * 0.74
        rounded_box(ax1, 0.92, yy - 0.25, 3.46, 0.52, "white", "#F2B8B5", lw=0.8, r=0.08, zorder=4)
        ax1.text(2.65, yy, lbl, ha="center", va="center", fontsize=7.6, color="#9B2C2C", zorder=5)

    # Right side consequences of monolithic
    for idx, (title, desc) in enumerate(
        [
            ("1. 静默截断悬崖", "超过 24 KB 的尾部规则\n直接从上下文中消失"),
            ("2. O(N) 上下文污染", "首轮硬塞全部无关模块\n推高 Token 与注意力分散"),
            ("3. 100% 写冲突", "任意模块改动都争抢\n同一个根文件，极易腐化"),
        ]
    ):
        yy = 5.35 - idx * 1.95
        rounded_box(ax1, 5.35, yy - 0.72, 4.35, 1.52, "white", BORDER, lw=1.0, r=0.14)
        ax1.text(5.65, yy + 0.32, title, ha="left", va="center", fontsize=9.2, fontweight="bold", color=CORAL)
        ax1.text(5.65, yy - 0.24, desc, ha="left", va="center", fontsize=8.1, color=SLATE, linespacing=1.35)

    # Right: RepoLattice
    ax2.text(5.0, 6.85, "RepoLattice 多视图层级按需指针（60 子系统，恒定 O(K)）", ha="center", va="top", fontsize=11.5, fontweight="bold", color=DARK_TEAL)
    # Grid of 60 small tiles (6x5 = 30 representative compact tiles with 3 highlighted)
    rounded_box(ax2, 0.5, 2.25, 4.5, 4.05, "white", TEAL, lw=1.4, r=0.16)
    ax2.text(2.75, 5.95, ".repolattice/docs/ 磁盘卡片库（每卡 ≤60 行）", ha="center", va="center", fontsize=8.3, fontweight="bold", color=NAVY, zorder=4)
    active = {(1, 2), (2, 4), (3, 1)}
    for r in range(5):
        for c in range(6):
            tx = 0.76 + c * 0.67
            ty = 5.08 - r * 0.64
            is_act = (r, c) in active
            rounded_box(ax2, tx, ty, 0.54, 0.46, TEAL if is_act else LIGHT_GRAY, DARK_TEAL if is_act else BORDER, lw=1.0 if is_act else 0.6, r=0.06, zorder=4)
    ax2.text(2.75, 2.52, "高亮 = 当前任务实际读取的 3–4 张卡片（仅 6.0%）", ha="center", va="center", fontsize=7.6, fontweight="bold", color=DARK_TEAL, zorder=4)

    # Agent box at bottom left
    rounded_box(ax2, 0.5, 0.6, 4.5, 1.15, NAVY, NAVY, lw=1.0, r=0.14, zorder=3)
    ax2.text(2.75, 1.32, "Coding Agent 读取任意源码文件 f", ha="center", va="center", fontsize=8.8, fontweight="bold", color="white", zorder=4)
    ax2.text(2.75, 0.88, "Hook 仅注入未读卡片路径指针，不硬塞正文", ha="center", va="center", fontsize=7.7, color="#CBD5E1", zorder=4)
    ax2.annotate("", xy=(2.75, 2.22), xytext=(2.75, 1.78), arrowprops={"arrowstyle": "<->", "color": TEAL, "lw": 1.8})

    # Right side advantages
    for idx, (title, desc) in enumerate(
        [
            ("1. 位置无关 · 100% 无损", "无论模块排在第 8 还是第 52，\n按作用域精确召回，零截断"),
            ("2. 严格 O(K) 恒定上下文", "7 模块读 3.55 张，60 模块读\n3.60 张，几乎不随仓库膨胀"),
            ("3. 局部写同步（24% 半径）", "修改源码仅提示核查 1–2 张\n关联卡片，彻底消除单点冲突"),
        ]
    ):
        yy = 5.35 - idx * 1.95
        rounded_box(ax2, 5.35, yy - 0.72, 4.35, 1.52, "white", "#B8DDD3", lw=1.0, r=0.14)
        ax2.text(5.65, yy + 0.32, title, ha="left", va="center", fontsize=9.2, fontweight="bold", color=DARK_TEAL)
        ax2.text(5.65, yy - 0.24, desc, ha="left", va="center", fontsize=8.1, color=SLATE, linespacing=1.35)

    plt.tight_layout(pad=0.6)
    fig.savefig(OUT_DIR / "slide_fig_mono_vs_lattice.png", dpi=260, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print("Saved slide_fig_mono_vs_lattice.png")


def make_topology() -> None:
    """Slide 4 visual: C1, C2, C3, C4 constraint spectrum showing cross-cutting invariant coverage."""
    fig, axes = plt.subplots(1, 4, figsize=(12.0, 3.35), facecolor=BG)
    specs = [
        ("C1  物理目录树", "单视图 · 严格对齐目录", CORAL, "× 跨目录不变量无法归属"),
        ("C2  语义单树", "单视图 · 块内不相交", AMBER, "× 仍受单划分天花板限制"),
        ("C3  多视图 AND-OR", "多正交视图（子系统 + 不变量）", TEAL, "√ 独立跨切面视图精准覆盖"),
        ("C4  受限重叠 DAG", "允许受控重叠 · 无强制根卡", DARK_TEAL, "√ 灵活覆盖且零根卡冗余"),
    ]

    for idx, (ax, (title, sub, col, verdict)) in enumerate(zip(axes, specs)):
        ax.set_facecolor(BG)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 8.2)
        ax.axis("off")

        rounded_box(ax, 0.25, 0.25, 9.5, 7.7, "white", col, lw=1.4, r=0.22)
        ax.text(5.0, 7.45, title, ha="center", va="center", fontsize=10.2, fontweight="bold", color=col)
        ax.text(5.0, 6.82, sub, ha="center", va="center", fontsize=7.6, color=SLATE)

        # Draw 2 physical folders / file clusters at bottom: Dir A (files 1,2) and Dir B (files 3,4)
        # Star files (file 2 in Dir A and file 3 in Dir B) share a cross-cutting invariant!
        rounded_box(ax, 0.85, 2.0, 3.7, 2.35, LIGHT_GRAY, BORDER, lw=0.9, r=0.14, zorder=2)
        rounded_box(ax, 5.45, 2.0, 3.7, 2.35, LIGHT_GRAY, BORDER, lw=0.9, r=0.14, zorder=2)
        ax.text(2.7, 4.02, "子系统 A", ha="center", va="center", fontsize=7.8, fontweight="bold", color=NAVY, zorder=3)
        ax.text(7.3, 4.02, "子系统 B", ha="center", va="center", fontsize=7.8, fontweight="bold", color=NAVY, zorder=3)

        # 4 files
        fpos = [(1.75, 2.85, False), (3.65, 2.85, True), (6.35, 2.85, True), (8.25, 2.85, False)]
        for fx, fy, is_inv in fpos:
            fc = CORAL if (is_inv and idx < 2) else (TEAL if is_inv else "#94A3B8")
            ax.scatter(fx, fy, s=115, color=fc, marker="*" if is_inv else "o", zorder=5)

        if idx == 0:
            # C1: Root -> A, B (disjoint dir tree); red dashed tension line between the 2 stars
            rounded_box(ax, 3.5, 5.3, 3.0, 0.72, "#F1F5F9", SLATE, lw=0.9, r=0.12, zorder=3)
            ax.text(5.0, 5.66, "根总览", ha="center", va="center", fontsize=7.8, color=SLATE, zorder=4)
            ax.plot([4.4, 2.7], [5.3, 4.38], color=SLATE, lw=1.1, zorder=2)
            ax.plot([5.6, 7.3], [5.3, 4.38], color=SLATE, lw=1.1, zorder=2)
            ax.plot([3.65, 6.35], [2.85, 2.85], color=CORAL, ls="--", lw=1.6, zorder=4)
        elif idx == 1:
            # C2: Root -> semantic groups still disjoint
            rounded_box(ax, 3.5, 5.3, 3.0, 0.72, "#F1F5F9", SLATE, lw=0.9, r=0.12, zorder=3)
            ax.text(5.0, 5.66, "根总览", ha="center", va="center", fontsize=7.8, color=SLATE, zorder=4)
            ax.plot([4.4, 2.7], [5.3, 4.38], color=SLATE, lw=1.1, zorder=2)
            ax.plot([5.6, 7.3], [5.3, 4.38], color=SLATE, lw=1.1, zorder=2)
            # Disjoint barrier wall
            ax.plot([5.0, 5.0], [1.9, 4.5], color=AMBER, ls=":", lw=1.6, zorder=4)
            ax.plot([3.65, 6.35], [2.85, 2.85], color=CORAL, ls="--", lw=1.6, zorder=4)
        elif idx == 2:
            # C3: Two orthogonal views: Subsystem view + Invariant view wrapping both stars!
            rounded_box(ax, 1.0, 5.3, 3.2, 0.72, LIGHT_GRAY, NAVY, lw=0.9, r=0.12, zorder=3)
            ax.text(2.6, 5.66, "视图1：子系统", ha="center", va="center", fontsize=7.5, color=NAVY, zorder=4)
            rounded_box(ax, 5.1, 5.3, 4.0, 0.72, LIGHT_TEAL, TEAL, lw=1.2, r=0.12, zorder=3)
            ax.text(7.1, 5.66, "视图2：跨切面不变量", ha="center", va="center", fontsize=7.5, fontweight="bold", color=DARK_TEAL, zorder=4)
            # Highlight capsule around the two star files
            rounded_box(ax, 3.05, 2.35, 3.9, 1.0, LIGHT_TEAL, TEAL, lw=1.3, r=0.22, alpha=0.65, zorder=3)
            ax.annotate("", xy=(5.0, 3.38), xytext=(7.1, 5.28), arrowprops={"arrowstyle": "->", "color": TEAL, "lw": 1.3})
        else:
            # C4: Flexible overlapping capsules without root card
            rounded_box(ax, 3.05, 2.35, 3.9, 1.0, LIGHT_TEAL, DARK_TEAL, lw=1.4, r=0.22, alpha=0.65, zorder=3)
            rounded_box(ax, 2.2, 5.25, 5.6, 0.78, LIGHT_TEAL, DARK_TEAL, lw=1.2, r=0.14, zorder=3)
            ax.text(5.0, 5.64, "局部重叠契约卡（无根卡负担）", ha="center", va="center", fontsize=7.6, fontweight="bold", color=DARK_TEAL, zorder=4)
            ax.annotate("", xy=(5.0, 3.38), xytext=(5.0, 5.22), arrowprops={"arrowstyle": "->", "color": DARK_TEAL, "lw": 1.4})

        # Bottom verdict badge
        v_bg = LIGHT_TEAL if idx >= 2 else (LIGHT_CORAL if idx == 0 else LIGHT_AMBER)
        rounded_box(ax, 0.65, 0.58, 8.7, 0.86, v_bg, col, lw=0.8, r=0.12, zorder=3)
        ax.text(5.0, 1.01, verdict, ha="center", va="center", fontsize=7.9, fontweight="bold", color=col, zorder=4)

    plt.tight_layout(pad=0.4)
    fig.savefig(OUT_DIR / "slide_fig_topology.png", dpi=260, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print("Saved slide_fig_topology.png")


def make_lifecycle() -> None:
    """Slide 5 visual: 3-stage Zero-CLI lifecycle + Zero-Token Static Bootstrap pipeline."""
    fig, ax = plt.subplots(figsize=(11.8, 3.15), facecolor=BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 3.4)
    ax.axis("off")

    stages = [
        (
            0.2,
            "① 零 Token 静态冷启动（Day 1）",
            NAVY,
            "#EDF2F7",
            "纯 Python 静态分析（$0 · 数秒）",
            "1. 反向索引 CI 门禁测试 → 生产模块\n2. 挖掘零边导入层级隔离边界\n3. AST 指纹发现跨目录同步副本",
        ),
        (
            4.25,
            "② 读时按需指针注入（零 CLI）",
            TEAL,
            LIGHT_TEAL,
            "拦截读文件 / 搜代码事件",
            "1. 仅注入未读卡片路径，绝不硬塞正文\n2. 按「具体叶卡/不变量 → 上级总览」排序\n3. 会话内自动去重，Agent 100% 采纳",
        ),
        (
            8.3,
            "③ 写时与提交时局部同步",
            DARK_TEAL,
            LIGHT_TEAL,
            "会话结束 + Git pre-commit 双重把关",
            "1. 仅校验本次修改触及的 1–2 张卡片\n2. 宽泛根总览卡豁免写检查，避免误扰\n3. 随日常开发渐进沉淀深层语义契约",
        ),
    ]

    for x0, title, col, soft, sub, body in stages:
        rounded_box(ax, x0, 0.25, 3.5, 2.9, "white", col, lw=1.5, r=0.16, zorder=2)
        rounded_box(ax, x0 + 0.14, 2.48, 3.22, 0.54, col, col, lw=0.8, r=0.10, zorder=3)
        ax.text(x0 + 1.75, 2.75, title, ha="center", va="center", fontsize=9.0, fontweight="bold", color="white", zorder=4)
        rounded_box(ax, x0 + 0.14, 1.88, 3.22, 0.44, soft, "none", lw=0, r=0.08, zorder=3)
        ax.text(x0 + 1.75, 2.10, sub, ha="center", va="center", fontsize=8.0, fontweight="bold", color=col, zorder=4)
        ax.text(x0 + 0.24, 1.05, body, ha="left", va="center", fontsize=8.0, color="#1F2933", linespacing=1.55, zorder=4)

    # Arrows between stages
    for x_arr in [3.78, 7.83]:
        ax.annotate("", xy=(x_arr + 0.42, 1.7), xytext=(x_arr - 0.02, 1.7), arrowprops={"arrowstyle": "->,head_width=0.35,head_length=0.35", "color": TEAL, "lw": 2.2})

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "slide_fig_lifecycle.png", dpi=260, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print("Saved slide_fig_lifecycle.png")


if __name__ == "__main__":
    make_mono_vs_lattice()
    make_topology()
    make_lifecycle()
    print("All 3 custom slide diagrams generated successfully.")
