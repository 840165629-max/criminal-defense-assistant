#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
document_validator 规则引擎单元测试

运行方式:
  cd ~/.config/agents/skills/criminal-defense-assistant
  python3 -m pytest tests/test_document_validator.py -v
  或
  python3 tests/test_document_validator.py
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.document_validator import DocumentValidator


class TestValidateLegalCitations(unittest.TestCase):
    """测试法条引用校验"""

    def test_valid_criminal_procedure_article(self):
        content = "根据《刑事诉讼法》第67条规定..."
        v = DocumentValidator(content, crime="盗窃罪")
        v.validate_legal_citations()
        self.assertFalse(any(i["category"] == "法条引用" and i["severity"] == "error" for i in v.issues))

    def test_suspicious_crime_article(self):
        content = "依据《刑法》第9999条，嫌疑人构成犯罪..."
        v = DocumentValidator(content, crime="盗窃罪")
        v.validate_legal_citations()
        warns = [w for w in v.warnings if w["category"] == "法条引用"]
        self.assertTrue(len(warns) > 0)
        self.assertIn("刑法第9999条", warns[0]["message"])

    def test_missing_research_indicator_warning(self):
        content = "《刑法》第264条规定了盗窃罪。"
        v = DocumentValidator(content, crime="盗窃罪")
        v.validate_legal_citations()
        warns = [w for w in v.warnings if w["category"] == "法条引用验证"]
        self.assertTrue(len(warns) > 0)


class TestValidateRecipientLevel(unittest.TestCase):
    """测试收信方来源校验"""

    def test_valid_recipient(self):
        content = "**致：杭州市滨江区人民检察院**\n\n正文"
        v = DocumentValidator(content)
        v.validate_recipient_level()
        passed = [p for p in v.passed if p["category"] == "收信方来源"]
        self.assertEqual(len(passed), 1)

    def test_provincial_level_allowed(self):
        """省级单位不再被禁止，只要用户明确指定即可"""
        content = "**致：浙江省人民检察院**\n\n正文"
        v = DocumentValidator(content)
        v.validate_recipient_level()
        passed = [p for p in v.passed if p["category"] == "收信方来源"]
        self.assertEqual(len(passed), 1)
        errors = [i for i in v.issues if i["category"] == "收信方来源"]
        self.assertEqual(len(errors), 0)

    def test_missing_recipient_is_blocking(self):
        content = "正文内容，没有抬头"
        v = DocumentValidator(content)
        v.validate_recipient_level()
        errors = [i for i in v.issues if i["category"] == "收信方来源"]
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["severity"], "error")

    def test_placeholder_recipient_is_blocking(self):
        content = "**致：某某区人民检察院**\n\n正文"
        v = DocumentValidator(content)
        v.validate_recipient_level()
        errors = [i for i in v.issues if i["category"] == "收信方来源"]
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["severity"], "error")


class TestValidateNameConsistency(unittest.TestCase):
    """测试姓名一致性校验"""

    def test_name_missing(self):
        content = "犯罪嫌疑人李四在归案后..."
        v = DocumentValidator(content, suspect_name="张三")
        v.validate_name_consistency()
        errors = [i for i in v.issues if i["category"] == "姓名一致性"]
        self.assertEqual(len(errors), 1)

    def test_name_present(self):
        content = "犯罪嫌疑人张三在归案后配合调查。"
        v = DocumentValidator(content, suspect_name="张三")
        v.validate_name_consistency()
        passed = [p for p in v.passed if p["category"] == "姓名一致性"]
        self.assertEqual(len(passed), 1)

    def test_similar_name_typo(self):
        content = "犯罪嫌疑人：张三在归案后，另一份材料中记载犯罪嫌疑人：张二。"
        v = DocumentValidator(content, suspect_name="张三")
        v.validate_name_consistency()
        errors = [i for i in v.issues if i["category"] == "姓名一致性"]
        self.assertTrue(any("张二" in e["message"] for e in errors))


class TestValidateNumbers(unittest.TestCase):
    """测试金额/数字校验"""

    def test_normal_amount(self):
        content = "涉案金额50000元。"
        v = DocumentValidator(content)
        v.validate_numbers()
        passed = [p for p in v.passed if p["category"] == "金额校验"]
        self.assertEqual(len(passed), 1)

    def test_future_date(self):
        content = "案发日期2030年1月1日。"
        v = DocumentValidator(content)
        v.validate_numbers()
        errors = [i for i in v.issues if i["category"] == "日期校验"]
        self.assertEqual(len(errors), 1)


class TestValidateLogic(unittest.TestCase):
    """测试逻辑一致性校验"""

    def test_innocence_and_plea_conflict(self):
        content = "被告人无罪。同时被告人认罪认罚，愿意接受处罚。"
        v = DocumentValidator(content)
        v.validate_logic()
        errors = [i for i in v.issues if i["category"] == "逻辑一致性"]
        self.assertTrue(any("无罪" in e["message"] and "认罪认罚" in e["message"] for e in errors))

    def test_surrender_and_confess_warning(self):
        content = "被告人具有自首情节，且有坦白表现。"
        v = DocumentValidator(content)
        v.validate_logic()
        warns = [w for w in v.warnings if w["category"] == "逻辑一致性"]
        self.assertTrue(any("自首" in w["message"] and "坦白" in w["message"] for w in warns))


