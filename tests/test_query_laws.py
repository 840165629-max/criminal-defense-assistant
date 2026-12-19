#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
query_laws 基本 smoke 测试
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from query_laws import parse_front_matter


class TestQueryLaws(unittest.TestCase):
    def test_parse_front_matter(self):
        content = "---\ntitle: 测试\ndate: 2024-01-01\n---\n\n正文内容"
        fm, body = parse_front_matter(content)
        self.assertEqual(fm.get("title"), "测试")
        self.assertIn("正文内容", body)

    def test_parse_no_front_matter(self):
        content = "直接正文"
        fm, body = parse_front_matter(content)
        self.assertEqual(fm, {})
        self.assertEqual(body, "直接正文")


if __name__ == "__main__":
    unittest.main()
