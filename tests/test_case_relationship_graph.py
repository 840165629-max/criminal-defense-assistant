#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人物关系图谱分析器单元测试
"""

import unittest
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from case_relationship_graph import (
    extract_labeled_names,
    extract_names_from_interrogation_records,
    build_relationship_network,
)


class TestExtractLabeledNames(unittest.TestCase):
    def test_basic(self):
        text = """讯问笔录
被讯问人：张三
侦查人员：李四、王五
证人：赵六
"""
        names = extract_labeled_names(text)
        self.assertEqual(names.get("张三"), "当事人")
        self.assertEqual(names.get("李四"), "侦查人员")
        self.assertEqual(names.get("王五"), "侦查人员")
        self.assertEqual(names.get("赵六"), "证人/被害人")

    def test_filter_noise(self):
        text = "被讯问人：性别男"
        names = extract_labeled_names(text)
        self.assertNotIn("性别男", names)


class TestBuildNetwork(unittest.TestCase):
    def test_from_records(self):
        records = [
            {"source": "笔录1.txt", "subject": "张三", "investigators": ["李四"], "recorder": "王五"},
            {"source": "笔录2.txt", "subject": "张三", "investigators": ["李四", "赵六"], "recorder": "王五"},
        ]
        network = build_relationship_network(interrogation_records=records)
        self.assertEqual(network["nodes"]["张三"]["role"], "当事人")
        self.assertEqual(network["nodes"]["李四"]["role"], "侦查人员")
        # 边：李四-张三（讯问），赵六-张三（讯问），王五-张三（讯问）
        edge_types = [e[2]["type"] for e in network["edges"]]
        self.assertIn("讯问/询问", edge_types)

    def test_from_text_files(self):
        text_files = {
            "文书1.txt": "被讯问人：张三。证人：赵六。",
            "文书2.txt": "被害人：孙七。同案犯：周八。",
        }
        network = build_relationship_network(text_files=text_files)
        self.assertEqual(network["nodes"]["张三"]["role"], "当事人")
        self.assertEqual(network["nodes"]["赵六"]["role"], "证人/被害人")
        self.assertEqual(network["nodes"]["孙七"]["role"], "证人/被害人")
        self.assertEqual(network["nodes"]["周八"]["role"], "同案关系人")
        # 同现边
        cooccur = [e for e in network["edges"] if e[2]["type"] == "同现"]
        self.assertTrue(len(cooccur) > 0)

    def test_role_priority(self):
        text_files = {
            "文书1.txt": "证人：张三。",
            "文书2.txt": "被讯问人：张三。",
        }
        network = build_relationship_network(text_files=text_files)
        self.assertEqual(network["nodes"]["张三"]["role"], "当事人")


class TestMarkdownReport(unittest.TestCase):
    def test_generate(self):
        from case_relationship_graph import generate_markdown_report
        network = {
            "nodes": {
                "张三": {"role": "当事人", "sources": ["笔录1"]},
                "李四": {"role": "侦查人员", "sources": ["笔录1"]},
            },
            "edges": [
                ("李四", "张三", {"type": "讯问/询问", "source": "笔录1"})
            ]
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            path = f.name
        generate_markdown_report(network, path)
        content = Path(path).read_text(encoding='utf-8')
        self.assertIn("# 全案人物关系图谱报告", content)
        self.assertIn("张三", content)
        self.assertIn("李四", content)
        Path(path).unlink()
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
