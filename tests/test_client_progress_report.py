#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
client_progress_report 家属版案件进程看板单元测试
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.client_progress_report import (
    _extract_case_info_from_directory,
    _translate_event_type,
    _build_client_timeline,
    _build_network_summary,
    _mask_name,
    _generate_strategy_summary,
    _generate_next_steps,
    generate_markdown_report,
    process_directory,
)


class TestExtractCaseInfo(unittest.TestCase):
    def test_from_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "笔录.txt"
            p.write_text("被讯问人：张三\n涉嫌诈骗罪一案\n当前处于侦查阶段", encoding="utf-8")
            info = _extract_case_info_from_directory(tmpdir)
            self.assertEqual(info["suspect_name"], "张三")
            self.assertEqual(info["crime_name"], "诈骗罪")
            self.assertEqual(info["case_stage"], "侦查阶段")


class TestTranslateEvent(unittest.TestCase):
    def test_detention(self):
        e = {
            "datetime": datetime(2024, 1, 5, 10, 0),
            "type": "强制措施",
            "subtype": "拘留",
            "description": "",
        }
        self.assertIn("刑事拘留", _translate_event_type(e))

    def test_interrogation(self):
        e = {
            "datetime": datetime(2024, 1, 6, 14, 0),
            "type": "讯问笔录",
            "subtype": "笔录",
            "description": "讯问张三",
        }
        self.assertIn("讯问", _translate_event_type(e))


class TestBuildTimeline(unittest.TestCase):
    def test_sort_and_dedup(self):
        events = [
            {"datetime": datetime(2024, 1, 6, 14, 0), "type": "讯问笔录", "subtype": "", "description": "a"},
            {"datetime": datetime(2024, 1, 5, 10, 0), "type": "强制措施", "subtype": "拘留", "description": ""},
            {"datetime": datetime(2024, 1, 5, 10, 0), "type": "强制措施", "subtype": "拘留", "description": ""},
        ]
        tl = _build_client_timeline(events)
        self.assertEqual(len(tl), 2)
        self.assertIn("01月05日", tl[0])
        self.assertIn("01月06日", tl[1])


class TestNetworkSummary(unittest.TestCase):
    def test_summary(self):
        network = {
            "nodes": {
                "张三": {"role": "当事人"},
                "李四": {"role": "证人/被害人"},
                "王五": {"role": "证人/被害人"},
            },
            "edges": [],
        }
        stats = _build_network_summary(network)
        self.assertEqual(stats["当事人"], 1)
        self.assertEqual(stats["证人/被害人"], 2)


class TestMaskName(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(_mask_name("张三"), "张*")
        self.assertEqual(_mask_name("欧阳锋"), "欧阳*")
        self.assertEqual(_mask_name(""), "")


class TestGenerateStrategy(unittest.TestCase):
    def test_investigation(self):
        s = _generate_strategy_summary("侦查阶段", 10, 2)
        self.assertIn("侦查阶段", s)
        self.assertIn("2 处", s)

    def test_trial(self):
        s = _generate_strategy_summary("审判阶段", 30, 0)
        self.assertIn("审判阶段", s)


class TestGenerateNextSteps(unittest.TestCase):
    def test_investigation(self):
        steps = _generate_next_steps("侦查阶段")
        self.assertTrue(any("取保候审" in s for s in steps))

    def test_trial(self):
        steps = _generate_next_steps("审判阶段")
        self.assertTrue(any("开庭" in s for s in steps))


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            content = generate_markdown_report(
                {"suspect_name": "张三", "crime_name": "诈骗罪", "case_stage": "侦查阶段"},
                timeline=["2024年1月5日：刑事拘留"],
                network_stats={"当事人": 1, "证人": 2},
                strategy="测试策略",
                next_steps=["步骤1", "步骤2"],
                issues_count=1,
                output_path=str(path),
            )
            self.assertIn("案件进展报告（家属版）", content)
            self.assertIn("张*", content)
            self.assertIn("测试策略", content)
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
