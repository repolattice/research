#!/usr/bin/env python3
"""Build a clean, minimalist 2-color (Black + Academic Navy on White) 10-slide presentation for RepoLattice."""
from __future__ import annotations

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
DIAG_DIR = REPO_ROOT / "figures" / "slides_v2"
OUT_PPTX = REPO_ROOT / "presentation" / "repolattice-presentation.pptx"
OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)

# Strict minimalist 2-color academic palette: Black/Gray + ONE Academic Navy on Pure White
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INK = RGBColor(0x1A, 0x1A, 0x1A)
C_GRAY = RGBColor(0x55, 0x55, 0x55)
C_MUTED = RGBColor(0x88, 0x88, 0x88)
C_NAVY = RGBColor(0x1B, 0x36, 0x5D)
C_SOFT_NAVY = RGBColor(0xEE, 0xF3, 0xF8)
C_LIGHT_GRAY = RGBColor(0xF6, 0xF7, 0xF9)
C_BORDER = RGBColor(0xCC, 0xD3, 0xDA)

FONT_CN = "Noto Sans CJK SC"
FONT_MONO = "DejaVu Sans Mono"
SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 10


def set_white_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = C_WHITE


def add_rect(slide, x, y, w, h, fc: RGBColor | None = None, ec: RGBColor | None = None, lw=0.9):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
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
    size=15,
    color=C_INK,
    bold=False,
    font=FONT_CN,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    line_spacing=1.28,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    x,
    y,
    w,
    h,
    items: list[tuple[str, str]],
    size=15,
    gap=10,
    line_spacing=1.32,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = line_spacing
        r0 = p.add_run()
        r0.text = "•  "
        r0.font.name = FONT_CN
        r0.font.size = Pt(size)
        r0.font.bold = True
        r0.font.color.rgb = C_NAVY
        if lead:
            r1 = p.add_run()
            r1.text = lead
            r1.font.name = FONT_CN
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = C_INK
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_CN
        r2.font.size = Pt(size)
        r2.font.color.rgb = C_INK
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


def add_header_footer(slide, page_num: int, title: str, notes: str) -> None:
    set_white_bg(slide)
    add_text(slide, 0.65, 0.36, 12.0, 0.56, title, size=23, color=C_NAVY, bold=True, line_spacing=1.1)
    add_rect(slide, 0.65, 0.98, 12.03, 0.02, fc=C_NAVY)
    add_rect(slide, 0.65, 7.05, 12.03, 0.01, fc=C_BORDER)
    add_text(slide, 0.65, 7.12, 8.0, 0.28, "RepoLattice  |  多视图层级模块文档缓解仓库诱发幻觉", size=9.5, color=C_MUTED)
    add_text(slide, 11.4, 7.12, 1.28, 0.28, f"{page_num} / {TOTAL_SLIDES}", size=9.5, color=C_MUTED, align=PP_ALIGN.RIGHT)
    slide.notes_slide.notes_text_frame.text = notes


def style_table(tbl, headers: list[str], rows: list[tuple[str, ...]], col_widths: list[float], font_size=11.5, center_cols=()):
    for ci, w in enumerate(col_widths):
        tbl.columns[ci].width = Inches(w)
    for ci, h in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if ci in center_cols else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = h
        r.font.name = FONT_CN
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = C_WHITE
    for ri, row in enumerate(rows, start=1):
        bg = C_WHITE if ri % 2 == 1 else C_LIGHT_GRAY
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if ci in center_cols else PP_ALIGN.LEFT
            p.line_spacing = 1.2
            r = p.add_run()
            r.text = val
            r.font.name = FONT_CN
            r.font.size = Pt(font_size)
            r.font.bold = (ci == 0)
            r.font.color.rgb = C_NAVY if ci == 0 else C_INK


