#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
word_generator 单元测试

运行方式:
  cd ~/.config/agents/skills/criminal-defense-assistant
  python3 -m pytest tests/test_word_generator.py -v
  或
  python3 tests/test_word_generator.py
"""

import sys
import os
import unittest

# 将技能根目录加入路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from word_generator import MarkdownParser, LegalDocumentGenerator


class TestMarkdownParser(unittest.TestCase):
    """测试 MarkdownParser 解析逻辑"""
    
    def setUp(self):
        self.parser = MarkdownParser()
    
    def test_parse_case_title_and_doc_title(self):
        """测试案件标题和文书标题拆分"""
        content = "# 关于张三涉嫌诈骗罪一案的法律意见书\n\n正文内容"
        result = self.parser.parse(content)
        self.assertEqual(result[0], ('case_title', '关于张三涉嫌诈骗罪一案'))
        self.assertEqual(result[1], ('doc_title', '法律意见书'))
    
    def test_parse_headings(self):
        """测试各级标题解析"""
        content = """
## 二级标题
### 三级标题
#### 四级标题
##### 五级标题
###### 六级标题
"""
        result = self.parser.parse(content)
        self.assertIn(('heading', '二级标题', 2), result)
        self.assertIn(('heading', '三级标题', 3), result)
        self.assertIn(('heading', '四级标题', 4), result)
        self.assertIn(('heading', '五级标题', 4), result)
        self.assertIn(('heading', '六级标题', 4), result)
    
    def test_parse_recipient_and_salutation(self):
        """测试收信方和称呼解析"""
        content = "**致：杭州市滨江区人民检察院**\n\n尊敬的承办检察官：\n\n正文"
        result = self.parser.parse(content)
        self.assertIn(('recipient', '**致：杭州市滨江区人民检察院**'), result)
        self.assertIn(('salutation', '尊敬的承办检察官：'), result)
    
    def test_parse_gonganju_recipient(self):
        """测试公安机关抬头解析"""
        content = "**致：金华市公安局**\n\n尊敬的承办警官：\n\n正文"
        result = self.parser.parse(content)
        self.assertIn(('recipient', '**致：金华市公安局**'), result)
        self.assertIn(('salutation', '尊敬的承办警官：'), result)
    
    def test_parse_closing_address(self):
        """测试此致后的收信方解析"""
        content = "此致\n\n杭州市滨江区人民检察院\n\n辩护人：胡枢鹏律师"
        result = self.parser.parse(content)
        self.assertIn(('closing', '此致'), result)
        self.assertIn(('closing_address', '杭州市滨江区人民检察院'), result)
    
    def test_parse_list_items(self):
        """测试列表项解析"""
        content = "- 项目一\n- 项目二\n1. 编号一\n2. 编号二"
        result = self.parser.parse(content)
        lists = [r for r in result if r[0] == 'list']
        self.assertEqual(len(lists), 4)
        self.assertEqual(lists[0], ('list', 1, 'bullet', '项目一'))
        self.assertEqual(lists[2], ('list', 1, 'number', '编号一'))
    
    def test_parse_chinese_heading(self):
        """测试中文数字标题解析"""
        content = "一、案件事实\n二、法律依据\n三、辩护意见"
        result = self.parser.parse(content)
        self.assertIn(('heading', '一、案件事实', 2), result)
        self.assertIn(('heading', '二、法律依据', 2), result)
        self.assertIn(('heading', '三、辩护意见', 2), result)
    
    def test_parse_table(self):
        """测试表格解析"""
        content = "| 项目 | 内容 |\n|------|------|\n| 姓名 | 张三 |\n| 罪名 | 诈骗罪 |"
        result = self.parser.parse(content)
        tables = [r for r in result if r[0] == 'table']
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0][1], [['项目', '内容'], ['姓名', '张三'], ['罪名', '诈骗罪']])
    
    def test_parse_signature(self):
        """测试落款签名解析"""
        content = "辩护人：胡枢鹏律师\n2026年4月15日\n北京天驰君泰（杭州）律师事务所"
        result = self.parser.parse(content)
        sigs = [r for r in result if r[0] == 'signature']
        self.assertEqual(len(sigs), 2)
    
    def test_parse_date(self):
        """测试日期解析"""
        content = "2026年4月15日\n二〇二六年四月十五日"
        result = self.parser.parse(content)
        self.assertIn(('date', '2026年4月15日'), result)
        self.assertIn(('date', '二〇二六年四月十五日'), result)


class TestLegalDocumentGenerator(unittest.TestCase):
    """测试 LegalDocumentGenerator 基础功能"""
    
    def setUp(self):
        self.gen = LegalDocumentGenerator()
    
    def test_is_trial_document(self):
        """测试审判阶段文书判断"""
        self.assertTrue(self.gen.is_trial_document('辩护词'))
        self.assertTrue(self.gen.is_trial_document('质证意见'))
        self.assertFalse(self.gen.is_trial_document('取保候审申请书'))
        self.assertFalse(self.gen.is_trial_document('审查起诉阶段法律意见书'))
    
    def test_get_template_path_fallback(self):
        """测试模板回退机制"""
        path = self.gen.get_template_path('不存在的文书类型')
        self.assertIn('审查起诉阶段法律意见书.docx', path)
    
    def test_clean_markdown_text(self):
        """测试Markdown文本清理"""
        text = "**加粗文本**"
        cleaned = self.gen.clean_markdown_text(text)
        self.assertEqual(cleaned, "加粗文本")


if __name__ == '__main__':
    unittest.main()
