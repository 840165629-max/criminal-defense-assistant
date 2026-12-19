#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
讯问笔录分析器单元测试
"""

import unittest
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from interrogation_analyzer import (
    extract_record_info,
    check_location_validity,
    check_duration,
    check_conflicts,
    analyze_records,
)


class TestExtractRecordInfo(unittest.TestCase):
    def test_interrogation_basic(self):
        text = """讯问笔录
被讯问人：张三
性别：男 年龄：30岁
讯问时间：2024年01月15日14时30分至2024年01月15日16时30分
讯问地点：杭州市公安局滨江分局办案中心
侦查人员：李四、王五
记录人：赵六
"""
        rec = extract_record_info(text, filename="笔录1.txt")
        self.assertEqual(rec["type"], "讯问笔录")
        self.assertEqual(rec["subject"], "张三")
        self.assertEqual(rec["location"], "杭州市公安局滨江分局办案中心")
        self.assertEqual(rec["investigators"], ["李四", "王五"])
        self.assertEqual(rec["recorder"], "赵六")
        self.assertEqual(rec["start_time"], datetime(2024, 1, 15, 14, 30))
        self.assertEqual(rec["end_time"], datetime(2024, 1, 15, 16, 30))

    def test_ask_basic(self):
        text = """询问笔录
被询问人：李四
时间：2024年1月5日 9:00-11:00
地点：某宾馆大堂
询问人：王五
"""
        rec = extract_record_info(text, filename="笔录2.txt")
        self.assertEqual(rec["type"], "询问笔录")
        self.assertEqual(rec["subject"], "李四")
        self.assertEqual(rec["location"], "某宾馆大堂")

    def test_cross_day_time(self):
        text = """讯问时间：2024年01月10日22时至次日2时
"""
        rec = extract_record_info(text)
        # 22:00 - 02:00 (next day)
        self.assertIsNotNone(rec["start_time"])
        self.assertIsNotNone(rec["end_time"])
        self.assertEqual(rec["start_time"].day, 10)
        self.assertEqual(rec["end_time"].day, 11)

    def test_no_time(self):
        text = "这是一份损坏的笔录，没有时间信息"
        rec = extract_record_info(text)
        self.assertIsNone(rec["start_time"])
        self.assertIsNone(rec["end_time"])


class TestLocationValidity(unittest.TestCase):
    def test_valid_location(self):
        rec = {"type": "讯问笔录", "location": "杭州市看守所"}
        self.assertIsNone(check_location_validity(rec))

    def test_invalid_interrogation_location(self):
        rec = {"type": "讯问笔录", "location": "某宾馆302房间"}
        result = check_location_validity(rec)
        self.assertIsNotNone(result)
        self.assertEqual(result["level"], "error")
        self.assertIn("宾馆", result["message"])

    def test_ask_location_warning(self):
        rec = {"type": "询问笔录", "location": "路边"}
        result = check_location_validity(rec)
        self.assertEqual(result["level"], "warning")


class TestDurationCheck(unittest.TestCase):
    def test_normal_duration(self):
        rec = {
            "type": "讯问笔录",
            "start_time": datetime(2024, 1, 1, 10, 0),
            "end_time": datetime(2024, 1, 1, 14, 0)
        }
        self.assertIsNone(check_duration(rec))

    def test_fatigue_risk(self):
        rec = {
            "type": "讯问笔录",
            "start_time": datetime(2024, 1, 1, 10, 0),
            "end_time": datetime(2024, 1, 1, 23, 0)
        }
        result = check_duration(rec)
        self.assertEqual(result["level"], "warning")
        self.assertIn("疲劳", result["message"])

    def test_extreme_duration(self):
        rec = {
            "type": "讯问笔录",
            "start_time": datetime(2024, 1, 1, 10, 0),
            "end_time": datetime(2024, 1, 2, 12, 0)
        }
        result = check_duration(rec)
        self.assertEqual(result["level"], "error")
        self.assertIn("连续讯问", result["message"])


class TestConflicts(unittest.TestCase):
    def test_investigator_overlap(self):
        records = [
            {
                "source": "笔录A",
                "subject": "张三",
                "start_time": datetime(2024, 1, 1, 10, 0),
                "end_time": datetime(2024, 1, 1, 12, 0),
                "investigators": ["李四"],
            },
            {
                "source": "笔录B",
                "subject": "王五",
                "start_time": datetime(2024, 1, 1, 11, 0),
                "end_time": datetime(2024, 1, 1, 13, 0),
                "investigators": ["李四"],
            }
        ]
        issues = check_conflicts(records)
        self.assertTrue(any("侦查人员时间冲突" in i["type"] for i in issues))

    def test_subject_overlap(self):
        records = [
            {
                "source": "笔录A",
                "subject": "张三",
                "start_time": datetime(2024, 1, 1, 10, 0),
                "end_time": datetime(2024, 1, 1, 12, 0),
                "investigators": ["李四"],
            },
            {
                "source": "笔录B",
                "subject": "张三",
                "start_time": datetime(2024, 1, 1, 11, 0),
                "end_time": datetime(2024, 1, 1, 13, 0),
                "investigators": ["王五"],
            }
        ]
        issues = check_conflicts(records)
        self.assertTrue(any("被讯问人时间冲突" in i["type"] for i in issues))

    def test_no_conflict(self):
        records = [
            {
                "source": "笔录A",
                "subject": "张三",
                "start_time": datetime(2024, 1, 1, 10, 0),
                "end_time": datetime(2024, 1, 1, 12, 0),
                "investigators": ["李四"],
            },
            {
                "source": "笔录B",
                "subject": "王五",
                "start_time": datetime(2024, 1, 1, 14, 0),
                "end_time": datetime(2024, 1, 1, 16, 0),
                "investigators": ["李四"],
            }
        ]
        issues = check_conflicts(records)
        self.assertEqual(len(issues), 0)


class TestAnalyzeRecords(unittest.TestCase):
    def test_comprehensive(self):
        records = [
            {
                "source": "笔录A",
                "type": "讯问笔录",
                "subject": "张三",
                "start_time": datetime(2024, 1, 1, 10, 0),
                "end_time": datetime(2024, 1, 2, 12, 0),
                "location": "某宾馆",
                "investigators": ["李四"],
                "recorder": "赵六",
            },
            {
                "source": "笔录B",
                "type": "讯问笔录",
                "subject": "王五",
                "start_time": datetime(2024, 1, 1, 11, 0),
                "end_time": datetime(2024, 1, 1, 13, 0),
                "location": "看守所",
                "investigators": ["李四"],
                "recorder": "赵六",
            }
        ]
        issues = analyze_records(records)
        # 笔录A：地点违法 + 超24小时；笔录B：正常；冲突：李四时间冲突
        self.assertEqual(len([i for i in issues if i["level"] == "error"]), 3)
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
