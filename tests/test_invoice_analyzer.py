#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
invoice_analyzer 发票智能分析器单元测试
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.invoice_analyzer import (
    extract_invoices_from_ocr, analyze_invoices, parse_amount, normalize_date
)


class TestInvoiceAnalyzer(unittest.TestCase):
    def test_parse_amount(self):
        self.assertEqual(parse_amount("1,234.56"), 1234.56)
        self.assertEqual(parse_amount("1234.56"), 1234.56)
        self.assertEqual(parse_amount("-"), 0.0)

    def test_normalize_date(self):
        self.assertEqual(normalize_date("2024-01-05"), "2024-01-05")
        self.assertEqual(normalize_date("2024/01/05"), "2024-01-05")
        self.assertEqual(normalize_date("2024年1月5日"), "2024-01-05")

    def test_extract_from_ocr(self):
        text = """
发票代码：033002100211
发票号码：12345678
开票日期：2024年01月05日
销售方名称：杭州某科技有限公司
购买方名称：北京某贸易有限公司
价税合计（大写）：壹仟元整 ¥1,000.00
合计金额：884.96
合计税额：115.04
货物名称：咨询服务
        """
        invoices = extract_invoices_from_ocr(text)
        self.assertEqual(len(invoices), 1)
        inv = invoices[0]
        self.assertEqual(inv["code"], "033002100211")
        self.assertEqual(inv["number"], "12345678")
        self.assertEqual(inv["date"], "2024-01-05")
        self.assertEqual(inv["seller"], "杭州某科技有限公司")
        self.assertEqual(inv["buyer"], "北京某贸易有限公司")
        self.assertAlmostEqual(inv["total"], 1000.0, places=2)
        self.assertAlmostEqual(inv["amount"], 884.96, places=2)
        self.assertAlmostEqual(inv["tax"], 115.04, places=2)

    def test_analyze_duplicates(self):
        invoices = [
            {"code": "033002100211", "number": "12345678", "date": "2024-01-05",
             "seller": "A公司", "buyer": "B公司", "amount": 100.0, "tax": 13.0, "total": 113.0,
             "goods": "", "type": ""},
            {"code": "033002100211", "number": "12345678", "date": "2024-01-05",
             "seller": "A公司", "buyer": "B公司", "amount": 100.0, "tax": 13.0, "total": 113.0,
             "goods": "", "type": ""},
            {"code": "033002100211", "number": "12345679", "date": "2024-01-06",
             "seller": "A公司", "buyer": "B公司", "amount": 200.0, "tax": 26.0, "total": 226.0,
             "goods": "", "type": ""},
        ]
        analysis = analyze_invoices(invoices)
        self.assertEqual(analysis["total_count"], 3)
        self.assertEqual(analysis["unique_count"], 2)
        self.assertEqual(analysis["duplicate_count"], 1)
        self.assertEqual(analysis["total_sum"], 452.0)

    def test_analyze_serial_numbers(self):
        invoices = [
            {"code": "C", "number": "00001001", "date": "2024-01-05",
             "seller": "A", "buyer": "B", "amount": 100, "tax": 13, "total": 113, "goods": "", "type": ""},
            {"code": "C", "number": "00001002", "date": "2024-01-05",
             "seller": "A", "buyer": "B", "amount": 100, "tax": 13, "total": 113, "goods": "", "type": ""},
        ]
        analysis = analyze_invoices(invoices)
        serial_anomalies = [a for a in analysis["anomalies"] if a["type"] == "连号发票"]
        self.assertEqual(len(serial_anomalies), 1)

    def test_analyze_zero_amount(self):
        invoices = [
            {"code": "C", "number": "00001001", "date": "2024-01-05",
             "seller": "A", "buyer": "B", "amount": 0, "tax": 0, "total": 0, "goods": "", "type": ""},
        ]
        analysis = analyze_invoices(invoices)
        zero_anomalies = [a for a in analysis["anomalies"] if a["type"] == "零金额发票"]
        self.assertEqual(len(zero_anomalies), 1)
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
