#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sentencing_calculator 量刑计算辅助工具单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.sentencing_calculator import (
    calculate_fraud, calculate_theft, calculate_intentional_injury,
    calculate_dangerous_driving, apply_circumstances,
    search_similar_cases, format_sentence_months,
    generate_markdown_report,
    HAS_MATPLOTLIB, generate_adjustment_chart,
)


class TestCalculateFunctions(unittest.TestCase):
    def test_fraud_below_threshold(self):
        base, msg = calculate_fraud(5000, {})
        self.assertIsNone(base)
        self.assertIn("未达追诉标准", msg)

    def test_fraud_normal(self):
        base, msg = calculate_fraud(6000, {})
        self.assertIsNotNone(base)
        self.assertEqual(msg, "诈骗罪")

    def test_theft(self):
        base, msg = calculate_theft(100000, {})
        self.assertIsNotNone(base)
        self.assertEqual(msg, "盗窃罪")

    def test_injury(self):
        base, msg = calculate_intentional_injury('轻伤二级')
        self.assertEqual(base, 12)

    def test_dangerous_driving(self):
        base, msg = calculate_dangerous_driving(120)
        self.assertIsNotNone(base)


class TestApplyCircumstances(unittest.TestCase):
    def test_single_factor(self):
        final, adj, limited = apply_circumstances(24, {'surrender': True})
        self.assertAlmostEqual(final, 24 * 0.7, places=1)
        self.assertEqual(adj[0][0], '自首')

    def test_limit_60(self):
        final, adj, limited = apply_circumstances(24, {
            'surrender': True, 'return_proceeds': True,
            'compensation': True, 'reconciliation': True,
        })
        self.assertTrue(limited)
        self.assertAlmostEqual(final, 24 * 0.4, places=1)

    def test_exempt_not_limited(self):
        final, adj, limited = apply_circumstances(24, {
            'minor': True, 'surrender': True,
            'return_proceeds': True, 'compensation': True,
            'reconciliation': True,
        })
        self.assertFalse(limited)


class TestSearchSimilarCases(unittest.TestCase):
    def test_search(self):
        cases = search_similar_cases("盗窃罪", ["程序违法"])
        self.assertIsInstance(cases, list)
        # 本地案例库中可能有匹配结果
        if cases:
            self.assertIn("match_count", cases[0])
            self.assertIn("tags", cases[0])

    def test_no_match(self):
        cases = search_similar_cases("不存在的罪名", ["标签"])
        self.assertEqual(len(cases), 0)


class TestFormatSentence(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_sentence_months(6), "6个月")
        self.assertEqual(format_sentence_months(15), "1年3个月")
        self.assertEqual(format_sentence_months(24), "2年")


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            content = generate_markdown_report(
                crime="盗窃罪", amount=50000,
                base_months=30, final_months=20,
                adjustments=[("自首", -0.20), ("退赃", -0.15)],
                limited=False,
                similar_cases=[{
                    "file": "test.json", "match_count": 2,
                    "tags": ["自首", "退赃"], "outcome": "缓刑",
                    "court": "杭州市中级人民法院", "date": "2024-01-01",
                    "gist": "测试摘要", "reference_value": "测试价值",
                }],
                chart_path=None,
                output_path=str(path),
            )
            self.assertIn("量刑计算与类案分析报告", content)
            self.assertIn("盗窃罪", content)
            self.assertIn("缓刑", content)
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
