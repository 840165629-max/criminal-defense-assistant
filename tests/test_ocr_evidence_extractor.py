#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ocr_evidence_extractor OCR证据提取器单元测试
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.ocr_evidence_extractor import detect_evidence_type


class TestOCREvidenceExtractor(unittest.TestCase):
    def test_detect_bank_statement(self):
        text = "交易日期 收入 支出 余额 对方户名 摘要\n2024-01-05 5000.00 0.00 15000.00 某公司 工资"
        result = detect_evidence_type(text, "张三银行流水.pdf")
        self.assertEqual(result, "银行流水")

    def test_detect_invoice(self):
        text = "发票代码：033002100211\n发票号码：12345678\n开票日期：2024年01月05日\n价税合计：¥1,000.00"
        result = detect_evidence_type(text, "发票扫描件.pdf")
        self.assertEqual(result, "发票")

    def test_detect_record(self):
        text = "讯问笔录\n被讯问人：张三\n侦查员：王警官\n记录人：李警官"
        result = detect_evidence_type(text, "第一次讯问笔录.pdf")
        self.assertEqual(result, "笔录")

    def test_detect_other(self):
        text = "这是一份普通的情况说明，没有特殊关键词。"
        result = detect_evidence_type(text, "情况说明.pdf")
        self.assertEqual(result, "其他书证")


if __name__ == '__main__':
    unittest.main()
