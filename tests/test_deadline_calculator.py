#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deadline_calculator 基本 smoke 测试
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from deadline_calculator import add_workdays, parse_date


class TestDeadlineCalculator(unittest.TestCase):
    def test_add_workdays(self):
        from datetime import date
        result = add_workdays(date(2024, 1, 1), 5)
        self.assertEqual(result, date(2024, 1, 6))  # 自然日

    def test_parse_date(self):
        d = parse_date("2024-01-01")
        self.assertIsNotNone(d)
        self.assertEqual(d.year, 2024)


if __name__ == "__main__":
    unittest.main()
