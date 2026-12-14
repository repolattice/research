#!/usr/bin/env python3
"""Generate clean, minimalist 2-color (Black + Academic Navy on White) diagrams for the presentation."""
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

INK = "#1A1A1A"
GRAY = "#555555"
LIGHT_GRAY = "#F4F6F8"
BORDER = "#B8C2CC"
NAVY = "#1B365D"
SOFT_NAVY = "#EBF0F6"
WHITE = "#FFFFFF"


def box(ax, x, y, w, h, fc=WHITE, ec=INK, lw=1.0, ls="-", zorder=2):
    p = mpatches.Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=zorder)
    ax.add_patch(p)
    return p


def make_topology_2color() -> None:
    """Minimalist 2-color C1-C4 topology comparison on pure white."""
    fig, axes = plt.subplots(1, 4, figsize=(11.8, 2.75), facecolor=WHITE)
    titles = [
        ("C1 物理目录树", "单视图 · 对齐目录", False),
        ("C2 语义单树", "单视图 · 块内不相交", False),
        ("C3 多视图 (AND-OR)", "子系统视图 + 不变量视图", True),
        ("C4 受限重叠 DAG", "允许受控重叠 · 无强制根卡", True),
    ]
    for idx, (ax, (title, sub, ok)) in enumerate(zip(axes, titles)):
        ax.set_facecolor(WHITE)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 7.6)
        ax.axis("off")

        ec_outer = NAVY if ok else BORDER
        lw_outer = 1.4 if ok else 0.9
        box(ax, 0.2, 0.2, 9.6, 7.2, fc=WHITE, ec=ec_outer, lw=lw_outer)
        ax.text(5.0, 6.9, title, ha="center", va="center", fontsize=9.8, fontweight="bold", color=NAVY if ok else INK)
        ax.text(5.0, 6.25, sub, ha="center", va="center", fontsize=7.6, color=GRAY)

        # Two physical folders A, B
        box(ax, 0.8, 1.85, 3.7, 2.15, fc=LIGHT_GRAY, ec=BORDER, lw=0.9, zorder=2)
        box(ax, 5.5, 1.85, 3.7, 2.15, fc=LIGHT_GRAY, ec=BORDER, lw=0.9, zorder=2)
        ax.text(2.65, 3.68, "目录 A", ha="center", va="center", fontsize=7.6, color=GRAY, zorder=3)
        ax.text(7.35, 3.68, "目录 B", ha="center", va="center", fontsize=7.6, color=GRAY, zorder=3)

        # 4 files: inner 2 (triangles/squares) share a cross-directory invariant
        pts = [(1.7, 2.65, False), (3.6, 2.65, True), (6.4, 2.65, True), (8.3, 2.65, False)]
        for fx, fy, inv in pts:
            ax.scatter(
                fx,
                fy,
                s=85 if inv else 55,
                color=NAVY if (inv and ok) else (INK if inv else "#9AA5B1"),
                marker="^" if inv else "o",
                zorder=5,
            )

        if idx in (0, 1):
            box(ax, 3.6, 4.85, 2.8, 0.72, fc=LIGHT_GRAY, ec=GRAY, lw=0.9, zorder=3)
            ax.text(5.0, 5.21, "根总览", ha="center", va="center", fontsize=7.6, color=INK, zorder=4)
            ax.plot([4.4, 2.65], [4.85, 4.0], color=GRAY, lw=1.0, zorder=2)
            ax.plot([5.6, 7.35], [4.85, 4.0], color=GRAY, lw=1.0, zorder=2)
            if idx == 1:
                ax.plot([5.0, 5.0], [1.75, 4.15], color=GRAY, ls=":", lw=1.3, zorder=4)
            ax.plot([3.6, 6.4], [2.65, 2.65], color=INK, ls="--", lw=1.2, zorder=4)
            foot = "× 跨目录不变量无法归入叶卡" if idx == 0 else "× 单划分天花板依然存在"
            ax.text(5.0, 0.92, foot, ha="center", va="center", fontsize=7.6, color=GRAY)
        elif idx == 2:
            box(ax, 0.85, 4.85, 3.4, 0.72, fc=LIGHT_GRAY, ec=GRAY, lw=0.9, zorder=3)
            ax.text(2.55, 5.21, "视图1: 子系统", ha="center", va="center", fontsize=7.4, color=INK, zorder=4)
            box(ax, 4.85, 4.85, 4.3, 0.72, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
            ax.text(7.0, 5.21, "视图2: 跨切面不变量", ha="center", va="center", fontsize=7.4, fontweight="bold", color=NAVY, zorder=4)
            box(ax, 3.0, 2.15, 4.0, 1.0, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
            ax.annotate("", xy=(5.0, 3.18), xytext=(7.0, 4.82), arrowprops={"arrowstyle": "->", "color": NAVY, "lw": 1.2})
            ax.text(5.0, 0.92, "√ 独立视图绑定跨目录文件", ha="center", va="center", fontsize=7.6, fontweight="bold", color=NAVY)
        else:
            box(ax, 2.0, 4.85, 6.0, 0.72, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
            ax.text(5.0, 5.21, "受限重叠契约卡（无强制根卡）", ha="center", va="center", fontsize=7.4, fontweight="bold", color=NAVY, zorder=4)
            box(ax, 3.0, 2.15, 4.0, 1.0, fc=SOFT_NAVY, ec=NAVY, lw=1.2, zorder=3)
            ax.annotate("", xy=(5.0, 3.18), xytext=(5.0, 4.82), arrowprops={"arrowstyle": "->", "color": NAVY, "lw": 1.2})
            ax.text(5.0, 0.92, "√ 灵活覆盖且零根卡冗余", ha="center", va="center", fontsize=7.6, fontweight="bold", color=NAVY)

    plt.tight_layout(pad=0.3)
    fig.savefig(OUT_DIR / "fig_topology_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_topology_2color.png")


def make_exp_pipeline_2color() -> None:
    """Clean 2-color (Black + Academic Navy) experimental dependency flowchart with concise results."""
    fig, ax = plt.subplots(figsize=(12.0, 4.85), facecolor=WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(-0.30, 5.4)
    ax.axis("off")

    def node(x, y, w, h, header, body, result="", highlight=False):
        ec = NAVY if highlight else INK
        lw = 1.5 if highlight else 1.0
        box(ax, x, y, w, h, fc=WHITE, ec=ec, lw=lw, zorder=2)
        hdr_h = 0.44
        box(ax, x, y + h - hdr_h, w, hdr_h, fc=NAVY if highlight else LIGHT_GRAY, ec=ec, lw=lw, zorder=3)
        ax.text(
            x + w / 2,
            y + h - hdr_h / 2,
            header,
            ha="center",
            va="center",
            fontsize=8.6,
            fontweight="bold",
            color=WHITE if highlight else INK,
            zorder=4,
        )
        if result:
            # Body top, result bottom strip
            n_res_lines = result.count("\n") + 1
            res_h = 0.56 if n_res_lines <= 2 else 0.78
            ax.text(x + 0.14, y + res_h + (h - hdr_h - res_h) / 2, body, ha="left", va="center", fontsize=7.6, color=GRAY, linespacing=1.32, zorder=4)
            box(ax, x + 0.08, y + 0.07, w - 0.16, res_h - 0.05, fc=SOFT_NAVY if highlight else LIGHT_GRAY, ec="none", lw=0, zorder=3)
            ax.text(x + 0.14, y + res_h / 2 + 0.03, result, ha="left", va="center", fontsize=7.7, fontweight="bold", color=NAVY if highlight else INK, linespacing=1.25, zorder=4)
        else:
            ax.text(x + 0.14, y + (h - hdr_h) / 2, body, ha="left", va="center", fontsize=7.7, color=INK, linespacing=1.36, zorder=4)

    def arrow(x1, y1, x2, y2, label="", lx=None, ly=None, rad=0.0):
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops={
                "arrowstyle": "->,head_width=0.28,head_length=0.28",
                "color": NAVY,
                "lw": 1.35,
                "connectionstyle": f"arc3,rad={rad}",
            },
            zorder=5,
        )
        if label:
            tx = (x1 + x2) / 2 if lx is None else lx
            ty = (y1 + y2) / 2 if ly is None else ly
            ax.text(
                tx,
                ty,
                label,
                ha="center",
                va="center",
                fontsize=7.2,
                color=NAVY,
                bbox={"boxstyle": "square,pad=0.14", "facecolor": WHITE, "edgecolor": "none", "alpha": 0.92},
                zorder=6,
            )

    # Column 1 (Left): Stage 1 & Stage 2
    node(
        0.15,
        3.35,
        2.75,
        1.85,
        "Stage 1 · 仓库筛选与审计",
        "574 仓库 30天结构剧变初筛\n→ 20 仓库盲测记忆漂移审计\n→ 终选 7 个百万行级仓库\n   (18.43M LoC, 28,998 文件)",
        highlight=False,
    )
    node(
        0.15,
        0.45,
        2.75,
        2.10,
        "Stage 2 · 基准构造与基线",
        "构造 20 个无提示多文件任务\n拆分「功能测试 / 架构不变量」\n运行 Bare 裸模型基线审计",
        result="产出: 20 金标任务 + 5 道裸模型\n隐性缺陷难题 (Bare 15/20 = 75%)",
        highlight=False,
    )
    arrow(1.52, 3.35, 1.52, 2.58, label="7 仓库 + 陷阱清单", lx=1.52, ly=2.96)

    # Column 2 (Middle): Exp 1 (top), Exp 4 (middle), Exp 2 (bottom)
    node(
        4.10,
        3.40,
        3.65,
        1.80,
        "Exp 1 · 约束谱系对比 (120 试验)",
        "20 任务 × 6 条件 (Bare / C1–C4 / 小单体7卡)\n验证单视图天花板与零 CLI 采纳率",
        result="C3/C4 20/20 (100%, p=0.0236) | C1/C2 85–90% n.s.\n输出 -10.6%(p=0.033) · 缓存 -17.3% · C4 超时减半",
        highlight=True,
    )
    node(
        4.10,
        1.78,
        3.65,
        1.35,
        "Exp 4 · 冷启动成本对比 (10 试验)",
        "在 5 道难题上对比 零成本静态分析 vs 0.001美元 LLM摘要",
        result="零 Token 静态恢复 60% (3/5)\n反超浅层 DeepSeek 摘要 40% (2/5)",
        highlight=True,
    )
    node(
        4.10,
        0.22,
        3.65,
        1.30,
        "Exp 2 · 代码演进与写同步 (32 试验)",
        "多轮契约重构写同步 + 过期文档下游对照",
        result="仅改 1–2 卡 (24.0% vs 单体 100%)\n过期文档带来 +9.7%~+49.9% 延迟惩罚",
        highlight=False,
    )

    # Column 3 (Right): Exp 3 (Full-scale scaling, depends on Exp 1 finding!)
    node(
        8.75,
        2.55,
        3.30,
        2.35,
        "Exp 3 · 60 子系统扩展 (20 试验)",
        "动机：Exp 1 中 7 卡小单体未触上限\n真实 60 静态子系统 (120–155 KB)\n按真实字母序排列对比单体 vs C3",
        result="单体撞上 ~24 KB 截断线跌至 60%\n(4 难题 0/4) | C3 保持 100% (p=0.0433)\n仅读 3.6/60 卡 (6.0%) 且快 21.6s",
        highlight=True,
    )

    # Data-dependency edges from Stage 2 -> Exp 1, Exp 4, Exp 2
    arrow(2.90, 2.05, 4.08, 4.25, label="20 道金标任务", lx=3.35, ly=3.45, rad=-0.08)
    arrow(2.90, 1.55, 4.08, 2.45, label="5 道 Bare 难题", lx=3.50, ly=2.12)
    arrow(2.90, 0.90, 4.08, 0.85, label="真实仓库契约", lx=3.50, ly=0.65)

    # Edge from Exp 1 -> Exp 3 (Exp 1's 7-card small monolithic result motivates Exp 3 scaling!)
    arrow(7.75, 4.30, 8.73, 4.05, label="小单体未触上限\n+ 10 代表任务", lx=8.24, ly=4.55)
    # Also subtle edge from Exp 4 static extractor -> Exp 3 60-subsystem corpus
    arrow(7.75, 2.45, 8.73, 3.10, label="静态提取\n60 子系统", lx=8.26, ly=2.55)

    # Bottom note cleanly below boxes
    ax.text(
        12.05,
        -0.10,
        "注：有向边 A → B 表示实验 B 依赖实验 A 产出的数据、任务集或问题发现；总计 190 次受控实验（含 Exp 3 初探 8 次）。",
        ha="right",
        va="center",
        fontsize=7.3,
        color=GRAY,
    )

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "fig_exp_pipeline_2color.png", dpi=260, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print("Saved fig_exp_pipeline_2color.png")


if __name__ == "__main__":
    make_topology_2color()
    make_exp_pipeline_2color()
    print("All 2 minimalist 2-color diagrams generated successfully.")
