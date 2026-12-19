#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trial_presentation_generator 证据质证可视化演示稿生成器单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.trial_presentation_generator import (
    _extract_case_title,
    collect_assets,
    generate_markdown_presentation,
    process_directory,
)


class TestExtractCaseTitle(unittest.TestCase):
    def test_from_text(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "文书.md"
            p.write_text("张三涉嫌盗窃罪一案\n侦查阶段", encoding="utf-8")
            title = _extract_case_title(tmpdir)
            self.assertEqual(title, "张三涉嫌盗窃罪")

    def test_fallback_dirname(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            title = _extract_case_title(tmpdir)
            self.assertEqual(title, Path(tmpdir).name)


class TestCollectAssets(unittest.TestCase):
    def test_collect(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / "人物关系图谱报告.png").write_bytes(b"png")
            (Path(tmpdir) / "笔录时空审查报告.md").write_text("# 笔录", encoding="utf-8")
            assets = collect_assets(tmpdir)
            self.assertEqual(len(assets["人物关系图谱"]), 1)
            self.assertEqual(len(assets["讯问笔录审查"]), 1)


class TestGenerateMarkdownPresentation(unittest.TestCase):
    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "demo.md"
            assets = {t["title"]: [] for t in [
                {"title": "人物关系图谱", "keywords": [], "exts": set(), "description": ""},
            ]}
            content = generate_markdown_presentation(assets, "测试案", str(path))
            self.assertIn("证据质证可视化演示稿", content)
            self.assertIn("未在输入目录中检测到", content)
            self.assertTrue(path.exists())

    def test_with_assets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "demo.md"
            assets = {
                "人物关系图谱": [str(Path(tmpdir) / "人物关系图谱报告.png")],
            }
            content = generate_markdown_presentation(assets, "测试案", str(path))
            self.assertIn("人物关系图谱", content)
            self.assertIn("1. 人物关系图谱", content)
            self.assertTrue(path.exists())
class TestWordReport(unittest.TestCase):
    def test_save_word_report(self):
        import tempfile
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
        from word_exporter import save_word_report
        md = "# 测试报告\n\n这是正文内容。\n"
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "test.docx"
            result = save_word_report(md, str(out))
            self.assertTrue(Path(result).exists())
            self.assertEqual(Path(result).suffix, ".docx")
