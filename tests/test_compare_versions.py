#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compare_versions 文书版本对比单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from docx import Document
from scripts.compare_versions import extract_paragraphs, generate_markdown_diff, generate_word_diff


class TestCompareVersions(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_path = Path(self.temp_dir.name) / "old.docx"
        self.new_path = Path(self.temp_dir.name) / "new.docx"

        doc = Document()
        doc.add_paragraph("第一段")
        doc.add_paragraph("第二段")
        doc.save(str(self.old_path))

        doc2 = Document()
        doc2.add_paragraph("第一段")
        doc2.add_paragraph("修改后的第二段")
        doc2.add_paragraph("新增的第三段")
        doc2.save(str(self.new_path))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_extract_paragraphs(self):
        texts = extract_paragraphs(str(self.old_path))
        self.assertEqual(texts, ["第一段", "第二段"])

    def test_markdown_diff(self):
        old_texts = extract_paragraphs(str(self.old_path))
        new_texts = extract_paragraphs(str(self.new_path))
        md = generate_markdown_diff(old_texts, new_texts)
        self.assertIn("✅ 新增", md)
        self.assertIn("❌ 删除", md)

    def test_word_diff(self):
        old_texts = extract_paragraphs(str(self.old_path))
        new_texts = extract_paragraphs(str(self.new_path))
        out_path = Path(self.temp_dir.name) / "diff.docx"
        generate_word_diff(old_texts, new_texts, str(out_path))
        self.assertTrue(out_path.exists())
        diff_texts = extract_paragraphs(str(out_path))
        self.assertTrue(any("[新增]" in t or "[删除]" in t for t in diff_texts))


if __name__ == '__main__':
    unittest.main()
