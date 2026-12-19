#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文书版本对比工具
对比两版 Word 文档的差异，输出 Markdown 报告或带高亮的 Word 文档。
"""

import argparse
import difflib
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.shared import RGBColor
except ImportError:
    print("错误：缺少 python-docx 库，请安装：pip install python-docx")
    sys.exit(1)


def extract_paragraphs(doc_path):
    """提取 Word 文档中的段落文本列表（过滤空行）"""
    doc = Document(doc_path)
    paragraphs = []
    for p in doc.paragraphs:
        text = p.text.strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def generate_markdown_diff(old_texts, new_texts, old_name="旧版", new_name="新版"):
    """生成 Markdown 格式的对比报告"""
    diff = difflib.unified_diff(old_texts, new_texts, fromfile=old_name, tofile=new_name, lineterm="")
    lines = list(diff)

    md_lines = [
        "# 文书版本对比报告",
        "",
        f"**旧版**：{old_name}",
        f"**新版**：{new_name}",
        "",
        "## 差异详情",
        "",
        "| 类型 | 内容 |",
        "|:---|:---|",
    ]

    for line in lines[2:]:  # 跳过文件头
        if line.startswith("+") and not line.startswith("+++"):
            content = line[1:].strip()
            if content:
                md_lines.append(f"| ✅ 新增 | {content} |")
        elif line.startswith("-") and not line.startswith("---"):
            content = line[1:].strip()
            if content:
                md_lines.append(f"| ❌ 删除 | {content} |")

    if len(md_lines) <= 8:
        md_lines.append("| - | 未发现文本层面的段落差异（可能是格式微调） |")

    # 统计
    added = sum(1 for l in lines if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in lines if l.startswith("-") and not l.startswith("---"))
    md_lines.extend([
        "",
        "## 统计",
        "",
        f"- 新增段落/句子：{added} 处",
        f"- 删除段落/句子：{removed} 处",
        "",
        "*注：本报告基于纯文本段落对比生成，不反映字体、字号、页眉页脚等格式变更。*",
    ])
    return "\n".join(md_lines)


def generate_word_diff(old_texts, new_texts, output_path):
    """生成带颜色高亮的 Word 对比文档"""
    doc = Document()
    doc.add_heading("文书版本对比报告", level=1)

    sm = difflib.SequenceMatcher(None, old_texts, new_texts)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for text in old_texts[i1:i2]:
                p = doc.add_paragraph(text)
        elif tag == "delete":
            for text in old_texts[i1:i2]:
                p = doc.add_paragraph(f"[删除] {text}")
                for run in p.runs:
                    run.font.color.rgb = RGBColor(0xFF, 0x00, 0x00)
        elif tag == "insert":
            for text in new_texts[j1:j2]:
                p = doc.add_paragraph(f"[新增] {text}")
                for run in p.runs:
                    run.font.color.rgb = RGBColor(0x00, 0x80, 0x00)
        elif tag == "replace":
            for text in old_texts[i1:i2]:
                p = doc.add_paragraph(f"[删除] {text}")
                for run in p.runs:
                    run.font.color.rgb = RGBColor(0xFF, 0x00, 0x00)
            for text in new_texts[j1:j2]:
                p = doc.add_paragraph(f"[新增] {text}")
                for run in p.runs:
                    run.font.color.rgb = RGBColor(0x00, 0x80, 0x00)

    doc.add_paragraph()
    p = doc.add_paragraph("注：本报告基于纯文本段落对比生成，不反映字体、字号、页眉页脚等格式变更。")
    p.runs[0].font.italic = True

    doc.save(output_path)


def main():
    parser = argparse.ArgumentParser(description="文书版本对比工具")
    parser.add_argument("--old", "-o", required=True, help="旧版 Word 文档路径")
    parser.add_argument("--new", "-n", required=True, help="新版 Word 文档路径")
    parser.add_argument("--output", "-out", help="输出路径（默认输出到桌面）")
    parser.add_argument("--format", "-f", choices=["md", "docx", "both"], default="both", help="输出格式")
    args = parser.parse_args()

    old_path = Path(args.old).expanduser()
    new_path = Path(args.new).expanduser()

    if not old_path.exists():
        print(f"错误：旧版文件不存在 {old_path}")
        sys.exit(1)
    if not new_path.exists():
        print(f"错误：新版文件不存在 {new_path}")
        sys.exit(1)

    old_texts = extract_paragraphs(str(old_path))
    new_texts = extract_paragraphs(str(new_path))

    if args.output:
        output_base = Path(args.output).expanduser()
    else:
        desktop = Path.home() / "Desktop"
        output_base = desktop / f"版本对比_{old_path.stem}_vs_{new_path.stem}"

    if args.format in ("md", "both"):
        md_path = str(output_base) + ".md"
        md_content = generate_markdown_diff(old_texts, new_texts, old_path.name, new_path.name)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"✅ Markdown 对比报告已保存：{md_path}")

    if args.format in ("docx", "both"):
        docx_path = str(output_base) + ".docx"
        generate_word_diff(old_texts, new_texts, docx_path)
        print(f"✅ Word 对比文档已保存：{docx_path}")


if __name__ == "__main__":
    main()
