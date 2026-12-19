#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全案时间轴分析器单元测试
"""

import unittest
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from case_timeline_analyzer import (
    extract_events_from_interrogation,
    extract_events_from_document,
    detect_spatial_conflicts,
    detect_temporal_inversions,
    detect_procedure_conflicts,
    analyze_conflicts,
)


class TestExtractInterrogationEvents(unittest.TestCase):
    def test_basic(self):
        rec = {
            "source": "笔录1.txt",
            "type": "讯问笔录",
            "subject": "张三",
            "start_time": datetime(2024, 1, 1, 10, 0),
            "end_time": datetime(2024, 1, 1, 12, 0),
            "location": "看守所",
            "investigators": ["李四"],
        }
        evs = extract_events_from_interrogation(rec)
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0]["type"], "讯问笔录")
        self.assertEqual(evs[0]["datetime"], datetime(2024, 1, 1, 10, 0))


class TestExtractDocumentEvents(unittest.TestCase):
    def test_detention(self):
        text = "决定对犯罪嫌疑人张三予以刑事拘留，时间：2024年1月5日15时。"
        evs = extract_events_from_document(text, "拘留证.txt")
        self.assertTrue(any(e["subtype"] == "拘留" for e in evs))
        detention = [e for e in evs if e["subtype"] == "拘留"][0]
        self.assertEqual(detention["datetime"], datetime(2024, 1, 5, 15, 0))
        self.assertEqual(detention["subject"], "张三")

    def test_arrest_before_detention(self):
        text = "批准逮捕：2024年1月3日。拘留：2024年1月5日。"
        evs = extract_events_from_document(text, "文书.txt")
        arrest = [e for e in evs if e["subtype"] == "逮捕"][0]
        detention = [e for e in evs if e["subtype"] == "拘留"][0]
        self.assertEqual(arrest["datetime"], datetime(2024, 1, 3))
        self.assertEqual(detention["datetime"], datetime(2024, 1, 5))

    def test_identification(self):
        text = "鉴定意见出具时间：2024年2月10日。检材于2024年2月1日提取。"
        evs = extract_events_from_document(text, "鉴定.txt")
        self.assertTrue(any(e["subtype"] == "鉴定意见出具" for e in evs))
        self.assertTrue(any(e["subtype"] == "检材提取" for e in evs))


class TestSpatialConflicts(unittest.TestCase):
    def test_same_subject_two_places(self):
        events = [
            {
                "datetime": datetime(2024, 1, 1, 10, 0),
                "end_datetime": datetime(2024, 1, 1, 12, 0),
                "subject": "张三",
                "location": "看守所",
                "source": "笔录A",
                "description": "讯问",
            },
            {
                "datetime": datetime(2024, 1, 1, 11, 0),
                "end_datetime": datetime(2024, 1, 1, 13, 0),
                "subject": "张三",
                "location": "公安局",
                "source": "笔录B",
                "description": "讯问",
            }
        ]
        conflicts = detect_spatial_conflicts(events)
        self.assertEqual(len(conflicts), 1)
        self.assertIn("空间冲突", conflicts[0]["type"])

    def test_no_conflict(self):
        events = [
            {
                "datetime": datetime(2024, 1, 1, 10, 0),
                "end_datetime": datetime(2024, 1, 1, 12, 0),
                "subject": "张三",
                "location": "看守所",
                "source": "笔录A",
                "description": "讯问",
            },
            {
                "datetime": datetime(2024, 1, 1, 14, 0),
                "end_datetime": datetime(2024, 1, 1, 16, 0),
                "subject": "张三",
                "location": "公安局",
                "source": "笔录B",
                "description": "讯问",
            }
        ]
        conflicts = detect_spatial_conflicts(events)
        self.assertEqual(len(conflicts), 0)


class TestTemporalInversions(unittest.TestCase):
    def test_arrest_before_detention(self):
        events = [
            {"datetime": datetime(2024, 1, 5), "type": "强制措施", "subtype": "拘留", "subject": "张三", "source": "拘留证"},
            {"datetime": datetime(2024, 1, 3), "type": "强制措施", "subtype": "逮捕", "subject": "张三", "source": "逮捕证"},
        ]
        conflicts = detect_temporal_inversions(events)
        self.assertEqual(len(conflicts), 1)
        self.assertIn("时序倒置", conflicts[0]["type"])

    def test_normal_order(self):
        events = [
            {"datetime": datetime(2024, 1, 3), "type": "强制措施", "subtype": "拘留", "subject": "张三", "source": "拘留证"},
            {"datetime": datetime(2024, 1, 5), "type": "强制措施", "subtype": "逮捕", "subject": "张三", "source": "逮捕证"},
        ]
        conflicts = detect_temporal_inversions(events)
        self.assertEqual(len(conflicts), 0)


class TestProcedureConflicts(unittest.TestCase):
    def test_interrogation_before_detention(self):
        events = [
            {"datetime": datetime(2024, 1, 1, 10, 0), "type": "讯问笔录", "subtype": "讯问笔录", "subject": "张三", "source": "笔录1"},
            {"datetime": datetime(2024, 1, 1, 15, 0), "type": "强制措施", "subtype": "拘留", "subject": "张三", "source": "拘留证"},
        ]
        conflicts = detect_procedure_conflicts(events)
        self.assertEqual(len(conflicts), 1)
        self.assertIn("首次讯问程序存疑", conflicts[0]["type"])

    def test_normal_procedure(self):
        events = [
            {"datetime": datetime(2024, 1, 1, 16, 0), "type": "讯问笔录", "subtype": "讯问笔录", "subject": "张三", "source": "笔录1"},
            {"datetime": datetime(2024, 1, 1, 15, 0), "type": "强制措施", "subtype": "拘留", "subject": "张三", "source": "拘留证"},
        ]
        conflicts = detect_procedure_conflicts(events)
        self.assertEqual(len(conflicts), 0)


class TestAnalyzeConflicts(unittest.TestCase):
    def test_comprehensive(self):
        events = [
            {"datetime": datetime(2024, 1, 1, 10, 0), "end_datetime": datetime(2024, 1, 1, 12, 0),
             "type": "讯问笔录", "subtype": "讯问笔录", "subject": "张三", "location": "看守所", "source": "笔录A", "description": "讯问"},
            {"datetime": datetime(2024, 1, 1, 11, 0), "end_datetime": datetime(2024, 1, 1, 13, 0),
             "type": "讯问笔录", "subtype": "讯问笔录", "subject": "张三", "location": "公安局", "source": "笔录B", "description": "讯问"},
            {"datetime": datetime(2024, 1, 2, 10, 0), "type": "强制措施", "subtype": "拘留", "subject": "张三", "source": "拘留证"},
            {"datetime": datetime(2024, 1, 1, 8, 0), "type": "强制措施", "subtype": "逮捕", "subject": "张三", "source": "逮捕证"},
        ]
        issues = analyze_conflicts(events)
        # 空间冲突1条 + 时序倒置1条
        self.assertEqual(len([i for i in issues if i["level"] == "error"]), 2)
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