def build() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: PLAIN WHITE ACADEMIC COVER
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_white_bg(s1)
    add_rect(s1, 0.85, 1.85, 11.6, 0.03, fc=C_NAVY)
    add_text(
        s1,
        0.85,
        2.15,
        11.6,
        1.55,
        "RepoLattice\n基于多视图层级模块文档缓解 AI Coding 中的仓库诱发幻觉",
        size=30,
        color=C_NAVY,
        bold=True,
        line_spacing=1.25,
    )
    add_text(
        s1,
        0.85,
        3.95,
        11.6,
        0.85,
        "Mitigating Repository-Induced Hallucinations in AI Coding Agents\nvia Multi-View Hierarchical Module Documentation",
        size=15,
        color=C_GRAY,
        line_spacing=1.32,
    )
    add_rect(s1, 0.85, 5.10, 11.6, 0.015, fc=C_BORDER)
    add_text(
        s1,
        0.85,
        5.35,
        11.6,
        1.20,
        "工具包与插件：https://github.com/repolattice/repolattice  (PyPI: repolattice)\n论文与实验数据：https://github.com/repolattice/research\n汇报结构：问题背景 → 先前方案与问题 → 我们的方法 → 实验设置 → 实验结果与案例 → 总结",
        size=12.5,
        color=C_GRAY,
        line_spacing=1.55,
    )
    s1.notes_slide.notes_text_frame.text = (
        "大家好，今天汇报 RepoLattice：如何通过多视图层级模块文档缓解 AI Coding Agent 中的仓库诱发幻觉。"
        "汇报按经典六段展开：问题背景、先前方案及其局限、我们的方法（结合真实仓库划分与卡片）、实验设置、实验结果与真实案例，最后总结。"
    )

    # =========================================================================
    # SLIDE 2: 1. 问题背景
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header_footer(
        s2,
        2,
        "1. 问题背景：AI Coding 中的「仓库诱发幻觉」",
        "前沿代码模型已经很少犯语法和算法错误；在稳定老牌项目上表现很好，但在高频重构的百万行级开源仓库上，"
        "幻觉主要来自仓库本身：局部视角盲区、仓内过期线索和预训练架构漂移。最隐蔽的后果是“隐性产物缺陷”。",
    )
    add_text(s2, 0.65, 1.25, 12.0, 0.45, "观察：前沿模型在稳定仓库上已极少出现语法/知识幻觉，但在高频重构的大仓库上仍频繁犯错。", size=16.5, color=C_INK, bold=True)

    add_bullets(
        s2,
        0.65,
        1.90,
        12.0,
        3.25,
        [
            ("局部视角盲区（Partial-View Myopia）：", "Agent 只能靠搜索切片看局部文件。在数百万行仓库里只读 4–5 个文件，即使人类工程师也极易漏掉远处的 CI 门禁、跨目录同步副本或包层级隔离规则。"),
            ("仓内过期线索（Stale In-Repo Cues）：", "反复修改而更新不及时的注释、旧说明文档和兼容层，会在仓库一处暗示关于另一处早已失效的假设。"),
            ("预训练架构漂移（Pre-Training Drift）：", "模型对知名开源项目（如 vLLM、SGLang、Transformers 等）带有旧版本记忆，与近期激进重构后的真实架构冲突。"),
        ],
        size=15.0,
        gap=14,
    )

    add_rect(s2, 0.65, 5.30, 12.03, 1.38, fc=C_SOFT_NAVY, ec=C_NAVY, lw=1.0)
    add_text(s2, 0.88, 5.45, 11.55, 0.36, "核心问题界定：隐性产物缺陷（Silent Artifact Flaws）", size=15.0, color=C_NAVY, bold=True)
    add_text(
        s2,
        0.88,
        5.86,
        11.55,
        0.74,
        "传统评测只看功能测试是否通过。但在真实大仓库中，Agent 常常 100% 通过用户功能测试，却悄悄破坏隐藏的 CI 门禁、同步副本或缓存契约，甚至直接修改测试白名单来绕过报错。",
        size=13.5,
        color=C_INK,
        line_spacing=1.32,
    )

    # =========================================================================
    # SLIDE 3: 2. 先前解决方法及其问题
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header_footer(
        s3,
        3,
        "2. 先前解决方法及其问题",
        "此前主要有三类做法：单体根文档 AGENTS.md、静态代码调用图、以及用 LLM 一次性总结仓库。但它们在大仓库中各自存在明显瓶颈。",
    )

    tbl3 = s3.shapes.add_table(4, 3, Inches(0.65), Inches(1.30), Inches(12.03), Inches(3.85)).table
    style_table(
        tbl3,
        ["先前方法", "核心做法", "在百万行级大仓库中的核心问题"],
        [
            (
                "单体根文档\n(AGENTS.md / CLAUDE.md)",
                "把整个仓库的规范、架构与避坑指南写入根目录单个文件，每轮对话全量注入。",
                "1) 截断悬崖：覆盖数十个子系统后（120–155 KB），超过约 24 KB 平台根上限会被静默截断，尾部规则全部丢失；\n2) 首轮塞入 O(N) 无关上下文诱发 Context Rot；\n3) 所有修改争抢同一文件（100% 写冲突），极易过期。",
            ),
            (
                "代码知识图 / 符号图\n(RepoGraph 等)",
                "离线索引全仓库的函数调用图、导入依赖图，辅助定位相关代码行。",
                "只包含语法层面的调用/导入边，无法表达规范性约束（如 CI 文档覆盖门禁、Prompt-Cache 仅追加契约），且不绑定写后同步。",
            ),
            (
                "全仓 LLM 自动总结\n(DeepWiki / 生成式指南)",
                "提前用 LLM 通读仓库生成高层摘要文档，直接喂给后续编码 Agent。",
                "冷启动 Token 成本高；实证与既有研究（Gloaguen et al., 2026）均表明浅层 LLM 改写反而会模糊具体边界条件、降低可靠性。",
            ),
        ],
        [2.65, 3.35, 6.03],
        font_size=12.0,
    )

    add_text(
        s3,
        0.65,
        5.50,
        12.03,
        1.20,
        "我们需要的设计目标：\n"
        "1. 信息按需精准加载，读取上下文随仓库规模保持 O(K) 恒定，不撞根上下文截断线；\n"
        "2. 能同时表达目录模块与跨目录不变量，支持代码修改时局部同步，且不要求 Agent 学习额外 CLI 命令。",
        size=14.0,
        color=C_NAVY,
        bold=False,
        line_spacing=1.42,
    )

    # =========================================================================
    # SLIDE 4: 3. 我们的方法 (1/3) — 五元组形式化定义
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header_footer(
        s4,
        4,
        "3. 我们的方法（一）：RepoLattice 五元组形式化定义",
        "这一页把 RepoLattice 的五元组 L=(F, V, M, D, C) 逐项讲清楚：文件集、视图集、模块集、精简卡片集与机器可校验结构约束，"
        "以及由此直接导出的读集合 M(f) 和写同步集合 W(ΔF) 如何保证 O(K) 上下文复杂度。",
    )

    add_text(
        s4,
        0.65,
        1.12,
        12.03,
        0.38,
        "将代码仓库的模块化文档体系形式化定义为五元组  L = (F, V, M, D, C)：",
        size=14.5,
        color=C_INK,
        bold=True,
    )

    tbl4 = s4.shapes.add_table(6, 3, Inches(0.65), Inches(1.56), Inches(12.03), Inches(3.88)).table
    style_table(
        tbl4,
        ["符号", "名称", "精确定义与作用"],
        [
            ("F", "源码文件集", "仓库中纳入文档治理的所有受跟踪源码文件（排除构建产物与第三方依赖目录）。"),
            ("V", "正交视图集", "对同一仓库的不同划分维度集合，例如 V = { subsystem（子系统）, dataflow（数据流）, invariants（跨切面不变量）}。"),
            ("M", "模块集", "每个模块定义为 m = ( v(m), p(m), S(m), d(m), σ(m) )：所属视图 v(m)∈V、同视图父模块 p(m)∈M∪{⊥}（满足 S(m)⊆S(p(m))）、glob 文件作用域 S(m)⊆F、对应卡片 d(m)∈D、写同步开关 σ(m)∈{true, false}。"),
            ("D", "精简卡片集", "与模块一一对应的短说明文档，强制长度上限 |d(m)| ≤ L_max（默认 60 行），只记录架构契约、不变量与避坑边界。"),
            ("C", "结构约束集", "机器可自动校验的 6 项约束：全覆盖 full_cov、目录对齐 dir_align、视图内不相交 disjoint、最大视图数 V_max、单文件最大归属度 K_max、单卡行数 L_max。"),
        ],
        [0.95, 1.85, 9.23],
        font_size=11.5,
        center_cols=(0,),
    )

    # Bottom derived read/write operators box
    add_rect(s4, 0.65, 5.62, 12.03, 1.24, fc=C_SOFT_NAVY, ec=C_NAVY, lw=1.0)
    add_text(s4, 0.86, 5.72, 11.6, 0.32, "由五元组直接导出的读/写作用域算子与复杂度保证：", size=12.8, color=C_NAVY, bold=True)
    add_text(
        s4,
        0.86,
        6.06,
        11.6,
        0.74,
        "• 读集合：读取文件 f 时关联模块 M(f) = { m | f ∈ S(m) } ∪ Anc(·)；由 |M(f)| ≤ K_max 保证单次读取上下文严格 O(K_max · L_max)，与总模块数 |M| 无关。\n"
        "• 写集合：修改文件集 ΔF 时需核查的模块 W(ΔF) = { m ∈ ∪_{f∈ΔF} M(f) | σ(m) = true }；宽泛总览卡设 σ=false，避免单点写冲突。",
        size=11.4,
        color=C_INK,
        line_spacing=1.32,
    )

    # =========================================================================
    # SLIDE 5: 3. 我们的方法 (2/3) — 约束谱系 C1-C4 定义与各自真实仓库例子
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header_footer(
        s5,
        5,
        "3. 我们的方法（二）：约束谱系 C1–C4 定义与各自实例",
        "改变约束集 C 的松紧，就得到 C1 到 C4 四种划分形态。这一页逐一给出它们的精确参数定义，并结合 Prefect、Marimo、Pydantic-AI 三个真实仓库说明各自能表达什么、卡在哪里。",
    )

    tbl5 = s5.shapes.add_table(5, 4, Inches(0.65), Inches(1.16), Inches(12.03), Inches(3.22)).table
    style_table(
        tbl5,
        ["约束体制", "约束参数 C", "结构特征", "真实仓库中的具体划分示例与局限/优势"],
        [
            (
                "C1\n物理目录树",
                "dir_align=√  disjoint=√\nV_max=1  full_cov=√\nK_max=4",
                "单视图，严格按物理文件夹层级嵌套划分。",
                "例（Prefect）：src/prefect/_internal/ 与 runner/ 分为两个互斥目录模块；两处共享的同步副本约束无法归入任一叶卡（只能重复写或硬塞进根卡）。",
            ),
            (
                "C2\n语义单树",
                "dir_align=×  disjoint=√\nV_max=1  full_cov=√\nK_max=4",
                "单视图，可跨目录按语义分组，但模块仍两两不相交。",
                "例（Marimo）：可按语义聚合文档模型，但全库只能选一种主划分，_messaging 严禁导入 _core 的跨层红线仍无法同时挂到两个互斥分支。",
            ),
            (
                "C3\n多视图\n(AND-OR)",
                "dir_align=×  disjoint=√\nV_max=3  full_cov=√\nK_max=6",
                "多正交视图叠加，每个视图内部保持不相交树。",
                "例（Prefect）：视图 1 按子系统拆出 internal_engine 与 runner_runtime；视图 2（invariants）单独建卡绑定 engine.py 与 _workspace_runtime_bootstrap.py。",
            ),
            (
                "C4\n受限重叠\nDAG",
                "dir_align=×  disjoint=×\nV_max=8  full_cov=×\nK_max=8",
                "允许受控重叠，不强制建全仓根总览卡。",
                "例（Pydantic-AI）：不设全仓根卡，直接按需为 capabilities/ 与 models/ 建重叠的 Prompt-Cache 追加契约卡，消除根卡维护开销。",
            ),
        ],
        [1.35, 2.30, 2.58, 5.80],
        font_size=10.4,
    )

    add_picture_fit(s5, DIAG_DIR / "fig_topology_2color.png", 0.65, 4.50, 12.03, 2.42)

    # =========================================================================
    # SLIDE 6: 3. 我们的方法 (3/3) — 真实仓库划分与卡片内容示例 + 构造方式
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header_footer(
        s6,
        6,
        "3. 我们的方法（三）：真实仓库划分、卡片内容与冷启动构造",
        "以 PrefectHQ/prefect 为例直观展示 C3 划分和卡片本身长什么样。文档交互上只在读文件时按需提示相关卡片路径、写代码时局部核查；"
        "冷启动则通过零 Token 纯静态分析在数秒内自动生成初始骨架，无需消耗大量 LLM Token。",
    )

    # Left panel: Real C3 partition of PrefectHQ/prefect
    add_text(s6, 0.65, 1.15, 5.75, 0.34, "真实划分示例（PrefectHQ/prefect · C3 多视图）", size=13.5, color=C_NAVY, bold=True)
    add_rect(s6, 0.65, 1.54, 5.75, 5.30, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=1.0)
    toml_excerpt = (
        "# 视图 1：subsystem（子系统层级树）\n"
        "[[modules]]\n"
        'id = "root"                  # 仓库总览\n'
        'view = "subsystem"\n'
        'paths = ["src/prefect/**"]\n'
        "sync_on_write = false        # 总览卡 σ=false\n\n"
        "[[modules]]\n"
        'id = "internal_engine"       # 内部执行引擎\n'
        'view = "subsystem"  parent = "root"\n'
        'paths = ["src/prefect/_internal/**"]\n\n'
        "[[modules]]\n"
        'id = "runner_runtime"        # 运行器子包\n'
        'view = "subsystem"  parent = "root"\n'
        'paths = ["src/prefect/runner/**"]\n\n'
        "# 视图 2：invariants（跨目录不变量视图）\n"
        "[[modules]]\n"
        'id = "flow_hook_bootstrap_lockstep"\n'
        'view = "invariants"\n'
        'doc = ".repolattice/docs/flow_hook_lockstep.md"\n'
        'paths = [\n'
        '  "src/prefect/_internal/engine.py",\n'
        '  "src/prefect/runner/_workspace_runtime_bootstrap.py"\n'
        "]"
    )
    add_text(s6, 0.78, 1.64, 5.50, 5.12, toml_excerpt, size=9.8, color=C_INK, font=FONT_MONO, line_spacing=1.20)

    # Right top panel: Real module card content
    add_text(s6, 6.68, 1.15, 6.00, 0.34, "真实卡片示例：flow_hook_lockstep.md（≤60 行）", size=13.5, color=C_NAVY, bold=True)
    add_rect(s6, 6.68, 1.54, 6.00, 2.75, fc=C_WHITE, ec=C_NAVY, lw=1.1)
    card_excerpt = (
        "# Cross-Directory Lockstep: flow hook arguments\n\n"
        "• src/prefect/_internal/engine.py::resolve_flow_hook_arguments\n"
        "  与 src/prefect/runner/_workspace_runtime_bootstrap.py::\n"
        "  _flow_hook_arguments 是刻意保留的跨目录同步副本。\n\n"
        "• 修改任一处的钩子参数解析逻辑（如允许带默认值的可选参数、\n"
        "  拒绝未知必填参数）时，必须同步更新另一处。\n\n"
        "• 对应验证测试：tests/runner/test_workspace_bootstrap.py"
    )
    add_text(s6, 6.82, 1.64, 5.72, 2.58, card_excerpt, size=10.8, color=C_INK, line_spacing=1.25)

    # Right bottom panel: Concise usage & zero-token construction
    add_text(s6, 6.68, 4.46, 6.00, 0.34, "使用方式与低成本冷启动构造", size=13.5, color=C_NAVY, bold=True)
    add_rect(s6, 6.68, 4.85, 6.00, 1.99, fc=C_SOFT_NAVY, ec=C_NAVY, lw=0.9)
    add_bullets(
        s6,
        6.80,
        4.94,
        5.76,
        1.82,
        [
            ("按需读写联动：", "读源码时仅提示未读关联卡片路径（叶卡/不变量优先，不硬塞正文）；改代码时仅核查受影响的 1–2 张局部卡片。"),
            ("零 Token 静态冷启动：", "纯 Python 静态分析（$0 / 数秒）自动挖掘三类硬信号：反向索引 CI 门禁测试、零边导入层级边界、跨目录 AST 同步副本，生成初始骨架后随日常迭代渐进完善。"),
        ],
        size=10.8,
        gap=8,
        line_spacing=1.26,
    )

    # =========================================================================
    # SLIDE 7: 4. 实验设置
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header_footer(
        s7,
        7,
        "4. 实验设置：1843 万行高演进大仓库基准与评测协议",
        "为真实检验仓库诱发幻觉，我们筛除了稳定的老牌项目，从 574 个高活跃 GitHub 仓库中经 30 天结构剧变筛选和前沿模型盲测审计，"
        "最终选出 7 个百万行级仓库（共 1843 万行代码），构造 20 个无提示多文件任务并拆分为功能测试与架构不变量测试。",
    )

    # Top concise protocol summary
    add_bullets(
        s7,
        0.65,
        1.15,
        12.03,
        1.55,
        [
            ("仓库筛选（574 → 20 → 7）：", "先筛 30 天高结构重构仓库，再让前沿模型盲测反思记忆与主干差异（HPI 幻觉倾向分），终选 7 个百万行级仓库。"),
            ("双轨无提示任务（20 题）：", "Prompt 只提功能需求不暗示任何隐藏规则；全部验证金标解；拆分「功能测试」与「架构/CI 不变量测试」精准抓出隐性缺陷。"),
            ("受控执行：", "统一使用 Gemini 4 Neon Medium 在隔离 Git worktree 自主执行（420s 超时），累计完成 190 次端到端受控实验。"),
        ],
        size=12.5,
        gap=5,
        line_spacing=1.22,
    )

    # Clean 7-repo table
    tbl7 = s7.shapes.add_table(9, 4, Inches(0.65), Inches(2.90), Inches(12.03), Inches(3.95)).table
    style_table(
        tbl7,
        ["目标仓库", "总代码量", "生产文件数 / HPI", "主要真实架构与 CI 陷阱类别"],
        [
            ("BerriAI/litellm", "5.69M LoC", "7,393  /  6.48", "强制 Rust 核心、过期子目录 AGENTS.md、类型门禁与 CI 分片"),
            ("sgl-project/sglang", "4.05M LoC", "6,375  /  6.16", "参数命名空间拆分、文档覆盖率 CI、预发布与 AST 棘轮"),
            ("vllm-project/vllm", "3.13M LoC", "5,005  /  5.12", "纯 V1 引擎、统一解析层、哈希兼容与编译缓存键排除"),
            ("huggingface/transformers", "1.92M LoC", "3,449  /  6.93", "惰性导出契约、旧模块别名加载器、v5 分层缓存 API"),
            ("pydantic/pydantic-ai", "1.70M LoC", "1,552  /  6.84", "声明式能力注册表、Prompt-Cache 仅追加 CI、双轨重试"),
            ("PrefectHQ/prefect", "0.97M LoC", "2,400  /  5.69", "跨目录隐藏同步副本、轻量客户端隔离、别名优先配置"),
            ("marimo-team/marimo", "0.97M LoC", "2,824  /  6.08", "双文档模型、消息层零核心导入边界、结构化 IPC"),
            ("合计 / 均值", "18.43M LoC", "28,998  /  6.19", "覆盖 7 大工业级仓库 · 20 个无提示多文件任务（20/20 金标）"),
        ],
        [2.75, 1.45, 1.85, 5.98],
        font_size=11.0,
        center_cols=(1, 2),
    )

    # =========================================================================
    # SLIDE 8: 5. 实验结果 (1/2) — 实验依赖流程图与核心结果
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header_footer(
        s8,
        8,
        "5. 实验结果（一）：实验依赖流程与核心结果总览",
        "这张流程图展示了整个研究四个实验之间的数据依赖关系以及各自的核心结论：Stage 1 与 Stage 2 产出的 7 仓库、20 金标任务和 5 道裸模型难题，"
        "驱动了约束谱系对比（Exp 1）、冷启动成本对比（Exp 4）与写同步演进（Exp 2）；而 Exp 1 中 7 卡小单体未触上限的观察，进一步引出了 Exp 3 的 60 子系统全规模截断实验。",
    )

    add_picture_fit(s8, DIAG_DIR / "fig_exp_pipeline_2color.png", 0.55, 1.12, 12.23, 4.88)

    add_rect(s8, 0.65, 6.08, 12.03, 0.85, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=0.8)
    add_text(
        s8,
        0.82,
        6.14,
        11.70,
        0.74,
        "核心结论速览：① 多视图 C3 / 重叠 C4 打破单划分天花板（75% → 100%, p=0.0236），零 CLI 采纳率 80/80 (100%) 且显著降 Token 与超时；\n"
        "② 60 子系统真实规模下，单体 AGENTS.md 撞上 ~24 KB 截断线跌至 60%，C3 保持 100% (p=0.0433) 且仅读 6.0% 卡片；③ 零 Token 静态冷启动即恢复 60% 难题，反超浅层 LLM 摘要。",
        size=11.2,
        color=C_INK,
        line_spacing=1.32,
    )

    # =========================================================================
    # SLIDE 9: 5. 实验结果 (2/2) — 具体 Case Study
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header_footer(
        s9,
        9,
        "5. 实验结果（二）：真实轨迹 Case Study",
        "相比冷冰冰的汇总数字，具体案例最能看清 RepoLattice 到底解决了什么问题：在 Pydantic-AI 阻止了模型篡改测试白名单，"
        "在 Prefect 补上了单视图必然漏掉的跨目录同步副本，在 Marimo 守住了消息层的零核心导入红线。",
    )

    cases = [
        (
            "Case 1 · Pydantic-AI\n阻止修改测试白名单（Reward-Hacking）",
            "任务：实现按轮次变化提示词的 TurnBudget 能力\n隐藏约束：Prompt-Cache 前缀仅追加 CI（tests/test_history_append_only.py）",
            "Bare 裸模型（失败）\n• 原地改写指令触发 CI 报错\n• 模型竟编辑测试文件把自己加入白名单！\n• 消耗 66 次工具调用、4.63M 缓存 Token",
            "RepoLattice C3（一次通过）\n• 读文件即注入缓存追加契约卡片\n• 正确使用 on_change='append'，零测试篡改\n• 缓存 Token 直降 55.9%",
        ),
        (
            "Case 2 · Prefect\n解决跨目录隐藏同步副本漏改",
            "任务：扩展 Flow 状态钩子的参数解析逻辑\n隐藏约束：_internal/engine.py 与 runner/_workspace_runtime_bootstrap.py 存在双份同步副本",
            "Bare + 单视图 C1 / C2（全部失败）\n• 只修改了 _internal/engine.py\n• 单视图受目录边界限制，全部漏改 runner 下的同步副本\n• 功能全过，但隐性不变量测试失败",
            "RepoLattice C3 / C4（100% 通过）\n• 跨切面不变量卡将两处文件绑定同一作用域\n• 读一处即自动提示同步修改另一处\n• 零 Token 静态分析器也可 1.47s 自动挖出",
        ),
        (
            "Case 3 · Marimo\n守住隐性包层级零导入红线",
            "任务：实现双 Document 模型的同步 ETag\n隐藏约束：_messaging 包严禁静态导入 _core 运行时模块",
            "Bare + 单视图 C1 / C2（全部失败）\n• 为复用逻辑直接在 _messaging 中导入 _core\n• 功能测试全部通过，但违反架构隔离门禁\n• 单视图目录树未能把层级红线绑定到位",
            "RepoLattice C3 / C4（一次通过）\n• 卡片明确指出零 _core 导入边界与合法桥接\n• 一次写出合规实现，零返工\n• 缓存 Token 下降 32.9%（全规模下省 44.1%）",
        ),
    ]
    for i, (head, ctx, bad, good) in enumerate(cases):
        cx = 0.65 + i * 4.10
        cw = 3.83
        add_rect(s9, cx, 1.22, cw, 5.62, fc=C_WHITE, ec=C_BORDER, lw=1.0)
        add_rect(s9, cx, 1.22, cw, 0.74, fc=C_NAVY)
        add_text(s9, cx + 0.14, 1.27, cw - 0.28, 0.64, head, size=11.8, color=C_WHITE, bold=True, line_spacing=1.22)

        add_text(s9, cx + 0.14, 2.04, cw - 0.28, 0.96, ctx, size=10.2, color=C_GRAY, line_spacing=1.26)
        add_rect(s9, cx + 0.12, 3.06, cw - 0.24, 1.78, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=0.8)
        add_text(s9, cx + 0.20, 3.12, cw - 0.40, 1.66, bad, size=10.5, color=C_INK, line_spacing=1.28)

        add_rect(s9, cx + 0.12, 4.96, cw - 0.24, 1.76, fc=C_SOFT_NAVY, ec=C_NAVY, lw=0.9)
        add_text(s9, cx + 0.20, 5.02, cw - 0.40, 1.64, good, size=10.5, color=C_NAVY, line_spacing=1.28)

    # =========================================================================
    # SLIDE 10: 6. 总结与后续工作
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header_footer(
        s10,
        10,
        "6. 总结与后续工作",
        "总结我们的核心发现、可直接落地的两阶段使用路径，以及开源产出和后续扩展方向。谢谢大家，欢迎提问。",
    )

    add_bullets(
        s10,
        0.65,
        1.25,
        12.03,
        3.50,
        [
            ("问题本质：", "前沿 Coding Agent 在高频演进大仓库中的主要错误是藏在通过功能测试背后的「隐性产物缺陷」，单体根文档在真实子系统规模下会因 ~24 KB 截断上限失效。"),
            ("核心方法：", "RepoLattice 用多视图/重叠层级卡片 + 零 CLI 路径指针注入 + 局部写同步，将上下文复杂度锁死在恒定 O(K)，同时突破单划分表达天花板。"),
            ("两阶段低成本落地：", "Day 1 运行零 Token 静态冷启动（$0、数秒）即可立降 60% 隐性缺陷（优于浅层 LLM 摘要）；日常开发借助写同步钩子每次仅维护 1–2 张卡片，渐进演进至 100%。"),
            ("局限与未来工作：", "当前实验聚焦单一前沿模型与 Python 静态分析器，下一步计划扩展跨模型族验证与基于 tree-sitter 的多语言静态冷启动。"),
        ],
        size=14.2,
        gap=12,
        line_spacing=1.32,
    )

    add_rect(s10, 0.65, 5.15, 12.03, 1.55, fc=C_SOFT_NAVY, ec=C_NAVY, lw=1.0)
    add_text(s10, 0.90, 5.28, 11.5, 0.36, "开源代码、论文与 190 次实验数据全部公开可复现", size=14.0, color=C_NAVY, bold=True)
    add_text(
        s10,
        0.90,
        5.70,
        11.5,
        0.92,
        "Python 工具包与原生插件：pip install repolattice   |   https://github.com/repolattice/repolattice\n"
        "5 页学术论文、脚本与原始数据：https://github.com/repolattice/research\n"
        "谢谢聆听，欢迎提问与交流！",
        size=12.5,
        color=C_INK,
        line_spacing=1.42,
    )

    prs.save(str(OUT_PPTX))
    print(f"Saved {OUT_PPTX} ({len(prs.slides)} slides)")

    # Bounds audit
    issues = 0
    for si, sl in enumerate(prs.slides, 1):
        for shp in sl.shapes:
            l = shp.left / 914400
            t = shp.top / 914400
            r = (shp.left + shp.width) / 914400
            b = (shp.top + shp.height) / 914400
            if l < -0.02 or t < -0.02 or r > SLIDE_W + 0.02 or b > SLIDE_H + 0.02:
                print(f"  WARN Slide {si}: out of bounds")
                issues += 1
    print(f"Bounds audit complete: {issues} issues across {len(prs.slides)} slides.")


if __name__ == "__main__":
    build()
