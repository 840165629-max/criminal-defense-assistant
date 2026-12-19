#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
legal_proposal_generator 基本 smoke 测试
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from legal_proposal_generator import (
    generate_litigation_proposal,
    generate_consultation_report,
    get_judge_strategy_section,
)


class TestGenerators(unittest.TestCase):
    def test_litigation_proposal(self):
        data = {"name": "张三", "crime": "盗窃罪"}
        md = generate_litigation_proposal(data)
        self.assertIn("张三", md)
        self.assertIn("盗窃罪", md)

    def test_consultation_report(self):
        data = {"name": "李四", "crime": "故意伤害罪"}
        md = generate_consultation_report(data)
        self.assertIn("李四", md)
        self.assertIn("故意伤害罪", md)

    def test_judge_strategy_empty(self):
        # 未提供法官时不应崩溃
        result = get_judge_strategy_section("不存在的法官")
        self.assertEqual(result, "")


if __name__ == "__main__":
    unittest.main()
