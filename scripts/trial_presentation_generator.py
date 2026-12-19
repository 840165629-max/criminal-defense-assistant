#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
证据质证可视化演示稿生成器
自动收集案件中各分析器生成的图表和报告，
组合成一份适合庭前会议或当事人沟通的 Word 演示稿。
一页一主题：人物关系 → 资金流水 → 时间轴 → 笔录问题 → 鉴定问题 → 其他证据
"""

import argparse
import re
import sys
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


# 主题定义：关键字用于匹配文件
THEMES = [
    {
        "title": "人物关系图谱",
        "keywords": ["人物关系", "关系图谱"],
        "exts": {".png", ".jpg", ".jpeg"},
        "description": "本案涉案人员及相互关系的可视化呈现。",
    },
    {
        "title": "资金流水分析",
        "keywords": ["月度收支", "对手方关系", "银行流水"],
        "exts": {".png", ".jpg", ".jpeg", ".md", ".docx"},
        "description": "银行账户交易异常、大额资金往来及对手方分析。",
    },
    {
        "title": "全案时间轴",
        "keywords": ["时间轴", "时空审查"],
        "exts": {".md", ".docx", ".png", ".jpg", ".jpeg"},
        "description": "案件关键节点的时间顺序及程序矛盾梳理。",
    },
    {
        "title": "讯问笔录审查",
        "keywords": ["笔录", "讯问", "询问"],
        "exts": {".md", ".docx"},
        "description": "讯问/询问笔录中的时空冲突、地点违法、疲劳审讯等程序问题。",
    },
    {
        "title": "鉴定意见审查",
        "keywords": ["鉴定意见", "鉴定"],
        "exts": {".md", ".docx"},
        "description": "鉴定程序、检材来源、鉴定方法及结论可靠性质证要点。",
    },
    {
        "title": "发票审查",
        "keywords": ["发票"],
        "exts": {".md", ".docx", ".png", ".jpg", ".jpeg"},
        "description": "发票真伪、开票主体、金额异常等税务证据分析。",
    },
    {
        "title": "电子数据校验",
        "keywords": ["电子数据", "完整性校验"],
        "exts": {".md", ".docx", ".png", ".jpg", ".jpeg"},
        "description": "电子证据的 MD5/SHA 完整性校验及取证程序审查。",
    },
    {
        "title": "聊天记录分析",
        "keywords": ["聊天记录", "通话记录"],
        "exts": {".md", ".docx", ".png", ".jpg", ".jpeg"},
        "description": "聊天记录中的关键对话上下文及时间/地点矛盾。",
    },
]


def _extract_case_title(input_dir):
    """从目录中的文本文件尝试提取案件名称"""
    input_dir = Path(input_dir)
    for f in sorted(input_dir.rglob("*.txt")) + sorted(input_dir.rglob("*.md")):
        text = f.read_text(encoding="utf-8")
        # 优先匹配 "XXX涉嫌YYY罪一案" 或 "XXX、YYY案"
        m = re.search(r"([^\n]{2,20}涉嫌[^\n]{2,10}罪)[一案]", text)
        if m:
            return m.group(1)
        m = re.search(r"案件名称[:：\s]*([^\n]{2,30})", text)
        if m:
            return m.group(1).strip()
    return input_dir.name


def collect_assets(input_dir):
    """扫描目录，按主题收集可视化资源"""
    input_dir = Path(input_dir).expanduser()
    assets = {t["title"]: [] for t in THEMES}
    all_files = list(input_dir.rglob("*"))

    # 按主题匹配
    for f in all_files:
        if f.is_dir():
            continue
        name = f.name
        suffix = f.suffix.lower()
        for theme in THEMES:
            if suffix not in theme["exts"]:
                continue
            if any(kw in name for kw in theme["keywords"]):
                assets[theme["title"]].append(str(f))

    # 去重并保持顺序
    for k in assets:
        seen = set()
        unique = []
        for p in assets[k]:
            if p not in seen:
                seen.add(p)
                unique.append(p)
        assets[k] = unique

    return assets


def generate_markdown_presentation(assets, case_title, output_path):
    """生成 Markdown 演示稿"""
    lines = [
        f"# {case_title} — 证据质证可视化演示稿",
        "",
        "**使用说明**：本演示稿用于庭前会议或当事人沟通，每页一个主题，重点突出。",
        "",
        "---",
        "",
    ]

    slide_num = 1
    for theme in THEMES:
        files = assets.get(theme["title"], [])
        if not files:
            continue

        lines.append(f"## {slide_num}. {theme['title']}")
        lines.append("")
        lines.append(f"{theme['description']}")
        lines.append("")

        # 插入图片（仅 PNG/JPG）
        images = [p for p in files if Path(p).suffix.lower() in {".png", ".jpg", ".jpeg"}]
        docs = [p for p in files if Path(p).suffix.lower() in {".md", ".docx"}]

        for img in images[:2]:
            # 使用相对路径（相对于输出目录）
            rel = Path(img).name
            lines.append(f"![{theme['title']}]({rel})")
            lines.append("")

        if docs:
            lines.append("**关联报告**：")
            for d in docs[:3]:
                lines.append(f"- 《{Path(d).stem}》")
            lines.append("")

        lines.append("---")
        lines.append("")
        slide_num += 1

    # 如果没有匹配到任何主题
    if slide_num == 1:
        lines.append("> 未在输入目录中检测到可演示的分析结果图表或报告。")
        lines.append("> 请先运行银行流水分析器、人物关系图谱分析器、时间轴分析器等工具生成结果。")
        lines.append("")

    lines.extend([
        "## 辩护质证要点提示",
        "",
        "1. **人物关系**：核实关系图中的身份认定是否准确，是否存在被错误归类为同案犯或证人的情况。",
        "2. **资金流水**：关注大额交易的对手方身份、交易时间是否与指控行为时间吻合，是否存在合法收入被错误计入涉案金额的情况。",
        "3. **时间轴矛盾**：重点标红的空间冲突、时序倒置、程序违法节点，是申请排除非法证据或质疑证据真实性的重要抓手。",
        "4. **笔录问题**：讯问地点合法性、单次讯问时长、侦查人员时间冲突等，均可能成为供述排除的突破口。",
        "5. **鉴定意见**：检材提取、保管、送检链条是否完整，鉴定机构和人员资质是否具备，鉴定方法是否符合国家标准。",
        "6. **其他证据**：发票、电子数据、聊天记录等证据的取证程序、完整性校验、原始载体封存情况需逐一核对。",
        "",
        "---",
        "> 本演示稿由AI自动汇总各分析器结果生成，具体质证内容请以正式质证意见和辩护词为准。",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 演示稿 Markdown 已保存: {output_path}")
    return content


def _copy_images_to_output(assets, output_dir):
    """将演示稿中引用的图片复制到输出目录，确保 Word 能正常嵌入"""
    output_dir = Path(output_dir)
    copied = []
    for files in assets.values():
        for f in files:
            path = Path(f)
            if path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
                continue
            dest = output_dir / path.name
            if not dest.exists() or dest.stat().st_size != path.stat().st_size:
                import shutil
                shutil.copy2(path, dest)
            copied.append(str(dest))
    return copied


def process_directory(input_dir, output_path=None, case_title=""):
    """处理案件目录，生成演示稿"""
    input_dir = Path(input_dir).expanduser()
    if output_path is None:
        output_path = input_dir / "证据质证可视化演示稿.docx"
    else:
        output_path = Path(output_path)

    if not case_title:
        case_title = _extract_case_title(input_dir)

    assets = collect_assets(input_dir)

    # 复制图片到输出目录
    _copy_images_to_output(assets, output_path.parent)

    md_output = output_path.with_suffix(".md")
    md_content = generate_markdown_presentation(assets, case_title, str(md_output))
    word_output = save_word_report(md_content, output_path)

    return str(md_output), word_output, assets


def main():
    parser = argparse.ArgumentParser(description="证据质证可视化演示稿生成器")
    parser.add_argument("input", help="输入案件分析结果目录")
    parser.add_argument("-o", "--output", help="输出 Word 演示稿路径")
    parser.add_argument("--title", help="案件标题（默认自动提取）")
    args = parser.parse_args()

    md_path, word_path, assets = process_directory(args.input, args.output, args.title or "")

    total_slides = sum(1 for v in assets.values() if v)
    print(f"\n演示稿生成完成：")
    print(f"  Markdown：{md_path}")
    print(f"  Word：{word_path}")
    print(f"  共包含 {total_slides} 个主题")
    for theme in THEMES:
        count = len(assets.get(theme["title"], []))
        if count:
            print(f"    - {theme['title']}：{count} 个素材")


if __name__ == "__main__":
    main()
