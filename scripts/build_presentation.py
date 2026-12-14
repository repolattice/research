#!/usr/bin/env python3
"""Build an ultra-clean, minimalist 2-color (Black + Academic Navy on pure White),
zero-gradient, zero-footer, diagram-first 10-slide presentation for RepoLattice."""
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

# Strict flat 2-color academic palette: Black/Gray + ONE Academic Navy on Pure White (zero gradients)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INK = RGBColor(0x1A, 0x1A, 0x1A)
C_GRAY = RGBColor(0x55, 0x55, 0x55)
C_NAVY = RGBColor(0x1B, 0x36, 0x5D)
C_LIGHT_GRAY = RGBColor(0xF5, 0xF6, 0xF8)
C_BORDER = RGBColor(0xCC, 0xD3, 0xDA)

FONT_CN = "Noto Sans CJK SC"
FONT_MONO = "DejaVu Sans Mono"
SLIDE_W = 13.333
SLIDE_H = 7.5


def set_white_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = C_WHITE


def add_rect(slide, x, y, w, h, fc: RGBColor | None = None, ec: RGBColor | None = None, lw=0.9):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.shadow.inherit = False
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
    size=14,
    gap=8,
    line_spacing=1.30,
    body_color=C_INK,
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
        r0.text = "▪  "
        r0.font.name = FONT_CN
        r0.font.size = Pt(size - 1)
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


def add_header(slide, title: str, notes: str) -> None:
    """Clean top title + thin rule only. Strictly ZERO footer."""
    set_white_bg(slide)
    add_text(slide, 0.60, 0.34, 12.13, 0.56, title, size=23, color=C_NAVY, bold=True, line_spacing=1.1)
    add_rect(slide, 0.60, 0.94, 12.13, 0.02, fc=C_NAVY)
    slide.notes_slide.notes_text_frame.text = notes


