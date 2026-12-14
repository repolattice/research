#!/usr/bin/env python3
"""Build a Keynote-grade 11-slide 16:9 presentation deck for RepoLattice."""
from __future__ import annotations

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = REPO_ROOT / "figures"
SLIDE_FIG_DIR = FIG_DIR / "slides"
OUT_PPTX = REPO_ROOT / "presentation" / "repolattice-presentation.pptx"
OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)

# Unified color palette (aligned with paper_fig1..3 & slide_fig_*)
C_DARK_BG = RGBColor(0x0F, 0x29, 0x37)
C_LIGHT_BG = RGBColor(0xF8, 0xF9, 0xFA)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_NAVY = RGBColor(0x16, 0x32, 0x4F)
C_TEAL = RGBColor(0x1F, 0x8A, 0x70)
C_DARK_TEAL = RGBColor(0x13, 0x5E, 0x4C)
C_LIGHT_TEAL = RGBColor(0xE6, 0xF4, 0xF0)
C_CORAL = RGBColor(0xD9, 0x53, 0x4F)
C_LIGHT_CORAL = RGBColor(0xFD, 0xEC, 0xEC)
C_AMBER = RGBColor(0xD9, 0x8A, 0x2B)
C_LIGHT_AMBER = RGBColor(0xFE, 0xF6, 0xE6)
C_INK = RGBColor(0x1F, 0x29, 0x33)
C_SLATE = RGBColor(0x52, 0x60, 0x6D)
C_MUTED = RGBColor(0x82, 0x91, 0xA0)
C_BORDER = RGBColor(0xD8, 0xE1, 0xE8)
C_SOFT_BLUE = RGBColor(0xED, 0xF2, 0xF7)

FONT_CN = "Noto Sans CJK SC"
SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 11


def set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fc: RGBColor | None = None, ec: RGBColor | None = None, lw=1.0, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        shp.adjustments[0] = 0.06
    if fc is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fc
    else:
        shp.fill.background()
    if ec is not None:
        shp.line.color.rgb = ec
        shp.line.width = Pt(lw)
    else:
        shp.line.fill.background()
    return shp


def add_text(
    slide,
    x,
    y,
    w,
    h,
    text: str,
    size=14,
    color=C_INK,
    bold=False,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    line_spacing=1.22,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.name = FONT_CN
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return tb


def add_bullets(slide, x, y, w, h, items: list[tuple[str, str]], size=13, title_color=C_NAVY, body_color=C_INK, gap=6):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = 1.24
        r0 = p.add_run()
        r0.text = "▪  "
        r0.font.name = FONT_CN
        r0.font.size = Pt(size)
        r0.font.bold = True
        r0.font.color.rgb = C_TEAL
        if lead:
            r1 = p.add_run()
            r1.text = lead
            r1.font.name = FONT_CN
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = title_color
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_CN
        r2.font.size = Pt(size)
        r2.font.bold = False
        r2.font.color.rgb = body_color
    return tb


def add_picture_fit(slide, img_path: Path, x, y, max_w, max_h, center=True):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    if max_w / max_h > ratio:
        h = max_h
        w = h * ratio
    else:
        w = max_w
        h = w / ratio
    px = x + (max_w - w) / 2 if center else x
    py = y + (max_h - h) / 2 if center else y
    return slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(w), height=Inches(h))


def add_chrome(slide, slide_num: int, eyebrow: str, title: str, notes: str) -> None:
    set_bg(slide, C_LIGHT_BG)
    # Top thin teal accent bar
    add_rect(slide, 0.0, 0.0, SLIDE_W, 0.08, fc=C_TEAL)
    # Eyebrow badge
    add_text(slide, 0.55, 0.22, 6.5, 0.30, eyebrow.upper(), size=10.5, color=C_TEAL, bold=True)
    # Action title
    add_text(slide, 0.55, 0.48, 12.23, 0.62, title, size=21.5, color=C_NAVY, bold=True, line_spacing=1.12)
    # Subtle divider line
    add_rect(slide, 0.55, 1.15, 12.23, 0.018, fc=C_BORDER)
    # Footer & progress bar
    prog_w = SLIDE_W * (slide_num / TOTAL_SLIDES)
    add_rect(slide, 0.0, SLIDE_H - 0.06, SLIDE_W, 0.06, fc=C_BORDER)
    add_rect(slide, 0.0, SLIDE_H - 0.06, prog_w, 0.06, fc=C_TEAL)
    add_text(slide, 0.55, 7.12, 8.0, 0.28, "RepoLattice  |  多视图层级模块文档缓解 AI Coding 仓库诱发幻觉", size=9.5, color=C_MUTED)
    add_text(slide, 11.4, 7.12, 1.38, 0.28, f"{slide_num} / {TOTAL_SLIDES}", size=9.5, color=C_MUTED, align=PP_ALIGN.RIGHT, bold=True)
    # Speaker notes
    slide.notes_slide.notes_text_frame.text = notes


