#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
judge_profile_builder 法官画像系统（数据库版）单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.judge_profile_builder import (
    ensure_db, get_or_create_judge, insert_case, get_cases_by_judge,
    list_judges, get_judge_by_name, build_profile, save_profile,
    parse_document, extract_judge_name_from_text, extract_case_type,
    extract_outcome, extract_sentence_info, extract_defense_adoption,
    generate_markdown_report
)


class TestDBOperations(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test.db"
        ensure_db(str(self.db_path))
        import sqlite3
        self.conn = sqlite3.connect(str(self.db_path))

    def tearDown(self):
        self.conn.close()
        self.tmpdir.cleanup()

    def test_get_or_create_judge(self):
        jid = get_or_create_judge(self.conn, "张三", "杭州中院", "审判长")
        self.assertIsInstance(jid, int)
        jid2 = get_or_create_judge(self.conn, "张三")
        self.assertEqual(jid, jid2)

    def test_insert_and_get_cases(self):
        jid = get_or_create_judge(self.conn, "李四", "宁波中院")
        case_data = {
            "case_no": "（2024）浙02刑初1号",
            "case_type": "刑事",
            "crime": "盗窃罪",
            "outcome": "有罪判决",
            "sentence_info": {"probation": False, "fixed_term_months": 12},
            "defense_adoption": "部分采纳",
            "evidence_attitudes": {"重视鉴定意见": 1},
            "trial_styles": {"说理充分": 2},
            "text_snippet": "snippet",
            "file_path": str(Path(tempfile.mkdtemp()) / "a.md"),
        }
        insert_case(self.conn, jid, case_data)
        cases = get_cases_by_judge(self.conn, jid)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["crime"], "盗窃罪")
        self.assertEqual(cases[0]["sentence_info"]["fixed_term_months"], 12)

    def test_list_judges(self):
        get_or_create_judge(self.conn, "王五", "温州中院")
        judges = list_judges(self.conn)
        self.assertEqual(len(judges), 1)
        self.assertEqual(judges[0]["name"], "王五")

    def test_build_and_save_profile(self):
        jid = get_or_create_judge(self.conn, "赵六", "绍兴中院")
        case_data = {
            "case_no": "", "case_type": "刑事", "crime": "诈骗罪",
            "outcome": "有罪判决", "sentence_info": {"probation": True},
            "defense_adoption": "全部采纳",
            "evidence_attitudes": {"严格程序": 1},
            "trial_styles": {"主动发问": 1},
            "text_snippet": "", "file_path": "",
        }
        insert_case(self.conn, jid, case_data)
        cases = get_cases_by_judge(self.conn, jid)
        judge_info = get_judge_by_name(self.conn, "赵六")
        profile = build_profile(cases, judge_info)
        self.assertEqual(profile["total"], 1)
        self.assertEqual(profile["outcomes"]["有罪判决"], 1)
        save_profile(self.conn, jid, profile)


class TestTextParsing(unittest.TestCase):
    def test_extract_judge_name(self):
        text = "审判长：张三\n审判员：李四"
        self.assertEqual(extract_judge_name_from_text(text), "张三")

    def test_extract_case_type(self):
        self.assertEqual(extract_case_type("本案为刑事案件"), "刑事")

    def test_extract_outcome(self):
        self.assertEqual(extract_outcome("判决无罪"), "无罪判决")

    def test_extract_sentence_info(self):
        info = extract_sentence_info("判处有期徒刑3年，缓刑4年，罚金50,000元")
        self.assertEqual(info["fixed_term_months"], 36)
        self.assertEqual(info["probation_years"], 4)
        self.assertEqual(info["fine"], 50000)

    def test_extract_defense_adoption(self):
        self.assertEqual(extract_defense_adoption("辩护意见成立，予以采纳"), "全部采纳")

    def test_parse_document(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "判决.md"
            p.write_text(
                "审判长：张三\n杭州市中级人民法院\n"
                "（2024）浙01刑初123号\n"
                "被告人李四涉嫌盗窃罪一案。\n"
                "经审理查明，被告人李四于2024年1月5日在杭州市某商场实施盗窃行为。\n"
                "本院认为，被告人李四的行为已构成盗窃罪。\n"
                "判处有期徒刑1年，缓刑2年。\n"
                "辩护意见予以采纳。\n"
                "鉴定意见合法有效，予以采信。\n"
                "经本院审查，理由如下：被告人具有自首情节，依法可以从轻处罚。\n",
                encoding="utf-8",
            )
            data = parse_document(p)
            self.assertIsNotNone(data)
            self.assertEqual(data["judge_name"], "张三")
            self.assertEqual(data["court"], "杭州市中级人民法院")
            self.assertEqual(data["case_type"], "刑事")
            self.assertEqual(data["outcome"], "有罪判决")


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            stats = {
                "total": 5,
                "case_types": {"刑事": 3, "民事": 2},
                "crimes": {"盗窃罪": 2, "诈骗罪": 1},
                "outcomes": {"有罪判决": 4, "无罪判决": 1},
                "sentences": [
                    {"probation": True, "fixed_term_months": 12},
                    {"probation": False, "fixed_term_months": 24},
                ],
                "defense_adoption": {"全部采纳": 2, "部分采纳": 2, "不予采纳": 1},
                "evidence_attitudes": {"重视鉴定意见": 3, "严格程序": 2},
                "trial_styles": {"说理充分": 4, "主动发问": 2},
                "judge_info": {"name": "张三", "court": "杭州市中级人民法院", "title": "审判长"},
            }
            content = generate_markdown_report(stats, "张三", str(path))
            self.assertIn("张三 法官画像与庭审应对策略报告", content)
            self.assertIn("刑事", content)
            self.assertIn("盗窃罪", content)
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
