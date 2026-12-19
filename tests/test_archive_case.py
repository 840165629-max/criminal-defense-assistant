#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
archive_case 基本 smoke 测试
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from archive_case import archive_case


class TestArchiveCase(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            case_dir = Path(tmpdir) / "张三涉嫌盗窃案材料"
            (case_dir / "00_案件总览").mkdir(parents=True)
            (case_dir / "01_分析草稿").mkdir(parents=True)
            (case_dir / "02_正式文书").mkdir(parents=True)
            (case_dir / "02_正式文书" / "20240101_辩护词.docx").write_text("test", encoding="utf-8")
            (case_dir / "00_案件总览" / "00_案件总览.md").write_text("# 总览", encoding="utf-8")

            archive_path, zip_path, copy_dir = archive_case(str(case_dir))
            self.assertTrue(archive_path.exists())
            self.assertTrue(zip_path.exists())
            text = archive_path.read_text(encoding="utf-8")
            self.assertIn("归档清单", text)


if __name__ == "__main__":
    unittest.main()