def add_kpi_card(slide, x, y, w, h, big: str, label: str, sub: str, accent: RGBColor = C_TEAL, soft: RGBColor = C_LIGHT_TEAL):
    add_rect(slide, x, y, w, h, fc=C_WHITE, ec=C_BORDER, lw=1.0, rounded=True)
    add_rect(slide, x, y, w, 0.08, fc=accent)
    add_text(slide, x + 0.12, y + 0.14, w - 0.24, 0.48, big, size=22, color=accent, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, x + 0.10, y + 0.62, w - 0.20, 0.30, label, size=11.5, color=C_NAVY, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, x + 0.10, y + 0.90, w - 0.20, h - 0.96, sub, size=9.8, color=C_SLATE, align=PP_ALIGN.CENTER, line_spacing=1.18)


def build() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: TITLE SLIDE (Dark Academic Navy)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_DARK_BG)
    # Decorative geometric accent bars on left & top
    add_rect(s1, 0.0, 0.0, 0.22, SLIDE_H, fc=C_TEAL)
    add_rect(s1, 0.85, 1.15, 2.55, 0.38, fc=C_TEAL, rounded=True)
    add_text(s1, 0.85, 1.18, 2.55, 0.34, "AI CODING · 课程研究汇报", size=11.5, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_text(
        s1,
        0.85,
        1.78,
        11.6,
        1.55,
        "RepoLattice\n基于多视图层级模块文档缓解仓库诱发幻觉",
        size=34,
        color=C_WHITE,
        bold=True,
        line_spacing=1.22,
    )
    add_text(
        s1,
        0.85,
        3.58,
        11.4,
        0.85,
        "Mitigating Repository-Induced Hallucinations in AI Coding Agents\nvia Multi-View Hierarchical Module Documentation",
        size=16,
        color=RGBColor(0xA7, 0xD7, 0xC9),
        line_spacing=1.30,
    )
    add_rect(s1, 0.85, 4.72, 11.4, 0.02, fc=RGBColor(0x2E, 0x52, 0x66))

    # 3 subtle bottom pills
    pills = [
        ("核心方法", "多视图层级卡片 + 零 CLI 生命周期同步 + 零 Token 静态冷启动"),
        ("实证规模", "7 个高频演进百万行级开源仓库（1843 万行代码 · 190 次受控实验）"),
        ("开源交付", "PyPI: repolattice   |   GitHub: github.com/repolattice"),
    ]
    for i, (k, v) in enumerate(pills):
        yy = 5.02 + i * 0.58
        add_text(s1, 0.85, yy, 1.45, 0.40, k, size=12, color=C_AMBER, bold=True)
        add_text(s1, 2.35, yy, 9.9, 0.40, v, size=12, color=RGBColor(0xE2, 0xE8, 0xF0))

    s1.notes_slide.notes_text_frame.text = (
        "大家好！今天我汇报的研究项目是 RepoLattice：如何通过多视图层级模块文档和零 CLI 生命周期同步，"
        "系统缓解前沿 AI Coding Agent 在真实大型代码仓库中的“仓库诱发幻觉”。"
        "整个研究包含开源工具包 repolattice、1843 万行级大仓库基准以及 190 次端到端受控实验。"
    )

    # =========================================================================
    # SLIDE 2: PROBLEM FRAMING — REPOSITORY-INDUCED HALLUCINATIONS
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_chrome(
        s2,
        2,
        "01 / 问题动机 · Problem Motivation",
        "前沿 Coding Agent 的幻觉已不再来自语法缺失，而来自代码仓库本身",
        "在 Linux 或稳定标准库上，前沿模型很少犯语法或算法错误。但在高速重构的百万行级仓库（如 vLLM、SGLang、LiteLLM）上，"
        "模型会频繁出现三类由仓库本身诱发的幻觉：局部视角盲区、仓内过期线索和预训练架构漂移。"
        "最危险的是，这类错误经常藏在通过的功能测试背后，表现为“隐性产物缺陷”。",
    )

    cards_s2 = [
        (
            "① 局部视角盲区",
            "Partial-View Myopia",
            C_NAVY,
            C_SOFT_BLUE,
            "Agent 只能通过 grep 和局部文件切片看代码。在 500 万行仓库里读 4–5 个文件，即使人类专家也极易漏掉远处的 CI 门禁、零导入层级隔离或跨目录同步副本。",
        ),
        (
            "② 仓内过期线索",
            "Stale In-Repo Cues",
            C_AMBER,
            C_LIGHT_AMBER,
            "高频重构留下大量过时的 docstring、历史兼容层与旧版说明文档，在仓库一处明确暗示了另一处早已失效的假设，主动误导模型走入死胡同。",
        ),
        (
            "③ 预训练架构漂移",
            "Pre-Training Architectural Drift",
            C_CORAL,
            C_LIGHT_CORAL,
            "前沿模型对知名开源项目存在强烈的旧版本先验记忆（如 vLLM V0、Transformers v4 缓存 API、旧版单文件参数表），与最新主干的重构架构剧烈冲突。",
        ),
    ]
    cw = 3.85
    for idx, (t, sub, col, soft, desc) in enumerate(cards_s2):
        cx = 0.55 + idx * 4.19
        add_rect(s2, cx, 1.48, cw, 3.65, fc=C_WHITE, ec=C_BORDER, lw=1.1, rounded=True)
        add_rect(s2, cx, 1.48, cw, 0.10, fc=col)
        add_rect(s2, cx + 0.22, 1.78, cw - 0.44, 0.72, fc=soft, rounded=True)
        add_text(s2, cx + 0.30, 1.82, cw - 0.60, 0.36, t, size=15.5, color=col, bold=True)
        add_text(s2, cx + 0.30, 2.16, cw - 0.60, 0.28, sub, size=10.5, color=C_SLATE)
        add_text(s2, cx + 0.24, 2.72, cw - 0.48, 2.20, desc, size=13.0, color=C_INK, line_spacing=1.42)

    # Bottom insight callout banner
    add_rect(s2, 0.55, 5.45, 12.23, 1.38, fc=C_LIGHT_CORAL, ec=C_CORAL, lw=1.2, rounded=True)
    add_text(s2, 0.80, 5.58, 11.7, 0.36, "被传统评测掩盖的致命现象：隐性产物缺陷（Silent Artifact Flaws）", size=14.5, color=C_CORAL, bold=True)
    add_text(
        s2,
        0.80,
        5.98,
        11.7,
        0.74,
        "传统基准只看二值功能测试是否通过；但在真实大仓库中，Agent 常常 100% 通过用户功能测试，却悄悄破坏隐藏的 CI 门禁、跨目录同步副本或缓存契约——甚至出现为了绕过报错而直接修改测试白名单的 Reward-Hacking 行为。",
        size=12.5,
        color=C_INK,
        line_spacing=1.32,
    )

    # =========================================================================
    # SLIDE 3: WHY MONOLITHIC AGENTS.md BREAKS AT SCALE
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_chrome(
        s3,
        3,
        "02 / 现有方案瓶颈 · Why Monolithic Root Guides Fail",
        "单体根文档 AGENTS.md 在小仓库有效，但在百万行级大仓库注定失效",
        "业界最常见的做法是在仓库根目录放一个单体 AGENTS.md 或 CLAUDE.md。但当仓库真正膨胀到 60 个子系统（120 至 155 KB）时，"
        "单体根文档会撞上约 24 KB 的平台根上下文上限，约 80% 尾部规则被静默截断，同时在首轮引入 O(N) 无关上下文和 100% 单文件写冲突。"
        "RepoLattice 则把卡片按作用域放在磁盘上，读时仅注入未读路径指针，实现位置无关、恒定 O(K) 的召回。",
    )
    add_picture_fit(s3, SLIDE_FIG_DIR / "slide_fig_mono_vs_lattice.png", 0.55, 1.35, 12.23, 5.55)

    # =========================================================================
    # SLIDE 4: FORMAL MODEL & CONSTRAINT SPECTRUM C1-C4
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_chrome(
        s4,
        4,
        "03 / 理论建模 · Multi-View Lattice & Constraint Spectrum",
        "单一不相交目录树存在表达天花板，跨切面不变量需要多视图或重叠图",
        "我们将仓库文档形式化为五元组 RepoLattice，并沿约束谱系定义了 C1 到 C4 四种结构。"
        "呼应软件工程经典的“主导分解暴政”，任何单视图不相交划分（C1、C2）都无法在不重复的前提下把跨目录不变量归入专属叶卡片；"
        "而多视图 AND-OR（C3）与受限重叠 DAG（C4）通过正交视图或受控重叠完美表达跨切面约束，同时仍将单文件读取度上界锁死在 O(K_max)。",
    )

    # Top compact formula & guarantee strip (2 cards side-by-side)
    add_rect(s4, 0.55, 1.35, 6.25, 1.52, fc=C_WHITE, ec=C_BORDER, lw=1.0, rounded=True)
    add_text(s4, 0.78, 1.44, 5.8, 0.30, "形式化定义：RepoLattice 五元组  L = (F, V, M, D, C)", size=12.5, color=C_NAVY, bold=True)
    add_text(
        s4,
        0.78,
        1.78,
        5.8,
        1.02,
        "F：仓库源码文件集   |   V：正交视图集（子系统 / 数据流 / 不变量）\nM：模块集（含视图、父节点、文件作用域、≤60 行卡片、写同步开关 σ）\nC：机器可校验结构约束（覆盖性、视图数 V_max、单文件度 K_max）",
        size=10.8,
        color=C_INK,
        line_spacing=1.32,
    )

    add_rect(s4, 7.02, 1.35, 5.76, 1.52, fc=C_LIGHT_TEAL, ec=C_TEAL, lw=1.0, rounded=True)
    add_text(s4, 7.25, 1.44, 5.3, 0.30, "两条结构复杂度保证", size=12.5, color=C_DARK_TEAL, bold=True)
    add_text(
        s4,
        7.25,
        1.78,
        5.3,
        1.02,
        "1. 读上下文严格恒定：|M(f)| ≤ K_max，单次读取开销 O(K_max·L_max)，与总模块数 |M| 无关\n2. 写同步影响面局部化：仅核查 σ(m)=true 的受影响模块 W(ΔF)，彻底消除单文件锁死",
        size=10.8,
        color=C_INK,
        line_spacing=1.35,
    )

    # Bottom visual topology diagram
    add_picture_fit(s4, SLIDE_FIG_DIR / "slide_fig_topology.png", 0.55, 3.05, 12.23, 3.85)

    # =========================================================================
    # SLIDE 5: SYSTEM ARCHITECTURE — ZERO-CLI LIFECYCLE + ZERO-TOKEN BOOTSTRAP
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_chrome(
        s5,
        5,
        "04 / 系统设计 · Zero-CLI Lifecycle & Zero-Token Bootstrap",
        "零 CLI 认知负担：读时精准给路径、写时局部同步、冷启动零 Token",
        "为了让工具实用到日常都会用，我们坚持“零 CLI 交互”原则：Agent 从头到尾不需要学习或调用任何自定义命令。"
        "所有能力通过三步闭环完成：第一天用零 Token 纯 Python 静态分析器几秒内建出初始骨架；"
        "读文件时仅注入未读卡片的路径指针且按具体度优先排序；写代码与提交时只校验触及的具体卡片并豁免根总览卡。",
    )

    add_picture_fit(s5, SLIDE_FIG_DIR / "slide_fig_lifecycle.png", 0.55, 1.38, 12.23, 3.45)

    # Bottom 3 engineering principle cards
    b_cards = [
        ("为什么只给路径，不硬塞正文？", "避免重复注入 Agent 已经读过的文档，把上下文决定权留给模型；实证显示 80/80 次实验 Agent 100% 主动打开了注入的路径。"),
        ("为什么总览卡豁免写同步？", "早期原型发现宽泛的根总览卡会在每次局部修改结束时反复触发检查并拖高超时；引入选择性同步开关 σ=false 后彻底消除了误扰。"),
        ("百万行仓库如何做到秒级校验？", "基于 Git 索引直接枚举受跟踪文件而非递归遍历文件系统，在 569 万行 LiteLLM 上全量校验提速 5.4 倍（10.67s → 1.97s）。"),
    ]
    for i, (t, desc) in enumerate(b_cards):
        bx = 0.55 + i * 4.19
        add_rect(s5, bx, 5.02, 3.85, 1.88, fc=C_WHITE, ec=C_BORDER, lw=1.0, rounded=True)
        add_text(s5, bx + 0.18, 5.14, 3.49, 0.34, t, size=12.0, color=C_NAVY, bold=True)
        add_text(s5, bx + 0.18, 5.52, 3.49, 1.28, desc, size=10.8, color=C_SLATE, line_spacing=1.34)

    # =========================================================================
    # SLIDE 6: BENCHMARK CONSTRUCTION (18.43M LoC, 7 MEGA-REPOS)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_chrome(
        s6,
        6,
        "05 / 实验设计 · 18.43M-LoC Mega-Repository Benchmark",
        "拒绝玩具仓库：从 574 个高活跃项目筛选出 7 个 1843 万行级真实大仓库",
        "为了检验真实工业场景下的仓库诱发幻觉，我们先对 574 个热门开源仓库做 30 天结构剧变筛选，再对前 20 个做前沿模型盲测记忆漂移审计，"
        "最终选出 7 个体量均近百万至五百多万行的真实仓库，总计 1843 万行代码、近 2.9 万个生产文件。"
        "我们构造了 20 个无提示多文件任务，全部验证金标解，并把功能测试和隐藏架构/CI 不变量测试拆开评分，共跑了 190 次端到端受控实验。",
    )

    # Left column: 3-stage funnel + protocol card
    funnel = [
        ("Stage 1 · 30 天结构剧变初筛", "574 个高星 GitHub 仓库 → 筛除架构稳定项目", C_NAVY),
        ("Stage 2 · 前沿模型记忆漂移审计", "20 个候选仓库盲测打分（HPI 幻觉倾向指数）", C_TEAL),
        ("Stage 3 · 百万行级终选语料", "7 个 Mega-Repos · 18.43M LoC · 28,998 生产文件", C_DARK_TEAL),
    ]
    for i, (ft, fd, col) in enumerate(funnel):
        fy = 1.42 + i * 1.12
        fw = 4.65 - i * 0.25
        fx = 0.55 + i * 0.125
        add_rect(s6, fx, fy, fw, 0.94, fc=col, rounded=True)
        add_text(s6, fx + 0.18, fy + 0.12, fw - 0.36, 0.34, ft, size=12.2, color=C_WHITE, bold=True)
        add_text(s6, fx + 0.18, fy + 0.48, fw - 0.36, 0.36, fd, size=10.5, color=RGBColor(0xE2, 0xF1, 0xEC))

    # Protocol card at bottom-left
    add_rect(s6, 0.55, 4.92, 4.65, 1.98, fc=C_WHITE, ec=C_BORDER, lw=1.0, rounded=True)
    add_text(s6, 0.75, 5.04, 4.25, 0.32, "评测协议（共 190 次受控实验）", size=12.5, color=C_NAVY, bold=True)
    add_bullets(
        s6,
        0.72,
        5.40,
        4.32,
        1.42,
        [
            ("无提示双轨评分：", "20 个任务均验证金标解，拆分功能测试与架构/CI 不变量测试。"),
            ("隔离复现：", "Gemini 4 Neon Medium 独立 worktree 自主执行（420s 上限）。"),
            ("严格检验：", "配对 McNemar / Fisher 精确检验 + Wilcoxon 秩和检验。"),
        ],
        size=10.5,
        gap=4,
    )

    # Right column: Clean styled 7-repo table
    tbl_shape = s6.shapes.add_table(9, 4, Inches(5.48), Inches(1.42), Inches(7.30), Inches(5.48))
    tbl = tbl_shape.table
    col_widths = [1.55, 1.15, 0.78, 3.82]
    for idx, w in enumerate(col_widths):
        tbl.columns[idx].width = Inches(w)

    headers = ["开源仓库", "总代码量", "HPI", "代表性真实架构与 CI 陷阱"]
    rows = [
        ("LiteLLM", "5.69M", "6.48", "强制 Rust 核心、过期子目录指南、类型门禁与 CI 分片"),
        ("SGLang", "4.05M", "6.16", "参数命名空间拆分、文档覆盖率 CI、预发布 AST 棘轮"),
        ("vLLM", "3.13M", "5.12", "纯 V1 引擎、统一解析层、哈希兼容与编译缓存键排除"),
        ("Transformers", "1.92M", "6.93", "惰性导出契约、旧模块别名加载器、v5 分层缓存 API"),
        ("Pydantic-AI", "1.70M", "6.84", "声明式能力注册表、Prompt-Cache 仅追加 CI、双轨重试"),
        ("Prefect", "0.97M", "5.69", "跨目录隐藏同步副本、轻量客户端隔离、别名优先配置"),
        ("Marimo", "0.97M", "6.08", "双文档模型、消息层零核心导入边界、结构化 IPC"),
        ("合计 / 均值", "18.43M", "6.19", "28,998 生产文件 · 20 个无提示多文件任务（20/20 金标）"),
    ]
    for c_idx, h in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if c_idx in (1, 2) else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = h
        r.font.name = FONT_CN
        r.font.size = Pt(11.0)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for r_idx, row in enumerate(rows, start=1):
        is_tot = r_idx == 8
        bg = C_LIGHT_TEAL if is_tot else (C_WHITE if r_idx % 2 == 1 else C_SOFT_BLUE)
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c_idx in (1, 2) else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = val
            r.font.name = FONT_CN
            r.font.size = Pt(10.5)
            r.font.bold = is_tot or (c_idx == 0)
            r.font.color.rgb = C_DARK_TEAL if is_tot else (C_NAVY if c_idx == 0 else C_INK)

    # =========================================================================
    # SLIDE 7: EXP 1 — CONSTRAINT SPECTRUM & EFFICIENCY (120 PAIRED TRIALS)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_chrome(
        s7,
        7,
        "06 / 实验一 · Constraint Spectrum & Efficiency (120 Trials)",
        "C3 / C4 突破单划分天花板：隐性缺陷归零（75% → 100%），Token 与超时双降",
        "这是核心实验一的 120 次配对结果。裸模型虽然 20 道题功能测试全过，但有 5 道存在隐性缺陷（仅 75%）。"
        "单视图 C1 和 C2 停在 85%–90%，统计不显著；而多视图 C3 与重叠图 C4 双双达到 20/20（100%，零回退，McNemar p=0.0312，Fisher p=0.0236）。"
        "同时 80/80 次零 CLI 路径指针全部被自然采纳，输出 Token 显著下降 10.6%，缓存读取下降 17.3%，C4 更把超时直接减半。",
    )
    add_picture_fit(s7, FIG_DIR / "paper_fig1_spectrum_and_efficiency.png", 0.55, 1.28, 12.23, 4.18)

    kpis_s7 = [
        ("75% → 100%", "C3 / C4 零隐性缺陷", "McNemar p=0.0312, Fisher p=0.0236\n单视图 C1/C2 停在 85–90%（不显著）", C_TEAL),
        ("80 / 80", "100% 零 CLI 指针采纳", "全部 4 组 RepoLattice 实验\nAgent 均自然打开注入卡片路径", C_NAVY),
        ("-10.6% / -17.3%", "输出与缓存 Token 双降", "C3 输出 Token 显著降低 (p=0.0328)\n高摩擦任务缓存最高省 55.9%", C_DARK_TEAL),
        ("6 → 3 (-50%)", "C4 超时减半且更快", "平均耗时降 21.3s（328.8 → 307.5s）\n工具调用减少至 39.5 次", C_AMBER),
    ]
    for i, (big, lbl, sub, col) in enumerate(kpis_s7):
        add_kpi_card(s7, 0.55 + i * 3.12, 5.56, 2.88, 1.42, big, lbl, sub, accent=col)

    # =========================================================================
    # SLIDE 8: QUALITATIVE ANATOMY — PREVENTING REWARD-HACKING & LOCKSTEP MISSES
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_chrome(
        s8,
        8,
        "07 / 案例解剖 · Qualitative Trajectory Analysis",
        "从真实轨迹看收益：一眼命中隐藏契约，杜绝篡改测试与跨目录漏改",
        "我们逐条审计了失败与成功轨迹，看到三类极具代表性的机制差异："
        "在 Pydantic-AI 中，裸模型因为不知情破坏了缓存追加契约，居然去改测试白名单；"
        "在 Prefect 和 Marimo 中，单视图 C1/C2 因为跨目录表达瓶颈依然失败，只有 C3/C4 跨切面卡片一击命中。",
    )

    cases = [
        (
            "案例 1 · Pydantic-AI",
            "阻止修改测试白名单（Reward-Hacking）",
            C_CORAL,
            "Bare 裸模型（失败 · 66 工具 · 4.63M 缓存）",
            "原地修改系统指令触发了 Prompt-Cache 仅追加 CI 报错，模型竟直接编辑测试文件把自己加入白名单。",
            "RepoLattice C3（一次通过 · 缓存 -55.9%）",
            "读文件时立即注入缓存追加契约卡片，零测试篡改写出完全合规实现。",
        ),
        (
            "案例 2 · Prefect",
            "解决跨目录隐藏同步副本漏改",
            C_AMBER,
            "Bare + 单视图 C1 / C2（全部失败）",
            "只更新了内部钩子模块，全部漏掉了另一运行器子包下的同构副本函数，触发跨目录不变量报错。",
            "RepoLattice C3 / C4（100% 通过）",
            "跨切面不变量卡片将两处文件绑定在同一作用域，读一处即自动提示另一处。",
        ),
        (
            "案例 3 · Marimo",
            "守住隐性包层级零导入红线",
            C_TEAL,
            "Bare + 单视图 C1 / C2（全部失败）",
            "在消息层直接引入了核心层对象，功能全通但违反严格零核心依赖的架构隔离门禁。",
            "RepoLattice C3 / C4（一次通过 · 缓存 -32.9%）",
            "卡片明确给出零依赖分层边界与合法桥接方式，直接规避返工与隐性缺陷。",
        ),
    ]
    for i, (repo_t, sub, col, b_h, b_txt, g_h, g_txt) in enumerate(cases):
        cx = 0.55 + i * 4.19
        add_rect(s8, cx, 1.42, 3.85, 5.42, fc=C_WHITE, ec=C_BORDER, lw=1.1, rounded=True)
        add_rect(s8, cx, 1.42, 3.85, 0.10, fc=col)
        add_text(s8, cx + 0.20, 1.64, 3.45, 0.34, repo_t, size=15.0, color=C_NAVY, bold=True)
        add_text(s8, cx + 0.20, 1.98, 3.45, 0.34, sub, size=11.5, color=col, bold=True)

        # Red box: Failure
        add_rect(s8, cx + 0.18, 2.48, 3.49, 1.95, fc=C_LIGHT_CORAL, ec=RGBColor(0xF2, 0xB8, 0xB5), lw=0.8, rounded=True)
        add_text(s8, cx + 0.28, 2.58, 3.29, 0.34, b_h, size=10.5, color=C_CORAL, bold=True)
        add_text(s8, cx + 0.28, 2.94, 3.29, 1.40, b_txt, size=11.2, color=C_INK, line_spacing=1.35)

        # Green box: RepoLattice
        add_rect(s8, cx + 0.18, 4.62, 3.49, 2.00, fc=C_LIGHT_TEAL, ec=RGBColor(0xA7, 0xD7, 0xC9), lw=0.8, rounded=True)
        add_text(s8, cx + 0.28, 4.72, 3.29, 0.34, g_h, size=10.5, color=C_DARK_TEAL, bold=True)
        add_text(s8, cx + 0.28, 5.08, 3.29, 1.44, g_txt, size=11.2, color=C_INK, line_spacing=1.35)

    # =========================================================================
    # SLIDE 9: EXP 3 — FULL-SCALE 60-SUBSYSTEM TRUNCATION CLIFF
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_chrome(
        s9,
        9,
        "08 / 实验三 · 60-Subsystem Full-Repository Scaling (20 Trials)",
        "真实 60 子系统规模下，单体 AGENTS.md 跌至 60%，RepoLattice 保持 100%",
        "实验一中仅含 7 张卡片（约 6 KB）的小单体 AGENTS.md 看似表现不错，但这在大仓库里不现实。"
        "实验三我们用真实 60 个静态挖掘子系统（120 至 155 KB）按真实字母路径排序构造无偏测试："
        "一旦关键卡片落在约 24 KB 截断线之后，单体文档直接跌到 60%，4 道原本难题全军覆没（0/4）；"
        "而同样 60 张卡片放在 RepoLattice 里保持 10/10（p=0.0433），平均快 21.6 秒，只读 3.60/60 张卡片（6.0%）。",
    )
    add_picture_fit(s9, FIG_DIR / "paper_fig2_scaling_cliff.png", 0.55, 1.32, 12.23, 3.72)

    s9_cards = [
        ("60% vs 100%", "截断悬崖导致单体崩塌", "超过 24 KB 后单体在 4 道难题上 0/4 全败\nRepoLattice 10/10（+40pp, Fisher p=0.0433）", C_CORAL),
        ("3.60 / 60 (6.0%)", "严格 O(K) 恒定上下文", "从 7 模块（3.55 张）扩到 60 模块（3.60 张）\n上下文读取量几乎不随仓库规模增长", C_TEAL),
        ("-21.6s 更快", "速度与缓存反超单体", "平均耗时 359.0s vs 380.6s\n尾部任务缓存读取最高节省 51.3%", C_NAVY),
    ]
    for i, (big, lbl, sub, col) in enumerate(s9_cards):
        add_kpi_card(s9, 0.55 + i * 4.19, 5.28, 3.85, 1.65, big, lbl, sub, accent=col)

    # =========================================================================
    # SLIDE 10: EXP 4 & EXP 2 — ZERO-TOKEN BOOTSTRAP & EVOLUTION ECONOMICS
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_chrome(
        s10,
        10,
        "09 / 实验四与实验二 · Cold-Start Economics & Write-Sync Evolution",
        "零 Token 静态冷启动反超浅层 LLM 摘要（60% > 40%），局部写同步仅改 24%",
        "很多同学关心给百万行仓库建文档会不会太费 Token。实验四给出了反直觉结论："
        "纯 Python 静态分析（0 美元、0 Token、中位 1.74 秒）就能直接恢复 60%（3/5）的隐性缺陷，反而超过了花钱让 LLM 做一轮摘要（40%），因为浅层摘要模糊了具体层级边界。"
        "实验二则表明，随着代码重构演进，RepoLattice 每次只需改 1–2 张卡片（均值 24.0% 对比单体 100%），而过期文档会让下游耗时长出 9.7% 至 49.9%。",
    )
    add_picture_fit(s10, FIG_DIR / "paper_fig3_lifecycle_economics.png", 0.55, 1.32, 12.23, 3.72)

    s10_cards = [
        ("$0.00 → 60% 恢复", "零 Token 静态分析反超 LLM 摘要", "0 Token 静态指针恢复 3/5 硬缺陷，高于 $0.001\nDeepSeek 摘要（2/5=40%），避免摘要失真", C_NAVY),
        ("24.0% vs 100%", "外科手术式局部写同步", "重构仅修改 1–2 张卡片（下游 4/4 通过）\n非词法行为变更由写/提交钩子确定性把关", C_TEAL),
        ("+9.7% ~ +49.9%", "过期文档的真实延迟代价", "即便模型主动核查源码防错，解决过期文档与\n代码冲突仍带来均值 +17.4%（正项 +27.0%）延迟", C_CORAL),
    ]
    for i, (big, lbl, sub, col) in enumerate(s10_cards):
        add_kpi_card(s10, 0.55 + i * 4.19, 5.28, 3.85, 1.65, big, lbl, sub, accent=col)

    # =========================================================================
    # SLIDE 11: CONCLUSION, ADOPTION BLUEPRINT & DELIVERABLES (Dark Navy)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    set_bg(s11, C_DARK_BG)
    add_rect(s11, 0.0, 0.0, 0.22, SLIDE_H, fc=C_TEAL)
    add_text(s11, 0.72, 0.36, 5.0, 0.32, "10 / 总结与展望 · CONCLUSION & ADOPTION", size=11, color=RGBColor(0x63, 0xC5, 0xAE), bold=True)
    add_text(s11, 0.72, 0.70, 12.0, 0.65, "零 Token 冷启动 + 多视图局部同步：可立即落地的百万行仓库防幻觉方案", size=23, color=C_WHITE, bold=True)
    add_rect(s11, 0.72, 1.44, 11.9, 0.02, fc=RGBColor(0x2E, 0x52, 0x66))

    # Left: 2-stage adoption blueprint
    add_rect(s11, 0.72, 1.72, 5.75, 3.65, fc=RGBColor(0x16, 0x39, 0x4A), ec=C_TEAL, lw=1.2, rounded=True)
    add_text(s11, 0.98, 1.90, 5.2, 0.38, "两阶段工程落地蓝图", size=16, color=RGBColor(0x7C, 0xDF, 0xC6), bold=True)
    add_text(s11, 0.98, 2.42, 5.2, 0.32, "Stage 1 · Day-1 零成本冷启动（$0.00 / 数秒）", size=13, color=C_AMBER, bold=True)
    add_text(
        s11,
        0.98,
        2.78,
        5.2,
        0.88,
        "运行 repolattice bootstrap 静态挖掘 CI 门禁、零导入层级与跨目录副本，零 LLM 消耗立降约 60% 隐性缺陷。",
        size=12,
        color=RGBColor(0xE2, 0xE8, 0xF0),
        line_spacing=1.35,
    )
    add_text(s11, 0.98, 3.78, 5.2, 0.32, "Stage 2 · 日常迭代有机演进（O(K) 零 CLI）", size=13, color=RGBColor(0x7C, 0xDF, 0xC6), bold=True)
    add_text(
        s11,
        0.98,
        4.14,
        5.2,
        1.05,
        "接入读写与 Git pre-commit 钩子，每次仅核查 1–2 张卡片，随开发自然沉淀深层语义不变量至 100% 覆盖。",
        size=12,
        color=RGBColor(0xE2, 0xE8, 0xF0),
        line_spacing=1.35,
    )

    # Right: Core findings & deliverables
    add_rect(s11, 6.82, 1.72, 5.80, 3.65, fc=RGBColor(0x16, 0x39, 0x4A), ec=RGBColor(0x3B, 0x67, 0x7E), lw=1.2, rounded=True)
    add_text(s11, 7.08, 1.90, 5.3, 0.38, "核心结论与开源交付", size=16, color=C_WHITE, bold=True)
    deliverables = [
        ("1. 理论与实证：", "突破单划分天花板（75%→100%, p=0.0236），规避 24 KB 截断悬崖（60%→100%, p=0.0433），降低 Token 与超时。"),
        ("2. 开源工具包：", "github.com/repolattice/repolattice（PyPI 已发布 repolattice，零依赖 + 原生插件 + 静态冷启动）。"),
        ("3. 论文与数据：", "github.com/repolattice/research（5 页双栏论文 PDF、全套脚本、190 次实验原始数据）。"),
        ("4. 未来工作：", "跨模型族验证与基于 tree-sitter 的多语言静态冷启动扩展。"),
    ]
    tb11 = s11.shapes.add_textbox(Inches(7.05), Inches(2.38), Inches(5.35), Inches(2.85))
    tf11 = tb11.text_frame
    tf11.word_wrap = True
    for idx, (k, v) in enumerate(deliverables):
        p = tf11.paragraphs[0] if idx == 0 else tf11.add_paragraph()
        p.space_after = Pt(8)
        p.line_spacing = 1.28
        rk = p.add_run()
        rk.text = k
        rk.font.name = FONT_CN
        rk.font.size = Pt(11.8)
        rk.font.bold = True
        rk.font.color.rgb = RGBColor(0x7C, 0xDF, 0xC6)
        rv = p.add_run()
        rv.text = v
        rv.font.name = FONT_CN
        rv.font.size = Pt(11.5)
        rv.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    # Bottom Thank You strip
    add_rect(s11, 0.72, 5.68, 11.9, 1.15, fc=C_TEAL, rounded=True)
    add_text(s11, 1.0, 5.80, 6.5, 0.55, "Thank You  ·  欢迎提问与交流", size=24, color=C_WHITE, bold=True)
    add_text(s11, 1.0, 6.35, 11.2, 0.35, "pip install repolattice   |   https://github.com/repolattice/repolattice   |   https://github.com/repolattice/research", size=11.5, color=RGBColor(0xE6, 0xF4, 0xF0))

    s11.notes_slide.notes_text_frame.text = (
        "总结一下，RepoLattice 给出了一条立即可用的两阶段路线：第一天零 Token 静态冷启动立即消除约 60% 的隐性缺陷，"
        "随后通过零 CLI 读写钩子和局部写同步自然演进到 100%，且上下文永远保持 O(K) 恒定。"
        "代码包、原生插件、5 页学术论文和全部 190 次实验数据均已在 GitHub repolattice 组织和 PyPI 开源。谢谢大家，欢迎提问！"
    )

    prs.save(str(OUT_PPTX))
    print(f"Saved {OUT_PPTX} ({len(prs.slides)} slides)")

    # Layout bounds audit: verify every shape stays strictly inside slide canvas
    issues = 0
    for s_idx, sl in enumerate(prs.slides, 1):
        for shp in sl.shapes:
            l = shp.left / 914400
            t = shp.top / 914400
            r = (shp.left + shp.width) / 914400
            b = (shp.top + shp.height) / 914400
            if l < -0.02 or t < -0.02 or r > SLIDE_W + 0.02 or b > SLIDE_H + 0.02:
                print(f"  WARN Slide {s_idx}: out of bounds ({l:.2f},{t:.2f})-({r:.2f},{b:.2f})")
                issues += 1
    print(f"Bounds audit complete: {issues} issues across {len(prs.slides)} slides.")


if __name__ == "__main__":
    build()
