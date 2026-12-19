#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
法律文书自动质检工具

在生成Word文档后自动执行校验，检查常见错误、幻觉风险、格式违规、逻辑矛盾。

用法示例:
  python3 document_validator.py \
    --input "文书.md" \
    --suspect-name "张三" \
    --crime "诈骗罪"
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from datetime import datetime


class DocumentValidator:
    """法律文书质检器"""
    
    # 常见刑法条文黑名单（防止编造）
    VALID_CRIME_ARTICLES = {
        '诈骗罪': ['266'],
        '盗窃罪': ['264'],
        '抢劫罪': ['263'],
        '故意伤害罪': ['234'],
        '强奸罪': ['236'],
        '交通肇事罪': ['133'],
        '危险驾驶罪': ['133-1'],
        '开设赌场罪': ['303-2'],
        '赌博罪': ['303-1'],
        '非法经营罪': ['225'],
        '虚开增值税专用发票罪': ['205'],
        '帮助信息网络犯罪活动罪': ['287-2'],
        '掩饰、隐瞒犯罪所得罪': ['312'],
        '非法吸收公众存款罪': ['176'],
        '集资诈骗罪': ['192'],
        '合同诈骗罪': ['224'],
        '寻衅滋事罪': ['293'],
        '破坏生产经营罪': ['276'],
        '故意杀人罪': ['232'],
        '过失致人死亡罪': ['233'],
        '非法拘禁罪': ['238'],
        '敲诈勒索罪': ['274'],
        '抢夺罪': ['267'],
        '职务侵占罪': ['271'],
        '挪用资金罪': ['272'],
        '非国家工作人员受贿罪': ['163'],
        '对非国家工作人员行贿罪': ['164'],
    }
    
    # 常见程序法条
    VALID_PROCEDURE_ARTICLES = {
        '刑事诉讼法': ['33', '34', '37', '38', '39', '40', '41', '42', '43', '44', '45', '46',
                      '50', '51', '52', '55', '56', '57', '58', '59', '60', '61', '62',
                      '67', '68', '69', '70', '71', '72', '73', '74', '75', '76', '77',
                      '81', '82', '83', '84', '85', '86', '87', '88', '89', '90', '91', '92',
                      '95', '96', '97', '98', '99', '100', '101', '102', '103', '104', '105',
                      '107', '108', '109', '110', '111', '112', '113', '114', '115', '116',
                      '117', '118', '119', '120', '121', '122', '123', '124', '125', '126',
                      '127', '128', '129', '130', '131', '132', '133', '134', '135', '136',
                      '137', '138', '139', '140', '141', '142', '143', '144', '145', '146',
                      '147', '148', '149', '150', '151', '152', '153', '154', '155', '156',
                      '157', '158', '159', '160', '161', '162', '163', '164', '165', '166',
                      '167', '168', '169', '170', '171', '172', '173', '174', '175', '176',
                      '177', '178', '179', '180', '181', '182', '183', '184', '185', '186',
                      '187', '188', '189', '190', '191', '192', '193', '194', '195', '196',
                      '197', '198', '199', '200', '201', '202', '203', '204', '205', '206',
                      '207', '208', '209', '210', '211', '212', '213', '214', '215', '216',
                      '217', '218', '219', '220', '221', '222', '223', '224', '225', '226',
                      '227', '228', '229', '230', '231', '232', '233', '234', '235', '236',
                      '237', '238', '239', '240', '241', '242', '243', '244', '245', '246',
                      '247', '248', '249', '250', '251', '252', '253', '254', '255', '256',
                      '257', '258', '259', '260', '261', '262', '263', '264', '265', '266',
                      '267', '268', '269', '270', '271', '272', '273', '274', '275', '276',
                      '277', '278', '279', '280', '281', '282', '283', '284', '285', '286',
                      '287', '288', '289', '290', '291', '292', '293', '294', '295', '296',
                      '297', '298', '299', '300', '301', '302', '303', '304', '305', '306'],
    }
    
    # 模板占位符/默认抬头黑名单（禁止直接作为正式收信方）
    DEFAULT_RECIPIENT_PLACEHOLDERS = [
        '某某', 'XX', '某区', '某县',
    ]
    
    def __init__(self, content, suspect_name=None, crime=None):
        self.content = content
        self.suspect_name = suspect_name
        self.crime = crime
        self.issues = []
        self.warnings = []
        self.passed = []
    
    def add_issue(self, category, message, severity='error'):
        self.issues.append({'category': category, 'message': message, 'severity': severity})
    
    def add_warning(self, category, message):
        self.warnings.append({'category': category, 'message': message})
    
    def add_passed(self, category, message):
        self.passed.append({'category': category, 'message': message})
    
    # ========== 校验项1：法条引用校验 ==========
    def validate_legal_citations(self):
        """检查是否存在明显编造的法条引用，并提醒使用元典/中国法律资源库核实原文"""
        # 匹配模式：刑法第XXX条、刑事诉讼法第XXX条
        pattern = r'《?([^》]{2,10})》?第\s*([0-9一二三四五六七八九十百零]+)\s*条'
        matches = re.findall(pattern, self.content)
        
        suspicious = []
        for law_name, article in matches:
            article_num = self._chinese_to_arabic(article)
            if '刑事诉讼' in law_name:
                if str(article_num) not in self.VALID_PROCEDURE_ARTICLES.get('刑事诉讼法', []):
                    suspicious.append(f"刑事诉讼法第{article_num}条")
            elif '刑法' in law_name:
                if self.crime and self.crime in self.VALID_CRIME_ARTICLES:
                    valid = self.VALID_CRIME_ARTICLES[self.crime]
                    # 允许引用总则条文（14-31）及常见分则条文
                    common_articles = set()
                    for arts in self.VALID_CRIME_ARTICLES.values():
                        common_articles.update(arts)
                    common_articles.update([str(i) for i in range(14, 32)])
                    if str(article_num) not in common_articles:
                        suspicious.append(f"刑法第{article_num}条")
        
        if suspicious:
            # 去重并限制提示数量
            unique = list(set(suspicious))[:5]
            self.add_warning('法条引用', 
                f"发现以下法条引用请人工复核（建议通过元典或中国法律资源库验证原文）：{', '.join(unique)}")
        else:
            self.add_passed('法条引用', '未发现明显可疑的法条引用')
        
        # 额外提醒：未经检索验证的法条引用
        research_marks = ['前置检索报告', '元典', '中国法律资源库', 'query_laws']
        if matches and not any(m in self.content for m in research_marks):
            self.add_warning('法条引用验证',
                '正文中未检测到检索来源标识。建议生成文书前调用 pre_generation_research.py 进行法条原文验证。')
    
    def _chinese_to_arabic(self, chinese_num):
        """中文数字转阿拉伯数字"""
        chinese_num = chinese_num.strip()
        if chinese_num.isdigit():
            return int(chinese_num)
        mapping = {'一':1, '二':2, '三':3, '四':4, '五':5, '六':6, '七':7, '八':8, '九':9, '十':10, '百':100, '零':0}
        result = 0
        temp = 0
        for char in chinese_num:
            if char in mapping:
                num = mapping[char]
                if num == 100:
                    if temp == 0:
                        temp = 1
                    result += temp * 100
                    temp = 0
                elif num == 10:
                    if temp == 0:
                        temp = 1
                    result += temp * 10
                    temp = 0
                else:
                    temp = temp * 10 + num if temp > 0 else num
        result += temp
        return result
    
    # ========== 校验项2：收信方来源校验 ==========
    def validate_recipient_level(self):
        """检查收信方是否由用户明确指定，严禁AI联想或默认填充。
        支持两种格式：开头"致：XXX"（申请书/意见书类），或结尾"此致\nXXX"（起诉状/上诉状类）"""
        lines = self.content.split('\n')
        # 格式一：开头"致：XXX"（检查前20行）
        for line in lines[:20]:
            line = line.strip()
            if line.startswith('致：') or line.startswith('**致：'):
                recipient = line.replace('**', '').replace('致：', '').strip()
                if not recipient:
                    self.add_issue('收信方来源',
                        "收信方为空，必须向用户确认办案单位名称后方可生成文书", 'error')
                    return
                for placeholder in self.DEFAULT_RECIPIENT_PLACEHOLDERS:
                    if placeholder in recipient:
                        self.add_issue('收信方来源',
                            f"收信方'{recipient}'包含占位符，疑似未向用户确认。必须根据用户提供的实际办案单位名称填写，禁止AI联想或扩充", 'error')
                        return
                self.add_passed('收信方来源', f"收信方'{recipient}'已填写")
                return
        # 格式二：结尾"此致"＋受文机关（起诉状、上诉状、答辩状等，全文扫描）
        nonempty = [l.strip() for l in lines if l.strip()]
        for i, line in enumerate(nonempty):
            if line == '此致' or line == '**此致**':
                if i + 1 < len(nonempty):
                    recipient = nonempty[i + 1].replace('**', '').strip()
                    if not recipient:
                        self.add_issue('收信方来源',
                            "此致后收信方为空，必须向用户确认办案单位名称后方可生成文书", 'error')
                        return
                    for placeholder in self.DEFAULT_RECIPIENT_PLACEHOLDERS:
                        if placeholder in recipient:
                            self.add_issue('收信方来源',
                                f"收信方'{recipient}'包含占位符，疑似未向用户确认。必须根据用户提供的实际办案单位名称填写，禁止AI联想或扩充", 'error')
                            return
                    self.add_passed('收信方来源', f"收信方（此致格式）'{recipient}'已填写")
                    return
        self.add_issue('收信方来源', '未找到明确的收信方（致：XXX 或 此致 XXX），必须向用户确认办案单位名称后方可生成文书', 'error')
    
    # ========== 校验项3：被告人姓名一致性 ==========
    def validate_name_consistency(self):
        """检查被告人姓名是否一致"""
        if not self.suspect_name:
            self.add_warning('姓名一致性', '未提供嫌疑人姓名，跳过校验')
            return
        
        name_pattern = re.compile(re.escape(self.suspect_name))
        count = len(name_pattern.findall(self.content))
        
        if count == 0:
            self.add_issue('姓名一致性', 
                f"正文中未出现嫌疑人姓名'{self.suspect_name}'，可能存在姓名错误", 'error')
        elif count >= 1:
            # 检查是否有其他相似姓名（如张三 vs 张二）
            # 简单检查：如果内容中有"犯罪嫌疑人"但后面跟着的不是该姓名
            other_names = re.findall(r'犯罪嫌疑人[：:]\s*([^，。\n]{2,4})', self.content)
            for name in other_names:
                if name != self.suspect_name and len(name) == len(self.suspect_name):
                    if sum(1 for a, b in zip(name, self.suspect_name) if a != b) == 1:
                        self.add_issue('姓名一致性', 
                            f"发现疑似错写姓名'{name}'（与'{self.suspect_name}'仅一字之差）", 'error')
                        return
            self.add_passed('姓名一致性', f"嫌疑人姓名'{self.suspect_name}'出现{count}次，一致性良好")
    
    # ========== 校验项4：金额/数字校验 ==========
    def validate_numbers(self):
        """检查金额和数字是否有明显异常"""
        # 提取所有金额
        amounts = re.findall(r'(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?\s*元', self.content)
        amounts = [a.replace(',', '') for a in amounts]
        
        if amounts:
            nums = [float(a) for a in amounts]
            if nums:
                max_amount = max(nums)
                if max_amount > 1e12:
                    self.add_warning('金额校验', f"发现异常大额金额：{max_amount}元，请复核")
                else:
                    self.add_passed('金额校验', f"发现{len(nums)}处金额数据，最大金额为{max_amount:,.0f}元")
        
        # 检查日期是否合理
        dates = re.findall(r'(\d{4})年(\d{1,2})月(\d{1,2})日', self.content)
        future_dates = []
        for y, m, d in dates:
            try:
                dt = datetime(int(y), int(m), int(d))
                if dt > datetime.now():
                    future_dates.append(f"{y}年{m}月{d}日")
            except:
                pass
        if future_dates:
            self.add_issue('日期校验', 
                f"发现未来日期：{', '.join(future_dates[:3])}", 'error')
        else:
            self.add_passed('日期校验', '未发现明显的未来日期')
    
    # ========== 校验项5：标题格式校验 ==========
    def validate_title_format(self):
        """检查标题格式是否符合v1.12.0规范"""
        lines = self.content.split('\n')
        
        has_case_title = False
        has_doc_title = False
        
        for line in lines[:10]:
            stripped = line.strip()
            if '一案' in stripped and ('关于' in stripped or '#' in stripped):
                has_case_title = True
            if any(kw in stripped for kw in ['意见书', '申请书', '辩护词', '上诉状', '控告书', '笔录', '报告']):
                if '#' in stripped or stripped.startswith('**') or len(stripped) < 30:
                    has_doc_title = True
        
        if not has_case_title:
            self.add_warning('标题格式', '未检测到标准的案件标题（关于XX涉嫌XX罪一案）')
        if not has_doc_title:
            self.add_warning('标题格式', '未检测到标准的文书标题')
        if has_case_title and has_doc_title:
            self.add_passed('标题格式', '检测到案件标题和文书标题')
    
    # ========== 校验项6：免责声明校验 ==========
    def validate_disclaimer(self):
        """检查是否包含AI辅助生成声明"""
        disclaimer_keywords = ['AI', '人工智能', '辅助生成', '仅供参考', '不构成法律意见']
        has_disclaimer = any(kw in self.content for kw in disclaimer_keywords)
        
        # 只警告，不报错（因为部分正式文书不需要这个）
        if not has_disclaimer:
            self.add_warning('免责声明', 
                '正文未包含AI辅助生成的免责声明。建议在非正式确认稿或给客户预览时附加声明。')
        else:
            self.add_passed('免责声明', '已检测到免责声明相关表述')
    
    # ========== 校验项7：逻辑一致性检查 ==========
    def validate_logic(self):
        """检查常见逻辑矛盾"""
        # 检查1：既主张无罪又主张认罪认罚
        has_innocence = any(kw in self.content for kw in ['无罪', '不构成犯罪', '出罪'])
        has_plea = any(kw in self.content for kw in ['认罪认罚', '认罪悔罪', '愿意认罪'])
        
        if has_innocence and has_plea:
            self.add_issue('逻辑一致性', 
                '文中同时出现"无罪"主张和"认罪认罚"表述，存在明显逻辑矛盾，请检查辩护策略定位', 'error')
        else:
            self.add_passed('逻辑一致性', '未发现无罪辩护与认罪认罚的明显矛盾')
        
        # 检查2：自首与坦白的重复评价
        has_surrender = '自首' in self.content
        has_confess = '坦白' in self.content
        if has_surrender and has_confess:
            self.add_warning('逻辑一致性', 
                '文中同时提及自首和坦白。注意：自首已包含坦白，量刑时不再重复评价坦白情节')
        
        # 检查3：金额计算异常（如盗窃罪数额与量刑档次不匹配）
        if self.crime == '盗窃罪':
            amounts = re.findall(r'(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?\s*元', self.content)
            if amounts:
                nums = [float(a.replace(',', '')) for a in amounts]
                if nums and max(nums) < 3000:
                    self.add_warning('逻辑一致性', 
                        '盗窃金额不足3000元（浙江省标准），若无处额或其他特殊情节，可能不构成犯罪')
    
    # ========== 校验项8：检索合规性校验 ==========
    def validate_research_source(self):
        """检查文书是否基于元典/中国法律资源库检索结果生成"""
        # 检查内容中是否包含检索来源标识或检索报告引用
        indicators = ['前置检索报告', '元典', '元典法条检索',
                      'ydzk.chineselaw.com', 'open.chineselaw.com', '中国法律资源库',
                      'query_laws']
        has_indicator = any(indicator in self.content for indicator in indicators)
        
        if not has_indicator:
            self.add_warning('检索合规性',
                '未检测到元典或中国法律资源库检索来源。根据规范，生成法律文书前必须调用 pre_generation_research.py 进行法规和案例检索。')
        else:
            self.add_passed('检索合规性', '已检测到法律检索来源标识')
    
    # ========== 校验项9：脚注引用合规性 ==========
    def validate_footnotes(self):
        """检查卷宗、判例、学术观点等引用是否使用了脚注形式，严禁 inline 标注"""
        # 必须脚注化的 inline 引用模式
        inline_patterns = [
            # 卷宗页码：卷三第45页、证据卷P217、卷3第45-48页
            (r'卷[一二三四五六七八九十\d]+第\s*\d+[-\d]*\s*页', '卷宗页码引用'),
            # 证据卷PXX
            (r'证据卷\s*P\s*\d+', '卷宗页码引用'),
            # 判例案号：（2020）浙01刑终XXX号、（2024）最高法刑终XX号
            (r'[（(]\d{4}[）)][\u4e00-\u9fa5\d]{0,20}刑[初终核更抗\d]+号', '判例引用'),
            # 司法解释编号
            (r'[（(]法释[〔\[]\d{4}[〕\]]\d+号[）)]', '司法解释引用'),
            # 学术著作 inline：张明楷：《刑法学》
            (r'[\u4e00-\u9fa5]{2,4}[等]?[：:]\s*《[^《》]+》', '学术观点引用'),
        ]
        
        # 检测是否有脚注引用标识
        # Word 上标数字、Markdown 脚注 [^1]、文档中显式出现 "脚注¹" 或 "①②③" 等
        footnote_indicators = [
            r'\[\^\d+\]',           # Markdown footnote [^1]
            r'[¹²³⁴⁵⁶⁷⁸⁹⁰]',         # Unicode superscript
            r'[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]',  # Circled Chinese/Japanese numbers
            r'脚注[\d¹²³⁴⁵⁶⁷⁸⁹⁰①②③④⑤⑥⑦⑧⑨⑩]+',   # 脚注1 脚注² 脚注③
        ]
        has_any_footnote = any(re.search(p, self.content) for p in footnote_indicators)
        
        violations = []
        for pattern, desc in inline_patterns:
            matches = re.findall(pattern, self.content)
            if matches:
                # 去重并限制数量
                unique = list(set(matches))[:3]
                violations.append(f"{desc}：{', '.join(unique)}")
        
        if violations:
            if not has_any_footnote:
                self.add_issue('脚注引用合规性',
                    f"正文检测到以下 inline 引用，且未使用脚注标注：{'；'.join(violations)}。"
                    f"根据模板规范，卷宗、判例、学术观点必须使用 Word 页面底端连续编号脚注（中文带圈数字①②③），严禁在正文中直接标注。",
                    'error')
            else:
                self.add_warning('脚注引用合规性',
                    f"正文检测到可能的 inline 引用：{'；'.join(violations)}。"
                    f"请确认这些引用已全部转为脚注形式（页面底端、中文带圈连续数字①②③、宋体小五、固定值18磅行距）。")
        else:
            self.add_passed('脚注引用合规性', '未检测到明显的 inline 引用模式')

    # ========== 校验项10：法条时效性校验 ==========
    def validate_law_effectiveness(self):
        """检查文书中引用的法律法规是否包含已失效/废止的条文"""
        expired_keywords = ['已废止', '已失效', '已被修订', '已被修改', '不再适用', '废 止']
        effective_keywords = ['现行有效', '生效']

        # 匹配常见的法条引用模式
        law_patterns = re.findall(r'(《[^》]{2,20}》)[^\n。，]{0,30}', self.content)
        violations = []
        unchecked = []

        for law_name in set(law_patterns):
            # 在引用前后 50 字范围内检查时效性描述
            for m in re.finditer(re.escape(law_name), self.content):
                context = self.content[max(0, m.start()-50):min(len(self.content), m.end()+50)]
                if any(k in context for k in expired_keywords):
                    violations.append(law_name)
                elif not any(k in context for k in effective_keywords):
                    unchecked.append(law_name)
                break  # 只检查第一次出现

        if violations:
            self.add_issue('法条时效性',
                f"文中引用的以下法律法规疑似已失效/废止：{', '.join(set(violations))}。"
                f"严禁在正式文书中引用失效法条，请务必通过元典或中国法律资源库核实最新效力状态。", 'error')
        elif unchecked:
            self.add_warning('法条时效性',
                f"文中引用的以下法律法规未检测到'现行有效'标识：{', '.join(set(unchecked))}。"
                f"引用前请人工确认其时效性。")
        else:
            self.add_passed('法条时效性', '未发现明显失效法规引用')
    
    # ========== 主校验入口 ==========
    def validate(self):
        self.validate_legal_citations()
        self.validate_recipient_level()
        self.validate_name_consistency()
        self.validate_numbers()
        self.validate_title_format()
        self.validate_disclaimer()
        self.validate_logic()
        self.validate_research_source()
        self.validate_footnotes()
        self.validate_law_effectiveness()
        return self
    
    def report(self):
        """生成质检报告"""
        errors = [i for i in self.issues if i['severity'] == 'error']
        warnings = self.warnings
        passed = self.passed
        
        report_lines = []
        report_lines.append("=" * 50)
        report_lines.append("法律文书自动质检报告")
        report_lines.append("=" * 50)
        report_lines.append(f"错误: {len(errors)} | 警告: {len(warnings)} | 通过: {len(passed)}")
        report_lines.append("")
        
        if errors:
            report_lines.append("【❌ 严重问题，必须修改】")
            for issue in errors:
                report_lines.append(f"  [{issue['category']}] {issue['message']}")
            report_lines.append("")
        
        if warnings:
            report_lines.append("【⚠️ 警告，建议复核】")
            for w in warnings:
                report_lines.append(f"  [{w['category']}] {w['message']}")
            report_lines.append("")
        
        if passed:
            report_lines.append("【✅ 通过校验】")
            for p in passed:
                report_lines.append(f"  [{p['category']}] {p['message']}")
            report_lines.append("")
        
        report_lines.append("=" * 50)
        
        if errors:
            report_lines.append("结论：存在严重问题，请修改后再生成正式文书。")
        elif warnings:
            report_lines.append("结论：基本可用，但存在需要注意的问题。")
        else:
            report_lines.append("结论：质检通过，可生成正式文书。")
        
        return "\n".join(report_lines)
    
    def is_blocking(self):
        """是否存在阻断性错误"""
        return any(i['severity'] == 'error' for i in self.issues)


