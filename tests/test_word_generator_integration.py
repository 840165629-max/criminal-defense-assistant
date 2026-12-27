#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
word_generator 集成测试

运行方式:
  cd ~/.config/agents/skills/criminal-defense-assistant
  python3 -m pytest tests/test_word_generator_integration.py -v
  或
  python3 tests/test_word_generator_integration.py
"""

import sys
import os
import re
import unittest
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from word_generator import LegalDocumentGenerator


class TestWordGeneratorIntegration(unittest.TestCase):
    """测试 LegalDocumentGenerator 核心集成流程"""

    def setUp(self):
        self.gen = LegalDocumentGenerator()
        self.tmpdir = Path(tempfile.mkdtemp(prefix="wg_test_"))

    def tearDown(self):
        import shutil
        if self.tmpdir.exists():
            shutil.rmtree(self.tmpdir)

    def _read_docx_xml(self, docx_path):
        with zipfile.ZipFile(docx_path, 'r') as zf:
            return zf.read('word/document.xml').decode('utf-8')

    def test_generate_document_creates_valid_docx(self):
        """测试能生成有效的 Word 文档，且包含模板格式元素"""
        content = (
            "# 关于李四涉嫌故意伤害罪一案\n"
            "## 审查起诉阶段法律意见书\n\n"
            "致：杭州市滨江区人民检察院\n\n"
            "辩护人认为李四的行为不构成故意伤害罪。\n\n"
            "此致\n杭州市滨江区人民检察院\n\n"
            "北京天驰君泰（杭州）律师事务所\n辩护人：胡枢鹏\n2026年4月15日\n"
        )
        output = self.gen.generate_document(
            content,
            doc_type='审查起诉阶段法律意见书',
            output_path=self.tmpdir / 'test.docx',
            suspect_name='李四',
            crime_name='故意伤害罪',
            skip_validation=True
        )
        self.assertTrue(Path(output).exists())

        xml = self._read_docx_xml(output)
        # 必须包含 footnotePr（模板克隆成功）
        self.assertIn('footnotePr', xml)
        # 必须包含 header 引用、不包含 footer 引用（v1.19 起仅页眉、无页脚）
        self.assertIn('headerReference', xml)
        self.assertNotIn('footerReference', xml)

    def test_generate_document_blocks_on_validation_error(self):
        """测试未 skip_validation 时，inline 脚注引用会阻断生成"""
        content = "犯罪嫌疑人在证据卷P217中的供述存在矛盾。"
        with self.assertRaises(RuntimeError) as ctx:
            self.gen.generate_document(
                content,
                doc_type='审查起诉阶段法律意见书',
                output_path=self.tmpdir / 'blocked.docx',
                suspect_name='张三',
                crime_name='盗窃罪'
            )
        self.assertIn("质检未通过", str(ctx.exception))

    def test_generate_document_skip_validation_allows_bad_content(self):
        """测试 skip_validation=True 时，即使有 inline 引用也能生成"""
        content = "犯罪嫌疑人在证据卷P217中的供述存在矛盾。"
        output = self.gen.generate_document(
            content,
            doc_type='审查起诉阶段法律意见书',
            output_path=self.tmpdir / 'skipped.docx',
            suspect_name='张三',
            crime_name='盗窃罪',
            skip_validation=True
        )
        self.assertTrue(Path(output).exists())

    def test_filename_sanitization_prevents_path_traversal(self):
        """测试文件名安全过滤能防止路径遍历字符"""
        output = self.gen.generate_document(
            "正文",
            doc_type='审查起诉阶段法律意见书',
            output_path=None,
            suspect_name='../evil',
            crime_name='test',
            skip_validation=True
        )
        filename = Path(output).name
        self.assertNotIn('..', filename)
        self.assertNotIn('/', filename)
        # 清理桌面临时文件
        Path(output).unlink(missing_ok=True)

    def test_generate_document_injects_markdown_footnotes(self):
        """测试 Markdown 风格脚注 [^N] 能自动转换为 Word 脚注"""
        content = (
            "# 关于赵六涉嫌抢劫罪一案\n"
            "## 审查起诉阶段法律意见书\n\n"
            "致：杭州市滨江区人民检察院\n\n"
            "辩护人认为赵六的行为不构成抢劫罪。[^1] 类似案件中，法院作出了不同认定。[^2]\n\n"
            "[^1]: 卷三第45-48页，2026年3月5日讯问笔录，第一次讯问。\n"
            "[^2]: （2024）浙01刑终123号，杭州市中级人民法院，2024年6月1日。\n\n"
            "此致\n杭州市滨江区人民检察院\n\n"
            "北京天驰君泰（杭州）律师事务所\n辩护人：胡枢鹏\n2026年4月15日\n"
        )
        output = self.gen.generate_document(
            content,
            doc_type='审查起诉阶段法律意见书',
            output_path=self.tmpdir / 'footnote.docx',
            suspect_name='赵六',
            crime_name='抢劫罪',
            skip_validation=True
        )
        xml = self._read_docx_xml(output)
        # 必须包含两个 footnoteReference
        refs = re.findall(r'<w:footnoteReference[^/]*/>', xml)
        self.assertGreaterEqual(len(refs), 2)
        # 必须包含 footnote 条目（在 footnotes.xml 中验证）
        with zipfile.ZipFile(output, 'r') as zf:
            fn = zf.read('word/footnotes.xml').decode('utf-8')
            self.assertIn('卷三第45-48页', fn)
            self.assertIn('（2024）浙01刑终123号', fn)
        # 脚注定义段落不应再留在正文中
        self.assertNotIn('[ ^1]:', xml.replace(' ', ''))

    def test_default_filename_contains_涉嫌(self):
        """测试默认文件名包含'涉嫌'二字"""
        output = self.gen.generate_document(
            "正文",
            doc_type='审查起诉阶段法律意见书',
            output_path=None,
            suspect_name='王五',
            crime_name='诈骗罪',
            skip_validation=True
        )
        filename = Path(output).name
        self.assertIn('_涉嫌诈骗罪_', filename)
        Path(output).unlink(missing_ok=True)


class TestMergeTrialDocuments(unittest.TestCase):
    """测试合并审判阶段文书"""

    def setUp(self):
        self.gen = LegalDocumentGenerator()
        self.tmpdir = Path(tempfile.mkdtemp(prefix="wg_merge_test_"))

    def tearDown(self):
        import shutil
        if self.tmpdir.exists():
            shutil.rmtree(self.tmpdir)

    def test_merge_empty_list_returns_none(self):
        result = self.gen.merge_trial_documents([], self.tmpdir / 'merged.docx')
        self.assertIsNone(result)

    def test_merge_single_document(self):
        doc1 = self.tmpdir / 'doc1.docx'
        self.gen.generate_document(
            "辩护词正文", doc_type='辩护词',
            output_path=doc1, suspect_name='A', crime_name='B',
            skip_validation=True
        )
        result = self.gen.merge_trial_documents([str(doc1)], self.tmpdir / 'merged.docx')
        self.assertIsNotNone(result)
        self.assertTrue(Path(result).exists())

    def test_merge_multiple_documents(self):
        doc1 = self.tmpdir / 'doc1.docx'
        doc2 = self.tmpdir / 'doc2.docx'
        self.gen.generate_document(
            "发问提纲正文", doc_type='发问提纲',
            output_path=doc1, suspect_name='A', crime_name='B',
            skip_validation=True
        )
        self.gen.generate_document(
            "质证意见正文", doc_type='质证意见书',
            output_path=doc2, suspect_name='A', crime_name='B',
            skip_validation=True
        )
        result = self.gen.merge_trial_documents([str(doc1), str(doc2)], self.tmpdir / 'merged.docx')
        self.assertIsNotNone(result)
        self.assertTrue(Path(result).exists())


if __name__ == '__main__':
    unittest.main()
