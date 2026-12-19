#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
personal_rag_knowledge_base 本地RAG知识库单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.personal_rag_knowledge_base import (
    _tokenize, _extract_title, _extract_snippet,
    build_index, load_index, search, search_with_snippets,
    generate_markdown_report
)


class TestTokenize(unittest.TestCase):
    def test_chinese(self):
        tokens = _tokenize("盗窃罪辩护词")
        self.assertIn("盗", tokens)
        self.assertIn("窃", tokens)
        self.assertIn("盗窃", tokens)
        self.assertIn("窃罪", tokens)

    def test_english(self):
        tokens = _tokenize("Hello world")
        self.assertIn("hello", tokens)
        self.assertIn("world", tokens)


class TestExtractTitle(unittest.TestCase):
    def test_from_markdown(self):
        text = "# 盗窃罪辩护词\n正文内容"
        title = _extract_title(text, "test.md")
        self.assertEqual(title, "盗窃罪辩护词")

    def test_from_filename(self):
        text = "\n\n"
        title = _extract_title(text, "/path/盗窃罪辩护词.md")
        self.assertEqual(title, "盗窃罪辩护词")


class TestExtractSnippet(unittest.TestCase):
    def test_basic(self):
        text = "这是一段关于盗窃罪辩护的文本。" * 20
        snippet = _extract_snippet(text, ["盗窃", "辩护"], snippet_len=50)
        self.assertIn("盗窃", snippet)


class TestBuildAndSearch(unittest.TestCase):
    def test_build_and_search(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "doc1.md"
            p.write_text("# 盗窃罪辩护词\n关于盗窃罪的从轻辩护要点。", encoding="utf-8")
            index = build_index(kb_dirs=[tmpdir], index_path=Path(tmpdir) / "index.json")
            self.assertEqual(index["N"], 1)
            results = search("盗窃罪辩护", index)
            self.assertEqual(len(results), 1)
            self.assertIn("盗窃罪辩护词", results[0]["title"])

    def test_load_index(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "doc1.md"
            p.write_text("测试文档", encoding="utf-8")
            build_index(kb_dirs=[tmpdir], index_path=Path(tmpdir) / "index.json")
            index = load_index(Path(tmpdir) / "index.json")
            self.assertIsNotNone(index)
            self.assertEqual(index["N"], 1)


class TestSearchWithSnippets(unittest.TestCase):
    def test_snippet(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "doc1.md"
            p.write_text("# 盗窃罪辩护\n本案系盗窃案件，被告人具有自首情节。", encoding="utf-8")
            index = build_index(kb_dirs=[tmpdir], index_path=Path(tmpdir) / "index.json")
            results = search_with_snippets("自首", index)
            self.assertEqual(len(results), 1)
            self.assertIn("自首", results[0]["snippet"])


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            results = [
                {"title": "测试文档", "score": 0.85, "rel_path": "test.md", "snippet": "测试片段"},
            ]
            content = generate_markdown_report("盗窃罪", results, str(path))
            self.assertIn("个人知识库检索报告", content)
            self.assertIn("测试片段", content)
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
