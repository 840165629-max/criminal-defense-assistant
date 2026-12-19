#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
case_memory 案件记忆管理单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.case_memory import (
    create_case, get_case, list_cases, update_case,
    add_document, add_milestone, ensure_db, DB_PATH
)


class TestCaseMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 使用临时数据库避免污染真实数据
        import scripts.case_memory as cm
        cls._orig_db = cm.DB_PATH
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.temp_db = Path(cls.temp_dir.name) / "test_case_memory.db"
        # Monkey-patch DB_PATH
        cm.DB_PATH = cls.temp_db
        ensure_db()

    @classmethod
    def tearDownClass(cls):
        import scripts.case_memory as cm
        cm.DB_PATH = cls._orig_db
        cls.temp_dir.cleanup()

    def test_create_and_get_case(self):
        case_id = create_case("张三", "诈骗罪", stage="审查起诉", strategy_summary="做无罪辩护")
        self.assertIsNotNone(case_id)
        case, docs, milestones = get_case("张三", "诈骗罪")
        self.assertEqual(case["suspect_name"], "张三")
        self.assertEqual(case["crime_name"], "诈骗罪")
        self.assertEqual(case["stage"], "审查起诉")
        self.assertEqual(case["strategy_summary"], "做无罪辩护")

    def test_list_cases(self):
        create_case("李四", "盗窃罪")
        cases = list_cases(limit=10)
        self.assertTrue(any(c["suspect_name"] == "李四" for c in cases))

    def test_update_case(self):
        create_case("王五", "故意伤害罪")
        ok = update_case("王五", "故意伤害罪", stage="审判阶段", status="已开庭")
        self.assertTrue(ok)
        case, _, _ = get_case("王五", "故意伤害罪")
        self.assertEqual(case["stage"], "审判阶段")
        self.assertEqual(case["status"], "已开庭")

    def test_add_document(self):
        create_case("赵六", "危险驾驶罪")
        ok = add_document("赵六", "危险驾驶罪", "辩护词.docx", "/path/to/辩护词.docx")
        self.assertTrue(ok)
        case, docs, _ = get_case("赵六", "危险驾驶罪")
        self.assertTrue(any(d["doc_name"] == "辩护词.docx" for d in docs))

    def test_add_milestone(self):
        create_case("孙七", "帮信罪")
        ok = add_milestone("孙七", "帮信罪", "刑事拘留", "2026-04-01", "被刑事拘留")
        self.assertTrue(ok)
        case, _, milestones = get_case("孙七", "帮信罪")
        self.assertTrue(any(m["event_name"] == "刑事拘留" for m in milestones))

    def test_get_nonexistent_case(self):
        result = get_case("不存在", "不存在罪")
        self.assertIsNone(result)


if __name__ == '__main__':
    unittest.main()
