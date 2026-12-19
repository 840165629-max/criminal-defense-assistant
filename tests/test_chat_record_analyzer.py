#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chat_record_analyzer 通话/聊天记录分析器单元测试
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.chat_record_analyzer import (
    _normalize_datetime,
    _detect_columns,
    parse_csv,
    parse_txt,
    parse_chat_records,
    filter_by_keywords,
    extract_context,
    detect_location_contradictions,
    detect_time_contradictions,
    generate_statistics,
    generate_markdown_report
)


class TestNormalizeDatetime(unittest.TestCase):
    def test_iso_format(self):
        dt = _normalize_datetime("2024-01-05 14:30:00")
        self.assertEqual(dt, datetime(2024, 1, 5, 14, 30, 0))

    def test_chinese_format(self):
        dt = _normalize_datetime("2024年01月05日 14:30")
        self.assertEqual(dt, datetime(2024, 1, 5, 14, 30))

    def test_invalid(self):
        self.assertIsNone(_normalize_datetime("not a date"))


class TestDetectColumns(unittest.TestCase):
    def test_common_headers(self):
        header = ["发送时间", "发送人", "接收人", "消息内容", "消息类型"]
        mapping = _detect_columns(header)
        self.assertEqual(mapping["time"], 0)
        self.assertEqual(mapping["sender"], 1)
        self.assertEqual(mapping["receiver"], 2)
        self.assertEqual(mapping["content"], 3)
        self.assertEqual(mapping["msg_type"], 4)

    def test_english_headers(self):
        header = ["Date", "From", "To", "Content"]
        mapping = _detect_columns(header)
        self.assertEqual(mapping["time"], 0)
        self.assertEqual(mapping["sender"], 1)
        self.assertEqual(mapping["receiver"], 2)
        self.assertEqual(mapping["content"], 3)


class TestParseCsv(unittest.TestCase):
    def test_basic_csv(self):
        csv_content = "发送时间,发送人,接收人,消息内容\n" \
                      "2024-01-05 14:30:00,张三,李四,你好\n" \
                      "2024-01-05 14:31:00,李四,张三,在的\n"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write(csv_content)
            path = f.name
        try:
            records = parse_csv(path)
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["sender"], "张三")
            self.assertEqual(records[0]["content"], "你好")
            self.assertEqual(records[0]["time"], datetime(2024, 1, 5, 14, 30, 0))
        finally:
            os.unlink(path)

    def test_tsv(self):
        tsv_content = "发送时间\t发送人\t消息内容\n" \
                      "2024-01-05 14:30:00\t张三\t你好\n"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".tsv", delete=False, encoding="utf-8"
        ) as f:
            f.write(tsv_content)
            path = f.name
        try:
            records = parse_csv(path)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["sender"], "张三")
        finally:
            os.unlink(path)


class TestParseTxt(unittest.TestCase):
    def test_wechat_format(self):
        txt_content = (
            "2024-01-05 14:30 张三: 你好\n"
            "2024-01-05 14:31 李四: 在的\n"
            "[2024-01-05 14:32:00] 张三: 下午见面聊\n"
        )
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write(txt_content)
            path = f.name
        try:
            records = parse_txt(path)
            self.assertEqual(len(records), 3)
            self.assertEqual(records[2]["sender"], "张三")
            self.assertEqual(records[2]["content"], "下午见面聊")
        finally:
            os.unlink(path)


class TestParseChatRecords(unittest.TestCase):
    def test_auto_dispatch_csv(self):
        csv_content = "时间,发送人,内容\n2024-01-05 14:30,张三,test\n"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write(csv_content)
            path = f.name
        try:
            records = parse_chat_records(path)
            self.assertEqual(len(records), 1)
        finally:
            os.unlink(path)

    def test_auto_dispatch_txt(self):
        txt_content = "2024-01-05 14:30 张三: test\n"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write(txt_content)
            path = f.name
        try:
            records = parse_chat_records(path)
            self.assertEqual(len(records), 1)
        finally:
            os.unlink(path)


class TestFilterByKeywords(unittest.TestCase):
    def test_filter(self):
        records = [
            {"content": "今天去公司上班"},
            {"content": "晚上一起吃饭"},
            {"content": "公司有事要处理"},
        ]
        results = filter_by_keywords(records, ["公司"])
        self.assertEqual(len(results), 2)
        self.assertIn("今天去公司上班", [r["content"] for r in results])


class TestExtractContext(unittest.TestCase):
    def test_context(self):
        records = [
            {"content": "msg1"},
            {"content": "msg2 target"},
            {"content": "msg3"},
            {"content": "msg4"},
            {"content": "msg5 target"},
            {"content": "msg6"},
        ]
        contexts = extract_context(records, ["target"], context_size=1)
        self.assertEqual(len(contexts), 2)
        # 第一个片段: msg1, msg2, msg3
        self.assertEqual(len(contexts[0]["messages"]), 3)
        # 第二个片段: msg4, msg5, msg6
        self.assertEqual(len(contexts[1]["messages"]), 3)


class TestDetectLocationContradictions(unittest.TestCase):
    def test_contradiction(self):
        records = [
            {"time": datetime(2024, 1, 5, 14, 30), "sender": "张三", "content": "我在杭州西湖"},
            {"time": datetime(2024, 1, 5, 15, 0), "sender": "张三", "content": "到公司了"},
        ]
        issues = detect_location_contradictions(records, ["北京"])
        self.assertEqual(len(issues), 2)
        self.assertEqual(issues[0]["extracted_location"], "杭州西湖")

    def test_no_contradiction(self):
        records = [
            {"time": datetime(2024, 1, 5, 14, 30), "sender": "张三", "content": "我在北京"},
        ]
        issues = detect_location_contradictions(records, ["北京"])
        self.assertEqual(len(issues), 0)


class TestDetectTimeContradictions(unittest.TestCase):
    def test_time_conflict(self):
        records = [
            {"time": datetime(2024, 1, 5, 14, 30), "sender": "张三", "content": "我在外面"},
        ]
        periods = [
            {
                "start": datetime(2024, 1, 5, 14, 0),
                "end": datetime(2024, 1, 5, 15, 0),
                "description": "讯问时间",
            }
        ]
        issues = detect_time_contradictions(records, periods)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["type"], "时间矛盾")


class TestGenerateStatistics(unittest.TestCase):
    def test_stats(self):
        records = [
            {"time": datetime(2024, 1, 5, 14, 30), "sender": "张三", "content": "a"},
            {"time": datetime(2024, 1, 5, 15, 0), "sender": "李四", "content": "b"},
            {"time": datetime(2024, 1, 6, 10, 0), "sender": "张三", "content": "c"},
        ]
        stats = generate_statistics(records)
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["sender_counts"]["张三"], 2)
        self.assertEqual(stats["daily_counts"]["2024-01-05"], 2)


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report_generation(self):
        records = [
            {"time": datetime(2024, 1, 5, 14, 30), "sender": "张三", "content": "杭州见面"},
        ]
        contexts = extract_context(records, ["杭州"], context_size=0)
        stats = generate_statistics(records)
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            content = generate_markdown_report(
                records, ["杭州"], contexts, [], [], stats, str(path)
            )
            self.assertIn("通话/聊天记录分析报告", content)
            self.assertIn("杭州见面", content)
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