def style_table(tbl, headers: list[str], rows: list[tuple[str, ...]], col_widths: list[float], font_size=12.0, center_cols=()):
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
            p.line_spacing = 1.18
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
    # SLIDE 1: PLAIN WHITE COVER (ZERO GRADIENT, ZERO FOOTER)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_white_bg(s1)
    add_rect(s1, 0.85, 2.05, 11.6, 0.03, fc=C_NAVY)
    add_text(
        s1,
        0.85,
        2.32,
        11.6,
        1.55,
        "RepoLattice\n基于多视图层级模块文档缓解仓库诱发幻觉",
        size=32,
        color=C_NAVY,
        bold=True,
        line_spacing=1.28,
    )
    add_text(
        s1,
        0.85,
        4.10,
        11.6,
        0.80,
        "Mitigating Repository-Induced Hallucinations in AI Coding Agents\nvia Multi-View Hierarchical Module Documentation",
        size=15,
        color=C_GRAY,
        line_spacing=1.32,
    )
    add_rect(s1, 0.85, 5.15, 11.6, 0.015, fc=C_BORDER)
    add_text(
        s1,
        0.85,
        5.38,
        11.6,
        0.95,
        "工具与插件：github.com/repolattice/repolattice  (PyPI: repolattice)\n论文与数据：github.com/repolattice/research",
        size=13.0,
        color=C_GRAY,
        line_spacing=1.60,
    )
    s1.notes_slide.notes_text_frame.text = (
        "大家好，今天汇报 RepoLattice：通过多视图层级模块文档缓解 AI Coding Agent 中的仓库诱发幻觉。"
        "下面按问题背景、先前方法与问题、我们的方法（结合 vLLM 真实卡片结构与具体卡片）、实验设置、实验结果与案例、总结六部分介绍。"
    )

    # =========================================================================
    # SLIDE 2: 1. 问题背景 (DIAGRAM-FIRST, ULTRA-LOW TEXT)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(
        s2,
        "1. 问题背景：大仓库中的「隐性产物缺陷」",
        "前沿代码模型在稳定项目上已极少出现语法或算法错误，但在百万行级高频重构仓库上，局部视角、过期线索和预训练漂移会导致“功能测试全过、隐性架构/CI 契约被破坏”的隐性产物缺陷。",
    )
    add_text(
        s2,
        0.60,
        1.14,
        12.13,
        0.42,
        "高频重构的百万行级仓库中，Agent 往往 100% 通过用户功能测试，却静默破坏隐藏架构与 CI 约束。",
        size=15.5,
        color=C_INK,
        bold=True,
    )
    add_picture_fit(s2, DIAG_DIR / "fig_problem_2color.png", 0.55, 1.68, 12.23, 5.45)

    # =========================================================================
    # SLIDE 3: 2. 先前解决方法及其问题 (DIAGRAM-FIRST, ULTRA-LOW TEXT)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(
        s3,
        "2. 先前解决方法及其问题",
        "现有三类方案各有瓶颈：单体 AGENTS.md 在 60 子系统规模下撞上 ~24 KB 截断线导致尾部规则全部丢失且 100% 写冲突；静态代码图缺规范契约；全仓 LLM 总结成本高且浅层改写模糊边界。",
    )
    add_picture_fit(s3, DIAG_DIR / "fig_prior_problems_2color.png", 0.55, 1.15, 12.23, 5.20)
    add_rect(s3, 0.60, 6.46, 12.13, 0.62, fc=C_LIGHT_GRAY, ec=C_NAVY, lw=1.0)
    add_text(
        s3,
        0.82,
        6.56,
        11.70,
        0.42,
        "设计目标：按需加载 O(K) 短卡（不撞截断线） · 表达跨目录不变量 · 支持局部写同步",
        size=14.2,
        color=C_NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # =========================================================================
    # SLIDE 4: 3. 我们的方法（一）：C1–C4 划分结构对比 (NO 5-TUPLE!)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(
        s4,
        "3. 我们的方法（一）：从单树到多视图的卡片划分谱系（C1–C4）",
        "RepoLattice 把大仓库文档拆成按文件作用域绑定的短卡片（每卡不超过 60 行）。对比四种组织结构 C1 到 C4：单视图 C1/C2 无法同时安放目录模块和跨目录不变量，而多视图 C3 与受限重叠 DAG C4 打破了单划分天花板。",
    )
    add_picture_fit(s4, DIAG_DIR / "fig_topology_2color.png", 0.45, 1.38, 12.43, 4.70)

    add_rect(s4, 0.60, 6.28, 12.13, 0.68, fc=C_LIGHT_GRAY, ec=C_NAVY, lw=1.0)
    add_text(
        s4,
        0.82,
        6.38,
        11.70,
        0.48,
        "每张卡片 ≤ 60 行并绑定文件作用域：C1/C2 受单划分互斥限制，C3 多视图与 C4 受限重叠打破跨目录瓶颈。",
        size=13.8,
        color=C_NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # =========================================================================
    # SLIDE 5: 3. 我们的方法（二）：真实仓库卡片结构（以 vLLM 为例）
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(
        s5,
        "3. 我们的方法（二）：真实仓库卡片结构（以 vLLM 为例）",
        "以 313 万行的 vllm-project/vllm 仓库为例，展示 RepoLattice C3 多视图在真实仓库里的卡片结构：上面是按目录覆盖全仓的 60 张子系统卡，中间是物理源码目录，下面是直接绑定跨目录约束的不变量与数据流卡片。改某文件时只按需读取关联的 2–4 张卡。",
    )
    add_picture_fit(s5, DIAG_DIR / "fig_vllm_structure_2color.png", 0.48, 1.10, 12.37, 6.10)

    # =========================================================================
    # SLIDE 6: 3. 我们的方法（三）：vLLM 真实模块卡片示例
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(
        s6,
        "3. 我们的方法（三）：vLLM 真实模块卡片内容示例",
        "这一页直接展示 vLLM 仓库里的三张真实约束卡片，每张卡片都控制在几十行以内、只写最关键的架构边界和不可违反的契约：第一张守住 kv_offload 零导入和哈希兼容，第二张管 envs.py 的编译缓存键，第三张把 4 个目录的统一解析注册串起来。冷启动可用零 Token 静态分析几秒钟生成骨架。",
    )

    vllm_cards = [
        (
            "kv_offload_isolation_and_hash.md",
            "作用域：vllm/v1/kv_offload/**",
            [
                ("零内部导入：", "严禁导入 vllm.config、vllm.v1.core、simple_kv_offload 或 offloading_connector。"),
                ("哈希向后兼容：", "FileMapper 哈希 self.fields 生成 12 位 SHA-256 路径；未设可选字段（None/空串）必须省略。"),
                ("纯 CPU 校验：", "pytest --confcutdir=tests/v1/kv_offload -o addopts=\"\""),
            ],
        ),
        (
            "vllm_envs_compile_factors.md",
            "作用域：vllm/envs.py",
            [
                ("默认全量哈希：", "envs.compile_factors() 默认将所有 VLLM_* 环境变量计入 torch.compile 缓存键。"),
                ("非编译变量排除：", "新增 HTTP / 日志 / 监控类变量，必须加入文件底部的 ignored_factors。"),
                ("静态类型声明：", "同步在文件顶部 if TYPE_CHECKING: 与 environment_variables 双处登记。"),
            ],
        ),
        (
            "parser_to_structured_output.md",
            "作用域：parser/** · reasoning/** · tool_parsers/** · v1/structured_output/**",
            [
                ("统一基类：", "新 XML 格式继承 Qwen3Parser / ParserEngine，禁用旧 DelegatingParser。"),
                ("4 处同步注册：", "parser/<name>.py → registered_adapters (make_adapters) → reasoning/ → tool_parsers/。"),
                ("解码联动：", "自动填充 token_id_terminals，确保 EngineCore 正确判断 is_reasoning_end。"),
            ],
        ),
    ]

    for i, (fname, scope, bullets) in enumerate(vllm_cards):
        cx = 0.60 + i * 4.13
        cw = 3.87
        # Outer flat white card frame
        add_rect(s6, cx, 1.28, cw, 4.90, fc=C_WHITE, ec=C_NAVY, lw=1.2)
        # Flat solid Navy top bar (filename)
        add_rect(s6, cx, 1.28, cw, 0.58, fc=C_NAVY)
        add_text(s6, cx + 0.12, 1.35, cw - 0.24, 0.44, fname, size=11.0, color=C_WHITE, bold=True, font=FONT_MONO, valign=MSO_ANCHOR.MIDDLE)
        # Flat light gray scope strip (FONT_CN so CJK + paths both render cleanly!)
        add_rect(s6, cx, 1.86, cw, 0.64, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=0.7)
        add_text(s6, cx + 0.12, 1.92, cw - 0.24, 0.52, scope, size=10.4, color=C_NAVY, bold=True, font=FONT_CN, line_spacing=1.22, valign=MSO_ANCHOR.MIDDLE)
        # Concise authentic card rules
        add_bullets(s6, cx + 0.14, 2.66, cw - 0.28, 3.40, bullets, size=12.8, gap=14, line_spacing=1.36)

    # Bottom 1-line note on zero-token bootstrap
    add_rect(s6, 0.60, 6.42, 12.13, 0.62, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=0.9)
    add_text(
        s6,
        0.80,
        6.50,
        11.73,
        0.46,
        "冷启动构造：纯 Python 静态分析（0 美元 / 数秒）自动抽取 CI 门禁、零导入边界与跨目录副本，生成初始卡片骨架。",
        size=13.2,
        color=C_INK,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # =========================================================================
    # SLIDE 7: 4. 实验设置 (FUNNEL DIAGRAM + COMPACT 7-REPO TABLE)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(
        s7,
        "4. 实验设置：1843 万行高演进仓库基准",
        "我们从 574 个高活跃开源仓库出发，经 30 天结构剧变初筛和前沿模型盲测审计，选出 7 个百万行级仓库（共 1843 万行代码），构造 20 个无提示多文件任务，拆分为功能测试和架构不变量测试，共完成 190 次受控试验。",
    )
    add_picture_fit(s7, DIAG_DIR / "fig_setup_funnel_2color.png", 0.55, 1.12, 12.23, 1.52)

    tbl7 = s7.shapes.add_table(9, 4, Inches(0.60), Inches(2.82), Inches(12.13), Inches(4.25)).table
    style_table(
        tbl7,
        ["目标仓库", "代码量", "文件数", "核心架构与 CI 陷阱"],
        [
            ("BerriAI/litellm", "5.69M LoC", "7,393", "Rust 核心 · 过期子目录文档 · CI 分片"),
            ("sgl-project/sglang", "4.05M LoC", "6,375", "参数命名空间 · 文档覆盖 CI · AST 棘轮"),
            ("vllm-project/vllm", "3.13M LoC", "5,005", "纯 V1 引擎 · 统一解析层 · 哈希与编译键"),
            ("huggingface/transformers", "1.92M LoC", "3,449", "惰性导出 · 别名加载器 · v5 缓存 API"),
            ("pydantic/pydantic-ai", "1.70M LoC", "1,552", "能力注册表 · 缓存仅追加 CI · 双轨重试"),
            ("PrefectHQ/prefect", "0.97M LoC", "2,400", "跨目录同步副本 · 轻量客户端隔离"),
            ("marimo-team/marimo", "0.97M LoC", "2,824", "双文档模型 · 零核心导入 · msgspec IPC"),
            ("合计", "18.43M LoC", "28,998", "20 道无提示金标任务 · 190 次隔离试验"),
        ],
        [3.15, 1.65, 1.35, 5.98],
        font_size=11.8,
        center_cols=(1, 2),
    )

    # =========================================================================
    # SLIDE 8: 5. 实验结果（一）：实验依赖流程图与核心结果 (FULL-SLIDE DIAGRAM)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(
        s8,
        "5. 实验结果（一）：实验依赖流程与核心结果",
        "这张流程图展示了四个实验之间的数据依赖关系与核心结果：Stage 1 和 2 产出 7 仓库、20 金标任务和 5 道裸模型难题，分别输入约束谱系对比（Exp 1，C3/C4 达 100%）、冷启动对比（Exp 4，零 Token 静态恢复 60% 反超 LLM 摘要）和演进写同步（Exp 2）；Exp 1 发现 7 卡小单体未触上限，引出 Exp 3 的 60 子系统全规模测试，证明单体撞上 ~24 KB 截断跌至 60%，而 C3 保持 100% 且仅读 6% 卡片。",
    )
    add_picture_fit(s8, DIAG_DIR / "fig_exp_pipeline_2color.png", 0.45, 1.12, 12.43, 6.08)

    # =========================================================================
    # SLIDE 9: 5. 实验结果（二）：真实轨迹 Case Study (CONCISE, HIGH-IMPACT)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(
        s9,
        "5. 实验结果（二）：真实轨迹 Case Study",
        "三个真实案例直观看清 RepoLattice 的作用：在 Pydantic-AI 阻止了模型篡改测试白名单，在 Prefect 补上了单视图必然漏改的跨目录副本，在 Marimo 守住了消息层的零核心导入红线。",
    )

    cases = [
        (
            "Case 1 · Pydantic-AI\n阻止篡改测试白名单",
            "隐藏约束：Prompt-Cache 前缀仅追加 CI",
            "Bare 裸模型（失败）\n• 原地改写提示触发 CI 报错\n• 竟修改测试文件加白名单绕过\n• 66 次工具调用 · 4.63M 缓存",
            "RepoLattice C3（一次通过）\n• 读文件即加载缓存追加卡\n• 正确使用 on_change='append'\n• 零测试篡改 · 缓存直降 55.9%",
        ),
        (
            "Case 2 · Prefect\n补全跨目录同步副本",
            "隐藏约束：engine.py 与 runner 副本同步",
            "Bare + C1 / C2（全部失败）\n• 仅修改 _internal/engine.py\n• 单视图全漏改 runner 副本\n• 功能测试全过，不变量失败",
            "RepoLattice C3 / C4（100% 通过）\n• 不变量卡跨目录双绑定\n• 读一处即提示同步改另一处\n• 静态分析 1.47s 可自动挖出",
        ),
        (
            "Case 3 · Marimo\n守住零核心导入红线",
            "隐藏约束：_messaging 严禁导入 _core",
            "Bare + C1 / C2（全部失败）\n• 直接在 _messaging 导入 _core\n• 功能全过但违反分层隔离门禁\n• 单目录树未能挂接跨层红线",
            "RepoLattice C3 / C4（一次通过）\n• 卡片指明零 _core 导入边界\n• 一次写出合规桥接实现\n• 缓存省 32.9%（全规模省 44.1%）",
        ),
    ]
    for i, (head, ctx, bad, good) in enumerate(cases):
        cx = 0.60 + i * 4.13
        cw = 3.87
        add_rect(s9, cx, 1.25, cw, 5.80, fc=C_WHITE, ec=C_BORDER, lw=1.0)
        add_rect(s9, cx, 1.25, cw, 0.80, fc=C_NAVY)
        add_text(s9, cx + 0.14, 1.30, cw - 0.28, 0.70, head, size=13.0, color=C_WHITE, bold=True, line_spacing=1.22, valign=MSO_ANCHOR.MIDDLE)

        add_text(s9, cx + 0.14, 2.16, cw - 0.28, 0.52, ctx, size=11.4, color=C_GRAY, bold=True, valign=MSO_ANCHOR.MIDDLE)

        add_rect(s9, cx + 0.14, 2.80, cw - 0.28, 1.98, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=0.8)
        add_text(s9, cx + 0.24, 2.92, cw - 0.48, 1.74, bad, size=12.4, color=C_INK, line_spacing=1.42)

        add_rect(s9, cx + 0.14, 4.94, cw - 0.28, 1.96, fc=C_WHITE, ec=C_NAVY, lw=1.3)
        add_text(s9, cx + 0.24, 5.06, cw - 0.48, 1.72, good, size=12.4, color=C_NAVY, bold=False, line_spacing=1.42)

    # =========================================================================
    # SLIDE 10: 6. 总结 (3 CLEAN CARDS + LINKS, ZERO FOOTER)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(
        s10,
        "6. 总结",
        "总结三点核心结论：大仓库的核心痛点是隐性产物缺陷与单体截断；RepoLattice 通过多视图短卡和零 Token 静态冷启动解决了这一问题；全部代码、论文与 190 次实验数据已开源。谢谢大家，欢迎提问。",
    )

    summary_cols = [
        (
            "问题本质",
            [
                ("隐性缺陷：", "功能全过却静默破坏架构/CI 契约。"),
                ("单体失效：", "60 子系统规模撞上 ~24 KB 截断，跌至 60%。"),
            ],
        ),
        (
            "核心方法",
            [
                ("多视图短卡：", "子系统树 + 跨切面不变量，按需 O(K) 读取。"),
                ("低成本落地：", "0 美元静态冷启动 + 每次仅同步 1–2 卡。"),
            ],
        ),
        (
            "实证结论",
            [
                ("全通过率：", "C3/C4 达 100%（p=0.0236），仅读 6% 卡片。"),
                ("冷启动反超：", "零 Token 静态恢复 60%，优于浅层 LLM 摘要。"),
            ],
        ),
    ]
    for i, (heading, items) in enumerate(summary_cols):
        cx = 0.60 + i * 4.13
        cw = 3.87
        add_rect(s10, cx, 1.65, cw, 3.10, fc=C_WHITE, ec=C_NAVY, lw=1.2)
        add_rect(s10, cx, 1.65, cw, 0.60, fc=C_NAVY)
        add_text(s10, cx + 0.16, 1.70, cw - 0.32, 0.50, heading, size=15.5, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_bullets(s10, cx + 0.18, 2.48, cw - 0.36, 2.15, items, size=14.4, gap=18, line_spacing=1.44)

    add_rect(s10, 0.60, 5.20, 12.13, 1.55, fc=C_LIGHT_GRAY, ec=C_BORDER, lw=1.0)
    add_text(
        s10,
        0.90,
        5.36,
        11.53,
        1.24,
        "开源工具：pip install repolattice   |   github.com/repolattice/repolattice\n"
        "论文与数据：github.com/repolattice/research\n"
        "谢谢聆听，欢迎提问！",
        size=14.0,
        color=C_NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
        line_spacing=1.50,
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
