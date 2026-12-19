#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bank_statement_analyzer 银行流水智能分析器单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.bank_statement_analyzer import (
    parse_amount, normalize_date, parse_ocr_text, analyze_records,
    generate_monthly_chart, generate_counterparty_network, HAS_MATPLOTLIB
)


class TestBankStatementAnalyzer(unittest.TestCase):
    def test_parse_amount(self):
        self.assertEqual(parse_amount("1,234.56"), 1234.56)
        self.assertEqual(parse_amount("1234.56"), 1234.56)
        self.assertEqual(parse_amount("-"), 0.0)
        self.assertEqual(parse_amount(""), 0.0)

    def test_normalize_date(self):
        self.assertEqual(normalize_date("2024-01-05"), "2024-01-05")
        self.assertEqual(normalize_date("2024/01/05"), "2024-01-05")
        self.assertEqual(normalize_date("2024年1月5日"), "2024-01-05")
        self.assertEqual(normalize_date("20240105"), "2024-01-05")

    def test_parse_ocr_text(self):
        text = """
2024-01-05 工资收入 5,000.00 0.00 15,000.00 某公司 网银转账
2024-01-06 消费支出 0.00 200.00 14,800.00 超市 消费
2024-01-07 转账 10,000.00 0.00 24,800.00 李四 借款
"""
        records = parse_ocr_text(text)
        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["date"], "2024-01-05")
        self.assertEqual(records[0]["income"], 5000.0)
        self.assertEqual(records[0]["balance"], 15000.0)

    def test_analyze_records(self):
        records = [
            {"date": "2024-01-05", "income": 5000.0, "expense": 0.0, "balance": 15000.0,
             "counterparty": "某公司", "summary": "工资"},
            {"date": "2024-01-06", "income": 0.0, "expense": 200.0, "balance": 14800.0,
             "counterparty": "超市", "summary": "消费"},
            {"date": "2024-01-07", "income": 10000.0, "expense": 0.0, "balance": 24800.0,
             "counterparty": "李四", "summary": "借款"},
        ]
        analysis = analyze_records(records, large_threshold=8000)
        self.assertEqual(analysis["total_income"], 15000.0)
        self.assertEqual(analysis["total_expense"], 200.0)
        self.assertEqual(analysis["net_flow"], 14800.0)
        self.assertEqual(len(analysis["large_transactions"]), 1)
        self.assertEqual(analysis["large_transactions"][0]["counterparty"], "李四")

    def test_analyze_records_anomaly(self):
        records = [
            {"date": "2024-01-05", "income": 0.0, "expense": 0.0, "balance": 10000.0,
             "counterparty": "", "summary": ""},
            {"date": "2024-01-06", "income": 5000.0, "expense": 0.0, "balance": 14000.0,  # 应为15000
             "counterparty": "", "summary": ""},
            {"date": "2024-01-07", "income": 0.0, "expense": 2000.0, "balance": 13000.0,  # 应为12000
             "counterparty": "", "summary": ""},
        ]
        analysis = analyze_records(records, large_threshold=100000)
        self.assertGreaterEqual(len(analysis["anomalies"]), 1)
        self.assertIn("余额不连续", analysis["anomalies"][0]["type"])

    @unittest.skipUnless(HAS_MATPLOTLIB, "matplotlib not installed")
    def test_generate_monthly_chart(self):
        monthly_stats = {
            '2024-01': {'income': 50000, 'expense': 20000, 'count': 5},
            '2024-02': {'income': 80000, 'expense': 30000, 'count': 8},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "monthly.png"
            result = generate_monthly_chart(monthly_stats, str(path), "测试")
            self.assertIsNotNone(result)
            self.assertTrue(path.exists())

    @unittest.skipUnless(HAS_MATPLOTLIB, "matplotlib not installed")
    def test_generate_counterparty_network(self):
        cp_stats = {
            '某公司': {'income': 100000, 'expense': 0, 'count': 3},
            '李四': {'income': 0, 'expense': 50000, 'count': 2},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "network.png"
            result = generate_counterparty_network(cp_stats, str(path), "测试")
            self.assertIsNotNone(result)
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
