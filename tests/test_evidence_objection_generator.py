#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
质证意见生成器单元测试
"""

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from evidence_objection_generator import (
    EvidenceObjectionGenerator,
    convert_from_interrogation_issues,
    convert_from_timeline_issues,
    map_issue_type,
)


class TestGenerateObjection(unittest.TestCase):
    def setUp(self):
        self.gen = EvidenceObjectionGenerator()

    def test_illegal_location(self):
        result = self.gen.generate_objection(
            "讯问笔录", "张三讯问笔录（卷二P45-50）", "讯问地点非法",
            detail="某宾馆302房间"
        )
        self.assertEqual(result["category"], "合法性")
        self.assertIn("某宾馆302房间", result["paragraph"])
        self.assertIn("合法性", result["paragraph"])

    def test_fatigue(self):
        result = self.gen.generate_objection(
            "讯问笔录", "张三讯问笔录", "疲劳审讯",
            detail="14.0小时"
        )
        self.assertEqual(result["category"], "合法性")
        self.assertIn("14.0小时", result["paragraph"])

    def test_unknown_issue(self):
        result = self.gen.generate_objection(
            "书证", "某合同", "未知问题", detail="其他"
        )
        self.assertIn("某合同", result)


class TestGenerateObjections(unittest.TestCase):
    def setUp(self):
        self.gen = EvidenceObjectionGenerator()

    def test_multi_issues(self):
        item = {
            "evidence_type": "讯问笔录",
            "evidence_name": "张三第一次讯问笔录",
            "subject": "张三",
            "issues": [
                {"type": "讯问地点非法", "detail": "某宾馆"},
                {"type": "疲劳审讯", "detail": "15小时"},
            ]
        }
        results = self.gen.generate_objections(item)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["category"], "合法性")
        self.assertEqual(results[1]["category"], "合法性")


class TestFullDocument(unittest.TestCase):
    def setUp(self):
        self.gen = EvidenceObjectionGenerator()

    def test_group_by_category(self):
        items = [
            {
                "evidence_type": "讯问笔录",
                "evidence_name": "笔录A",
                "issues": [{"type": "讯问地点非法", "detail": "宾馆"}]
            },
            {
                "evidence_type": "鉴定意见",
                "evidence_name": "鉴定A",
                "issues": [{"type": "鉴定逻辑跳跃", "detail": "无含量换算"}]
            },
            {
                "evidence_type": "书证",
                "evidence_name": "合同B",
                "issues": [{"type": "关联性不足", "detail": ""}]
            }
        ]
        md = self.gen.generate_full_document(items)
        self.assertIn("# 质证意见", md)
        self.assertIn("## 一、对证据合法性的异议", md)
        self.assertIn("## 一、对证据真实性的异议", md)
        self.assertIn("## 一、对证据关联性的异议", md)


class TestConvertFromInterrogation(unittest.TestCase):
    def test_convert(self):
        records = [
            {"source": "笔录1.txt", "type": "讯问笔录", "subject": "张三"}
        ]
        issues = [
            {"record": "笔录1.txt", "level": "error", "message": "讯问地点为某宾馆，存在风险"},
            {"type": "侦查人员时间冲突", "level": "error", "message": "李四时间冲突"},
        ]
        items = convert_from_interrogation_issues(records, issues)
        self.assertTrue(any(i["issues"][0]["type"] == "讯问地点非法" for i in items if i["evidence_name"] == "讯问笔录（笔录1.txt）"))
        self.assertTrue(any(i["issues"][0]["type"] == "侦查人员时间冲突" for i in items))


class TestMapIssueType(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(map_issue_type({"message": "讯问地点为某宾馆"}), "讯问地点非法")
        self.assertEqual(map_issue_type({"message": "时长约26小时"}), "连续讯问超24小时")
        self.assertEqual(map_issue_type({"message": "疲劳审讯风险"}), "疲劳审讯")


class TestConvertFromTimeline(unittest.TestCase):
    def test_spatial_conflict(self):
        issues = [
            {"type": "同一主体空间冲突", "level": "error", "message": "张三同时在看守所和公安局"}
        ]
        items = convert_from_timeline_issues([], issues)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["issues"][0]["type"], "同一主体空间冲突")

    def test_first_interrogation(self):
        issues = [
            {"type": "首次讯问程序存疑", "level": "warning", "message": "'张三'首次讯问时间早于拘留时间"}
        ]
        items = convert_from_timeline_issues([], issues)
        self.assertEqual(items[0]["subject"], "张三")
        self.assertEqual(items[0]["issues"][0]["type"], "首次讯问程序存疑")


if __name__ == "__main__":
    unittest.main()
