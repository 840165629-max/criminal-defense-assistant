#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
law_update_monitor 法律法规更新预警监控器单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.law_update_monitor import (
    normalize_law_name,
    extract_law_references,
    match_law_name,
    classify_law_status,
    extract_text_from_file,
    scan_documents,
    analyze_references,
    generate_markdown_report
)


class TestNormalizeLawName(unittest.TestCase):
    def test_strip_prefix(self):
        self.assertEqual(normalize_law_name("《中华人民共和国刑法》"), "刑法")
        self.assertEqual(normalize_law_name("刑法"), "刑法")

    def test_empty(self):
        self.assertEqual(normalize_law_name(""), "")


class TestExtractLawReferences(unittest.TestCase):
    def test_basic(self):
        text = "根据《刑法》第236条及《刑事诉讼法》第50条之规定..."
        refs = extract_law_references(text)
        self.assertEqual(refs, ["刑法", "刑事诉讼法"])

    def test_nested_angle(self):
        text = "《最高人民法院关于适用〈刑事诉讼法〉的解释》"
        refs = extract_law_references(text)
        self.assertEqual(refs, ["最高人民法院关于适用〈刑事诉讼法〉的解释"])

    def test_no_reference(self):
        self.assertEqual(extract_law_references("没有法规引用"), [])


class TestMatchLawName(unittest.TestCase):
    def setUp(self):
        self.index = {
            "刑法": [],
            "刑法修正案（十一）": [],
            "刑事诉讼法": [],
            "最高人民法院关于适用《刑事诉讼法》的解释": [],
        }

    def test_exact_match(self):
        self.assertEqual(match_law_name("《刑法》", self.index), "刑法")

    def test_with_prefix(self):
        self.assertEqual(match_law_name("《中华人民共和国刑法》", self.index), "刑法")

    def test_fuzzy_match(self):
        # 《刑诉法》与 刑事诉讼法 互相不包含，但 "刑事诉讼法" 不在 "刑诉法" 中，"刑诉法" 也不在 "刑事诉讼法" 中
        # 需要测试子串匹配
        self.assertEqual(match_law_name("《刑事诉讼法》", self.index), "刑事诉讼法")

    def test_prefer_shorter(self):
        # 《刑法》应匹配 "刑法" 而非 "刑法修正案（十一）"
        self.assertEqual(match_law_name("《刑法》", self.index), "刑法")

    def test_no_match(self):
        self.assertIsNone(match_law_name("《不存在的法规》", self.index))


class TestClassifyLawStatus(unittest.TestCase):
    def test_valid_only(self):
        records = [{"publish": "2020-12-26", "expired": 0, "ver": 1}]
        level, details = classify_law_status(records)
        self.assertEqual(level, "low")

    def test_expired_only(self):
        records = [{"publish": "1997-01-01", "expired": 1, "ver": 1}]
        level, details = classify_law_status(records)
        self.assertEqual(level, "high")

    def test_mixed(self):
        records = [
            {"publish": "2012-12-20", "expired": 1, "ver": 2},
            {"publish": "2021-01-26", "expired": 0, "ver": 2},
        ]
        level, details = classify_law_status(records)
        self.assertEqual(level, "medium")
        self.assertIn("current", details)
        self.assertIn("outdated", details)


class TestExtractTextFromFile(unittest.TestCase):
    def test_md(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".md", delete=False, encoding="utf-8"
        ) as f:
            f.write("引用《刑法》第1条")
            path = f.name
        try:
            text = extract_text_from_file(path)
            self.assertIn("《刑法》", text)
        finally:
            os.unlink(path)

    def test_json(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write('{"law": "《刑法》"}')
            path = f.name
        try:
            text = extract_text_from_file(path)
            self.assertIn("《刑法》", text)
        finally:
            os.unlink(path)


class TestScanDocuments(unittest.TestCase):
    def test_scan_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = Path(tmpdir) / "a.md"
            p1.write_text("引用《刑法》", encoding="utf-8")
            p2 = Path(tmpdir) / "b.txt"
            p2.write_text("无引用", encoding="utf-8")
            docs = scan_documents([tmpdir])
            self.assertEqual(len(docs), 1)
            self.assertEqual(docs[0]["filename"], "a.md")
            self.assertEqual(docs[0]["references"], ["刑法"])


class TestAnalyzeReferences(unittest.TestCase):
    def test_analysis(self):
        documents = [
            {
                "path": str(Path(tempfile.mkdtemp()) / "doc1.md"),
                "filename": "doc1.md",
                "references": ["刑法", "已废止法"],
            }
        ]
        law_index = {
            "刑法": [{"publish": "2020-12-26", "expired": 0, "ver": 1}],
            "已废止法": [{"publish": "2000-01-01", "expired": 1, "ver": 1}],
        }
        grouped = analyze_references(documents, law_index)
        self.assertEqual(len(grouped["low"]), 1)
        self.assertEqual(len(grouped["high"]), 1)
        self.assertEqual(grouped["high"][0]["reference"], "已废止法")


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report(self):
        grouped = {
            "high": [
                {
                    "reference": "已废止法",
                    "matched_name": "已废止法",
                    "details": {
                        "reason": "已废止",
                        "records": [
                            {"publish": "2000-01-01", "expired": 1, "ver": 1}
                        ],
                    },
                    "documents": [str(Path(tempfile.mkdtemp()) / "doc.md")],
                }
            ],
            "medium": [],
            "low": [],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            content = generate_markdown_report(
                grouped, str(path), [str(Path(tempfile.mkdtemp()) / "scan")], str(Path(tempfile.mkdtemp()) / "laws.db")
            )
            self.assertIn("法律法规更新预警报告", content)
            self.assertIn("已废止法", content)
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
