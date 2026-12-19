#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
batch_generate_docs 基本 smoke 测试
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from batch_generate_docs import get_unique_filename, generate_single_document


class TestBatchGenerateDocs(unittest.TestCase):
    def test_get_unique_filename(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test.docx"
            path.write_text("x")
            result = get_unique_filename(tmpdir, "test.docx")
            self.assertIn("v2", result)

    def test_generate_single_document(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            content_file = Path(tmpdir) / "input.md"
            content_file.write_text("# 测试\n\n正文", encoding="utf-8")
            output_path = Path(tmpdir) / "output.docx"
            success = generate_single_document(
                content_file, "法律意见书", "张三", "盗窃罪", output_path
            )
            self.assertTrue(success)
            self.assertTrue(output_path.exists())


if __name__ == "__main__":
    unittest.main()
