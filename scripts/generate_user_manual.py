#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成可视化的刑事辩护助手使用说明手册（Word版）
包含封面、目录、核心功能/竞争力/研发团队说明及封底
"""

import sys
from pathlib import Path
from datetime import datetime

try:
    from docx import Document
    from docx.shared import Pt, Inches, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn
except ImportError as e:
    print("缺少 python-docx，请安装: pip install python-docx")
    raise SystemExit(1) from e


OUTPUT_PATH = Path.home() / "Desktop" / "刑事辩护AI助手使用说明手册.docx"

def set_run_font(run, font_name="宋体", size=15, bold=False, color=None):
    font = run.font
    font.name = font_name
    font.size = Pt(size)
    font.bold = bold
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)
    if color:
        font.color.rgb = color

def add_heading_custom(doc, text, level=1):
    """添加自定义标题"""
    p = doc.add_paragraph()
    if level == 1:
        run = p.add_run(text)
        set_run_font(run, font_name="黑体", size=22, bold=True)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif level == 2:
        run = p.add_run(text)
        set_run_font(run, font_name="黑体", size=16, bold=True, color=RGBColor(0x1a, 0x23, 0x7e))
    else:
        run = p.add_run(text)
        set_run_font(run, font_name="黑体", size=14, bold=True)
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(12)
    return p

def add_para(doc, text, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, indent=True):
    p = doc.add_paragraph()
    run = p.add_run(text)
    set_run_font(run, bold=bold)
    p.alignment = align
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(28)
    p.paragraph_format.space_after = Pt(6)
    return p

def add_bullet(doc, text, bold=False):
    p = doc.add_paragraph(style='List Bullet')
    run = p.add_run(text)
    set_run_font(run, bold=bold)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(28)
    p.paragraph_format.left_indent = Cm(1.0)
    p.paragraph_format.first_line_indent = Cm(-0.3)
    return p

def add_cover(doc):
    # 顶部留出空间
    for _ in range(4):
        doc.add_paragraph()
    
    # 律所名称
    p = doc.add_paragraph()
    run = p.add_run("北京天驰君泰（杭州）律师事务所")
    set_run_font(run, font_name="黑体", size=26, bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(40)
    
    # 手册主标题
    p = doc.add_paragraph()
    run = p.add_run("刑事辩护AI助手")
    set_run_font(run, font_name="黑体", size=36, bold=True, color=RGBColor(0x1a, 0x23, 0x7e))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(18)
    
    p = doc.add_paragraph()
    run = p.add_run("使用说明手册")
    set_run_font(run, font_name="华文楷体", size=28, bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(80)
    
    # 版本信息
    p = doc.add_paragraph()
    run = p.add_run(f"版本：v3.0\n日期：{datetime.now().strftime('%Y年%m月%d日')}")
    set_run_font(run, font_name="宋体", size=14)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(28)
    
    doc.add_page_break()

def add_toc_page(doc):
    add_heading_custom(doc, "目  录", level=1)
    toc_items = [
        ("第一章  产品概述与核心竞争力", 1),
        ("    1.1 产品定位", 2),
        ("    1.2 六大核心竞争力", 2),
        ("第二章  Agent功能架构与处理逻辑", 1),
        ("    2.1 功能全景图", 2),
        ("    2.2 核心处理逻辑", 2),
        ("    2.3 智能阅卷系统详解", 2),
        ("    2.4 文书生成流水线", 2),
        ("第三章  研发团队与技术架构", 1),
        ("    3.1 研发团队", 2),
        ("    3.2 技术底座", 2),
        ("    3.3 数据安全保障", 2),
        ("第四章  快速上手指南", 1),
        ("    4.1 安装部署", 2),
        ("    4.2 典型工作流示例", 2),
        ("    4.3 命令速查", 2),
        ("封底", 1),
    ]
    for text, level in toc_items:
        p = doc.add_paragraph()
        run = p.add_run(text)
        if level == 1:
            set_run_font(run, font_name="黑体", size=15, bold=True)
        else:
            set_run_font(run, font_name="宋体", size=14)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(32)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.first_line_indent = Cm(0)
    doc.add_page_break()

def add_chapter1(doc):
    add_heading_custom(doc, "第一章  产品概述与核心竞争力", level=1)
    
    add_heading_custom(doc, "1.1 产品定位", level=2)
    add_para(doc, "刑事辩护AI助手是专为执业刑事辩护律师打造的全流程智能化办案系统。系统以「直接生成可提交的Word文书」为最终目标，深度融合刑法教义学、刑事证据审查方法论与人工智能自然语言处理技术，覆盖从接案委托、阅卷分析、策略制定到出庭辩护的完整生命周期。")
    add_para(doc, "本系统由北京天驰君泰（杭州）律师事务所胡枢鹏律师主导设计，基于288+单元测试验证的代码库支撑，确保输出结果的专业性、稳定性与可复现性。")
    
    add_heading_custom(doc, "1.2 六大核心竞争力", level=2)
    add_para(doc, "与市面上通用的法律AI工具相比，本系统的差异化优势体现在以下六个维度：", bold=True)
    
    items = [
        ("文书即战力", "所有法律文书直接输出 .docx 格式，统一套用标准页眉页脚模板，无需二次排版即可打印提交。"),
        ("阅卷自动化", "支持批量OCR识别卷宗，自动分析银行流水、发票、讯问笔录、鉴定意见，并生成结构化审查报告。"),
        ("证据矛盾智能标红", "构建全案时间轴与人物关系图谱，自动检测时空冲突、程序倒置、疲劳审讯等程序违法点。"),
        ("质证意见一键生成", "将阅卷发现的程序瑕疵和事实矛盾，自动映射为标准化的质证意见段落，直接写入《质证意见书》。"),
        ("强制检索+质检双保险", "每份文书生成前强制进行元典+中国法律资源库法规+类案双检索，生成前自动质检阻断格式错误和失效法条引用。"),
        ("本地数据安全", "卷宗信息支持本地AES加密存储，非正式文书支持敏感信息自动脱敏，全流程数据不出本地。"),
    ]
    for title, desc in items:
        p = doc.add_paragraph()
        run = p.add_run(f"● {title}：")
        set_run_font(run, bold=True, size=15)
        run = p.add_run(desc)
        set_run_font(run, size=15)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(28)
        p.paragraph_format.first_line_indent = Cm(0.74)
        p.paragraph_format.space_after = Pt(6)
    doc.add_page_break()

def add_chapter2(doc):
    add_heading_custom(doc, "第二章  Agent功能架构与处理逻辑", level=1)
    
    add_heading_custom(doc, "2.1 功能全景图", level=2)
    add_para(doc, "系统由五大子系统、48个Python脚本、288项单元测试构成，形成完整的刑事辩护智能闭环：")
    
    # 表格
    table = doc.add_table(rows=1, cols=3)
    table.style = 'Light Grid Accent 1'
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "子系统"
    hdr_cells[1].text = "核心功能"
    hdr_cells[2].text = "代表模块"
    rows_data = [
        ("案件管理子系统", "工作区初始化、案件记忆、文书归档、版本比对", "M00 / M15"),
        ("智能阅卷子系统", "OCR识别、银行流水/发票/笔录/鉴定审查、时间轴/关系图谱", "M01 / M14"),
        ("策略生成子系统", "三段论分析、类案检索、量刑预测、法官画像", "M02 / M18 / M22"),
        ("文书生成子系统", "辩护词、质证意见、法律意见书、上诉状等Word直接生成", "M05-M12"),
        ("质控安全子系统", "自动质检、法规时效校验、敏感信息脱密、本地加密", "M20 / 合规防火墙"),
    ]
    for rtext, func, mod in rows_data:
        row_cells = table.add_row().cells
        row_cells[0].text = rtext
        row_cells[1].text = func
        row_cells[2].text = mod
        for cell in row_cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(12)
                    run.font.name = '宋体'
                    run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
    
    doc.add_paragraph()
    
    add_heading_custom(doc, "2.2 核心处理逻辑", level=2)
    add_para(doc, "Agent的处理逻辑严格遵循「检索先行、质检兜底、格式统一」的铁律，任何法律文书在到达用户手中之前，都必须经过如下流水线：")
    
    logic_lines = [
        "步骤1：案情要素提取 → 识别嫌疑人、罪名、阶段、办案单位",
        "步骤2：强制双检索 → 同时调用元典法规检索 + 类案案例检索",
        "步骤3：策略构建 → 基于三阶层犯罪构成要件与证据审查方法论输出辩护策略",
        "步骤4：Markdown草稿生成 → 结构化内容输出，供律师确认",
        "步骤5：自动质检 → 校验格式规范、抬头完整性、法条时效性、逻辑一致性",
        "步骤6：Word生成 → 套用统一模板，输出可直接打印提交的 .docx 文档",
        "步骤7：归档更新 → 自动更新案件总览与文书清单",
    ]
    for line in logic_lines:
        add_bullet(doc, line)
    
    add_heading_custom(doc, "2.3 智能阅卷系统详解", level=2)
    add_para(doc, "智能阅卷是本系统的技术制高点。通过OCR批量识别后，系统内置自动路由机制，根据文本特征将证据分发至对应专项分析器：")
    add_bullet(doc, "银行流水分析器：交易统计、收支图表、大额交易筛选、对手方网络图")
    add_bullet(doc, "发票分析器：结构化提取、重复发票检测、连号串号分析")
    add_bullet(doc, "讯问笔录分析器：侦查员时间冲突、疲劳审讯（>12h标黄，>24h标红）、非法讯问地点标记")
    add_bullet(doc, "鉴定意见分析器：资质审查、方法有效性校验、检材保管链断裂检测、时序倒置标红")
    add_para(doc, "各分析器结果进一步汇入「全案时间轴」与「人物关系图谱」，实现证据矛盾的跨材料联动审查。")
    
    add_heading_custom(doc, "2.4 法官画像与庭审策略", level=2)
    add_para(doc, "系统新增法官画像模块，通过批量导入裁判文书，自动提取法官的辩护意见采纳率、证据态度、庭审风格与量刑偏好。在生成辩护词、质证意见书或合并开庭材料时，可自动插入「针对主审法官的庭审策略提示」，实现从「标准化辩护」到「精准化对抗」的升级。")
    doc.add_page_break()

def add_chapter3(doc):
    add_heading_custom(doc, "第三章  研发团队与技术架构", level=1)
    
    add_heading_custom(doc, "3.1 研发团队", level=2)
    add_para(doc, "本系统采用「律师主导产品逻辑 + AI工程师实现代码工程化」的研产一体模式：")
    
    team = [
        ("产品负责人 / 首席法律顾问", "胡枢鹏律师", "北京天驰君泰（杭州）律师事务所执业律师，执业证号：13301201710591137。系统全部功能模块、文书模板、检索规则与质证模板均基于其实务经验设计。"),
        ("AI工程团队", "Kimi Code CLI Agent", "负责代码实现、架构优化与单元测试维护。系统历经三次大规模架构升级，代码库由最初的单一脚本演进为48个模块、近18000行Python代码的可维护工程体系。"),
    ]
    for role, name, desc in team:
        p = doc.add_paragraph()
        run = p.add_run(f"{role}：{name}\n")
        set_run_font(run, bold=True, size=15)
        run = p.add_run(desc)
        set_run_font(run, size=15)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(28)
        p.paragraph_format.first_line_indent = Cm(0.74)
        p.paragraph_format.space_after = Pt(12)
    
    add_heading_custom(doc, "3.2 技术底座", level=2)
    add_para(doc, "系统以Python 3.10为核心开发语言，关键技术栈包括：")
    bullets = [
        "文档生成：python-docx（Word格式精准控制，页眉页脚、目录、封面一键生成）",
        "数据可视化：matplotlib（银行流水/量刑计算图表）、networkx + pyvis（人物关系网络图）",
        "OCR与视频分析：pytesseract、OpenCV、imageio-ffmpeg（监控视频关键帧自动提取与OCR）",
        "数据库：SQLite（案件记忆库、法官画像库、本地法规双库）",
        "自然语言处理：自研规则引擎 + TF-IDF本地类案检索（无需调用外部大模型API，保障数据安全）",
    ]
    for b in bullets:
        add_bullet(doc, b)
    
    add_heading_custom(doc, "3.3 数据安全保障", level=2)
    add_para(doc, "系统通过三重机制确保案件数据安全：")
    add_bullet(doc, "本地存储优先：所有案件文件默认保存在用户本地桌面工作区，不强制上传云端")
    add_bullet(doc, "AES加密：支持对敏感卷宗和SQLite数据库进行本地AES加密")
    add_bullet(doc, "敏感信息脱敏：身份证号、手机号、银行卡号、邮箱、姓名等支持一键脱敏，适用于团队内部讨论稿")
    doc.add_page_break()

def add_chapter4(doc):
    add_heading_custom(doc, "第四章  快速上手指南", level=1)
    
    add_heading_custom(doc, "4.1 安装部署", level=2)
    add_para(doc, "进入技能目录，执行一键安装脚本即可：")
    p = doc.add_paragraph()
    run = p.add_run("cd ~/.agents/skills/criminal-defense-assistant\nchmod +x install.sh\n./install.sh")
    set_run_font(run, font_name='Courier New', size=12)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(24)
    p.paragraph_format.space_after = Pt(12)
    
    add_heading_custom(doc, "4.2 典型工作流示例", level=2)
    add_para(doc, "以一起审查起诉阶段案件为例，完整工作流如下：")
    steps = [
        "初始化工作区：python3 scripts/init_case_workspace.py --name 张三 --crime 诈骗罪",
        "前置检索：python3 scripts/pre_generation_research.py --name 张三 --crime 诈骗罪 --case-dir ~/Desktop/张三涉嫌诈骗罪案材料",
        "阅卷分析：将案卷放入 03_证据材料，调用 ocr_evidence_extractor.py、interrogation_analyzer.py 等分析器",
        "生成文书：调用 word_generator.py 生成审查起诉阶段法律意见书.docx",
        "保存归档：调用 save_formal_doc.py 保存到 02_正式文书，并自动更新案件总览",
    ]
    for idx, step in enumerate(steps, 1):
        add_bullet(doc, f"{idx}. {step}")
    
    add_heading_custom(doc, "4.3 常用命令速查", level=2)
    cmds = [
        ("运行全部测试", "python3 -m unittest discover tests -v"),
        ("批量OCR分析", "python3 scripts/ocr_evidence_extractor.py --input <dir> --output <md>"),
        ("银行流水分析", "python3 scripts/bank_statement_analyzer.py <csv> -o <docx>"),
        ("笔录时空审查", "python3 scripts/interrogation_analyzer.py <dir> -o <docx>"),
        ("生成质证意见", "python3 scripts/evidence_objection_generator.py --input-json <json> -o <docx>"),
        ("文书版本比对", "python3 scripts/compare_versions.py --old <docx> --new <docx>"),
    ]
    table = doc.add_table(rows=1, cols=2)
    table.style = 'Light Grid Accent 1'
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "任务"
    hdr_cells[1].text = "命令"
    for task, cmd in cmds:
        row_cells = table.add_row().cells
        row_cells[0].text = task
        row_cells[1].text = cmd
        for cell in row_cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(11)
                    run.font.name = '宋体'
                    run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
    doc.add_page_break()

def add_back_cover(doc):
    for _ in range(6):
        doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run("本手册由刑事辩护AI助手自动生成，并根据系统版本持续更新。")
    set_run_font(run, font_name="华文楷体", size=16, bold=False, color=RGBColor(0x66, 0x66, 0x66))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run("北京天驰君泰（杭州）律师事务所 · 胡枢鹏律师团队")
    set_run_font(run, font_name="宋体", size=14, color=RGBColor(0x66, 0x66, 0x66))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

def main():
    doc = Document()
    
    # 页面设置
    sections = doc.sections
    for section in sections:
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(3.17)
        section.right_margin = Cm(3.17)
    
    add_cover(doc)
    add_toc_page(doc)
    add_chapter1(doc)
    add_chapter2(doc)
    add_chapter3(doc)
    add_chapter4(doc)
    add_back_cover(doc)
    
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUTPUT_PATH))
    print(f"✅ 使用说明手册已生成：{OUTPUT_PATH}")

if __name__ == "__main__":
    main()
