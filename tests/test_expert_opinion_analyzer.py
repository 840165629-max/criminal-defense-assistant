#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
鉴定意见分析器单元测试
"""

import unittest
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from expert_opinion_analyzer import (
    extract_expert_info,
    check_qualification,
    check_method_validity,
    check_chain_of_custody,
    check_logical_gap,
    analyze_expert_opinion,
)


class TestExtractExpertInfo(unittest.TestCase):
    def test_basic_extraction(self):
        text = """浙江某司法鉴定中心
司法鉴定意见书
鉴定人：李四、王五
执业证号：3301012024001
鉴定方法：GB/T 18566-2001
检材提取时间：2024年1月5日
送检时间：2024年1月10日
鉴定日期：2024年1月15日
鉴定意见：经鉴定，检材中含有毒品成分，应认定为毒品。
"""
        info = extract_expert_info(text)
        self.assertIn("浙江某司法鉴定中心", info["institution"])
        self.assertEqual(info["experts"], ["李四", "王五"])
        self.assertIn("3301012024001", info["license_numbers"])
        self.assertIn("GB/T 18566-2001", info["methods"])
        self.assertEqual(info["material_extraction_date"], datetime(2024, 1, 5))
        self.assertEqual(info["material_submission_date"], datetime(2024, 1, 10))
        self.assertEqual(info["opinion_date"], datetime(2024, 1, 15))
        self.assertIn("应认定为毒品", info["conclusion"])


class TestCheckQualification(unittest.TestCase):
    def test_blacklist_institution(self):
        info = {"institution": "某信息公司司法鉴定所", "experts": ["张三"], "license_numbers": []}
        issues = check_qualification(info)
        self.assertTrue(any(i["type"] == "鉴定机构无资质" for i in issues))

    def test_missing_experts(self):
        info = {"institution": "某司法鉴定中心", "experts": [], "license_numbers": []}
        issues = check_qualification(info)
        self.assertTrue(any(i["type"] == "鉴定人信息缺失" for i in issues))


class TestCheckMethodValidity(unittest.TestCase):
    def test_revoked_method(self):
        info = {"methods": ["GB/T 18566-2001", "常规检验"]}
        issues = check_method_validity(info)
        self.assertTrue(any(i["type"] == "鉴定方法已废止" for i in issues))

    def test_deprecated_keyword(self):
        info = {"methods": ["旧标准检验法"]}
        issues = check_method_validity(info)
        self.assertTrue(any(i["type"] == "鉴定方法存疑" for i in issues))


class TestCheckChainOfCustody(unittest.TestCase):
    def test_long_gap(self):
        info = {
            "material_extraction_date": datetime(2024, 1, 1),
            "material_submission_date": datetime(2024, 1, 10),
            "opinion_date": datetime(2024, 1, 15),
        }
        issues = check_chain_of_custody(info)
        self.assertTrue(any(i["type"] == "检材保管链断裂" for i in issues))

    def test_inverted_dates(self):
        info = {
            "material_extraction_date": datetime(2024, 1, 10),
            "material_submission_date": datetime(2024, 1, 5),
        }
        issues = check_chain_of_custody(info)
        self.assertTrue(any(i["type"] == "检材保管链时序倒置" for i in issues))


class TestCheckLogicalGap(unittest.TestCase):
    def test_strong_conclusion_without_data(self):
        info = {
            "process_text": "对检材进行了观察和分析。",
            "conclusion": "经鉴定，该检材属于毒品。"
        }
        issues = check_logical_gap(info)
        self.assertTrue(any(i["type"] == "鉴定逻辑跳跃" for i in issues))

    def test_numbers_in_conclusion_only(self):
        info = {
            "process_text": "进行了常规检验。",
            "conclusion": "含量为45.6%。"
        }
        issues = check_logical_gap(info)
        self.assertTrue(any(i["type"] == "鉴定逻辑跳跃" for i in issues))

    def test_normal(self):
        info = {
            "process_text": "经高效液相色谱法检测，含量为45.6%。",
            "conclusion": "经鉴定，该检材属于毒品。"
        }
        issues = check_logical_gap(info)
        self.assertEqual(len(issues), 0)


class TestAnalyzeExpertOpinion(unittest.TestCase):
    def test_comprehensive(self):
        text = """杭州某信息公司司法鉴定所
鉴定人：王五
鉴定方法：GB/T 18566-2001、旧标准检验
检材提取时间：2024年1月1日
送检时间：2024年1月10日
鉴定日期：2024年1月8日
鉴定意见：属于毒品。
"""
        result = analyze_expert_opinion(text)
        types = [i["type"] for i in result["issues"]]
        self.assertIn("鉴定机构无资质", types)
        self.assertIn("鉴定方法已废止", types)
        self.assertIn("检材保管链断裂", types)
        self.assertIn("鉴定日期时序倒置", types)
        self.assertIn("鉴定逻辑跳跃", types)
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