class TestValidateFootnotes(unittest.TestCase):
    """测试脚注引用合规性校验"""

    def test_inline_evidence_without_footnote_is_blocking(self):
        content = "犯罪嫌疑人在证据卷P217中的供述与在案证据矛盾。"
        v = DocumentValidator(content)
        v.validate_footnotes()
        self.assertTrue(v.is_blocking())
        errors = [i for i in v.issues if i["category"] == "脚注引用合规性"]
        self.assertTrue(len(errors) > 0)

    def test_inline_case_number_without_footnote_is_blocking(self):
        content = "类似案件中，（2024）浙01刑终123号判决作出了认定。"
        v = DocumentValidator(content)
        v.validate_footnotes()
        self.assertTrue(v.is_blocking())

    def test_inline_academic_without_footnote_is_blocking(self):
        content = "张明楷：《刑法学》认为该行为不构成犯罪。"
        v = DocumentValidator(content)
        v.validate_footnotes()
        self.assertTrue(v.is_blocking())

    def test_with_footnote_indicator_becomes_warning_only(self):
        content = "犯罪嫌疑人表示愿意配合调查。①\n\n①：卷三第45-48页，2026年3月5日讯问笔录。"
        v = DocumentValidator(content)
        v.validate_footnotes()
        self.assertFalse(v.is_blocking())
        warns = [w for w in v.warnings if w["category"] == "脚注引用合规性"]
        self.assertTrue(len(warns) > 0)

    def test_no_inline_citation_passes(self):
        content = "辩护人认为被告人的行为不构成犯罪。"
        v = DocumentValidator(content)
        v.validate_footnotes()
        self.assertFalse(v.is_blocking())
        passed = [p for p in v.passed if p["category"] == "脚注引用合规性"]
        self.assertEqual(len(passed), 1)


class TestValidateResearchSource(unittest.TestCase):
    """测试检索合规性校验"""

    def test_missing_source_indicator(self):
        content = "辩护人认为张三不构成犯罪。"
        v = DocumentValidator(content)
        v.validate_research_source()
        warns = [w for w in v.warnings if w["category"] == "检索合规性"]
        self.assertEqual(len(warns), 1)

    def test_has_research_indicator(self):
        content = "辩护人认为张三不构成犯罪（来源：元典法条检索）。"
        v = DocumentValidator(content)
        v.validate_research_source()
        passed = [p for p in v.passed if p["category"] == "检索合规性"]
        self.assertEqual(len(passed), 1)


class TestValidateLawEffectiveness(unittest.TestCase):
    """测试法条时效性校验"""

    def test_expired_law_is_blocking(self):
        content = "根据已废止的《关于办理诈骗案件的司法解释》（已失效），本案应认定为诈骗罪。"
        v = DocumentValidator(content)
        v.validate_law_effectiveness()
        self.assertTrue(v.is_blocking())
        errors = [i for i in v.issues if i['category'] == '法条时效性']
        self.assertTrue(len(errors) > 0)

    def test_effective_law_passes(self):
        content = "根据《刑法》（现行有效）第264条，盗窃罪是指……"
        v = DocumentValidator(content)
        v.validate_law_effectiveness()
        passed = [p for p in v.passed if p['category'] == '法条时效性']
        self.assertEqual(len(passed), 1)

    def test_unchecked_law_warns(self):
        content = "根据《刑法》第264条，盗窃罪是指……"
        v = DocumentValidator(content)
        v.validate_law_effectiveness()
        warns = [w for w in v.warnings if w['category'] == '法条时效性']
        self.assertTrue(len(warns) > 0)


class TestFullValidation(unittest.TestCase):
    """测试完整校验流程"""

    def test_clean_document_passes_without_blocking(self):
        content = (
            "# 关于张三涉嫌盗窃罪一案\n"
            "## 审查起诉阶段法律意见书\n\n"
            "致：杭州市滨江区人民检察院\n\n"
            "辩护人认为张三的行为不构成盗窃罪（现行有效）。\n\n"
            "此致\n杭州市滨江区人民检察院\n\n"
            "北京天驰君泰（杭州）律师事务所\n辩护人：胡枢鹏\n2026年4月15日\n"
        )
        v = DocumentValidator(content, suspect_name="张三", crime="盗窃罪")
        v.validate()
        self.assertFalse(v.is_blocking())

    def test_dirty_document_is_blocking(self):
        content = (
            "**致：某某区人民检察院**\n\n"
            "犯罪嫌疑人李四依据《刑法》第9999条构成犯罪。\n"
            "证据卷P217显示其有罪。\n"
            "被告人无罪且认罪认罚。\n"
            "案发日期2030年1月1日。\n"
            "根据已废止的司法解释。\n"
        )
        v = DocumentValidator(content, suspect_name="张三", crime="盗窃罪")
        v.validate()
        self.assertTrue(v.is_blocking())


if __name__ == '__main__':
    unittest.main()
