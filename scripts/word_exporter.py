#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刑事辩护助手 — Word 报告导出统一封装
替代散落在各脚本中的 `_save_word_report` 重复代码。
统一使用直接导入模式，废弃 subprocess 调用 word_generator。
"""

import os
import sys
from pathlib import Path

from common import setup_imports

setup_imports()
from word_generator import LegalDocumentGenerator


def save_word_report(
    md_content: str,
    output_path,
    doc_title: str = "报告",
    suspect_name: str = "",
    crime_name: str = "",
    include_cover_toc: bool = True,
    skip_validation: bool = True,
):
    """
    将 Markdown 内容保存为 Word 文档。

    Args:
        md_content: Markdown 格式文本
        output_path: 输出文件路径（str 或 Path）
        doc_title: 文档类型/标题
        suspect_name: 嫌疑人姓名（注入页眉页脚）
        crime_name: 罪名（注入页眉页脚）
        include_cover_toc: 是否生成封面和目录
        skip_validation: 是否跳过模板校验

    Returns:
        输出文件的绝对路径（str）
    """
    output_path = Path(output_path)
    if output_path.suffix.lower() != ".docx":
        output_path = output_path.with_suffix(".docx")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    gen = LegalDocumentGenerator()
    orig_cwd = os.getcwd()
    try:
        os.chdir(output_path.parent)
        gen.generate_document(
            content=md_content,
            doc_type=doc_title,
            output_path=str(output_path),
            suspect_name=suspect_name,
            crime_name=crime_name,
            skip_validation=skip_validation,
            include_cover_toc=include_cover_toc,
        )
    finally:
        os.chdir(orig_cwd)

    return str(output_path)
