#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compliance_guard 合规性防火墙单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.compliance_guard import (
    check_prerequisites, inject_disclaimer_to_markdown,
    log_action, ensure_db, DISCLAIMER_TEXT, DB_PATH
)


class TestComplianceGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import scripts.compliance_guard as cg
        cls._orig_db = cg.DB_PATH
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.temp_db = Path(cls.temp_dir.name) / "test_compliance.db"
        cg.DB_PATH = cls.temp_db
        ensure_db()

    @classmethod
    def tearDownClass(cls):
        import scripts.compliance_guard as cg
        cg.DB_PATH = cls._orig_db
        cls.temp_dir.cleanup()

    def test_check_prerequisites_pass(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            f.write("测试草稿")
            draft = f.name
        errors, warnings = check_prerequisites(draft, has_researched=True, has_validated=True)
        os.unlink(draft)
        self.assertEqual(len(errors), 0)
        self.assertEqual(len(warnings), 0)

    def test_check_prerequisites_missing_draft(self):
        errors, warnings = check_prerequisites("/not/exist.md")
        self.assertEqual(len(errors), 1)

    def test_inject_disclaimer(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            f.write("这是正文。")
            draft = f.name
        result = inject_disclaimer_to_markdown(draft)
        os.unlink(draft)
        self.assertIn(DISCLAIMER_TEXT, result)

    def test_no_duplicate_disclaimer(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            f.write(f"这是正文。{DISCLAIMER_TEXT}")
            draft = f.name
        result = inject_disclaimer_to_markdown(draft)
        os.unlink(draft)
        # 只出现一次
        self.assertEqual(result.count(DISCLAIMER_TEXT), 1)

    def test_log_action(self):
        log_action("test_action", "张三", "诈骗罪", "辩护词", "allowed", "测试日志")
        import sqlite3
        import scripts.compliance_guard as cg
        conn = sqlite3.connect(str(cg.DB_PATH))
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM compliance_logs WHERE action='test_action' ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[4], "辩护词")


if __name__ == '__main__':
    unittest.main()