def main():
    parser = argparse.ArgumentParser(description='法律文书自动质检工具')
    parser.add_argument('--input', '-i', required=True, help='输入文件路径（Markdown）')
    parser.add_argument('--suspect-name', '-n', help='嫌疑人姓名')
    parser.add_argument('--crime', '-c', help='罪名')
    parser.add_argument('--output', '-o', help='输出质检报告路径（可选）')
    parser.add_argument('--json', '-j', action='store_true', help='以JSON格式输出')
    
    args = parser.parse_args()
    
    input_path = Path(args.input)
    if not input_path.exists() or not input_path.is_file():
        print(f"错误：输入文件不存在：{args.input}")
        sys.exit(1)
    
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"错误：读取文件失败：{e}")
        sys.exit(1)
    
    validator = DocumentValidator(content, suspect_name=args.suspect_name, crime=args.crime)
    validator.validate()
    
    if args.json:
        result = {
            'blocking': validator.is_blocking(),
            'errors': [i for i in validator.issues if i['severity'] == 'error'],
            'warnings': validator.warnings,
            'passed': validator.passed,
        }
        output = json.dumps(result, ensure_ascii=False, indent=2)
    else:
        output = validator.report()
    
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(output)
            print(f"✅ 质检报告已保存: {args.output}")
        except Exception as e:
            print(f"警告：保存质检报告失败：{e}")
    
    print(output)
    
    if validator.is_blocking():
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == '__main__':
    main()
