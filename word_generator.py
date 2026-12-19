#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刑事辩护文书Word文档生成工具
用于将Markdown格式的法律文书内容转换为Word文档(.docx)

重要说明：
- 所有文书统一使用同一套格式规范，审判阶段与非审判阶段文书格式完全一致
- 页眉、页脚、页边距、行距、字体、字号、字符间距等均与模板保持一致
- 严禁修改模板的任何格式设置
- 参考模板：审查起诉阶段法律意见书
"""

import sys
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

# 检查依赖
try:
    from docx import Document
    from docx.shared import Pt, Inches, Cm, RGBColor, Twips
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn, nsmap
    from docx.oxml import OxmlElement
except ImportError as e:
    print("错误：缺少 python-docx 库，请手动安装：pip3 install python-docx")
    raise SystemExit(1) from e


class MarkdownParser:
    """Markdown解析器，将Markdown文本解析为结构化段落列表"""
    
    def __init__(self, doc_type=None):
        self.doc_type = doc_type
        self.TRIAL_DOC_TYPES = {
            '开庭材料', '辩护词', '一审辩护词', '二审辩护词', '质证意见书', '质证意见',
            '证据目录', '发问提纲', '庭前会议申请书', '通知证人出庭申请书',
            '通知鉴定人出庭申请书', '延期审理申请书', '刑事上诉状', '上诉状',
            '刑事再审申诉书', '再审申诉书', '量刑辩护意见书'
        }
    
    def _has_salutation_after(self, lines, current_idx):
        """检查当前行之后（跳过空行）是否存在称呼行"""
        for j in range(current_idx + 1, len(lines)):
            next_line = lines[j].strip()
            if not next_line:
                continue
            if '尊敬的' in next_line and ('检察官' in next_line or '审判长' in next_line or '法官' in next_line or '警官' in next_line):
                return True
            return False
        return False
    
    def parse(self, content):
        """
        解析Markdown内容
        
        Returns:
            解析后的段落列表，每个元素为(类型, 内容, [额外参数])
        """
        paragraphs = []
        lines = content.strip().split('\n')
        i = 0
        
        def get_indent_level(raw_line):
            stripped = raw_line.lstrip()
            if not stripped:
                return 0
            indent = len(raw_line) - len(stripped)
            return max(1, (indent // 2) + 1)
        
        def parse_table(start_idx):
            rows = []
            j = start_idx
            while j < len(lines):
                row_line = lines[j].strip()
                if not row_line.startswith('|'):
                    break
                if re.match(r'^\|?[\s\-:|]+\|?$', row_line):
                    j += 1
                    continue
                cells = [cell.strip() for cell in row_line.strip('|').split('|')]
                rows.append(cells)
                j += 1
            return rows, j - 1
        
        while i < len(lines):
            raw_line = lines[i]
            line = raw_line.strip()
            
            if not line:
                i += 1
                continue
            
            if line.startswith('|') and i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                if next_line.startswith('|') and '---' in next_line:
                    table_data, end_idx = parse_table(i)
                    if table_data:
                        paragraphs.append(('table', table_data))
                    i = end_idx + 1
                    continue
            
            if line.startswith('# ') and not line.startswith('## '):
                title = line[2:].strip()
                if '一案' in title:
                    match = re.search(r'(.+一案)的(.+)$', title)
                    if match:
                        paragraphs.append(('case_title', match.group(1)))
                        paragraphs.append(('doc_title', match.group(2)))
                    else:
                        idx = title.find('一案')
                        if idx > 0 and idx + 2 < len(title):
                            doc_title_part = title[idx+2:].lstrip('的')
                            if doc_title_part:
                                paragraphs.append(('case_title', title[:idx+2]))
                                paragraphs.append(('doc_title', doc_title_part))
                            else:
                                paragraphs.append(('case_title', title))
                        else:
                            paragraphs.append(('case_title', title))
                elif '关于' in title and '一案' in title:
                    paragraphs.append(('case_title', title))
                else:
                    paragraphs.append(('doc_title', title))
                    
            elif line.startswith('## '):
                heading = line[3:].strip()
                paragraphs.append(('heading', heading, 2))

            elif line.startswith('### '):
                heading = line[4:].strip()
                paragraphs.append(('heading', heading, 3))

            elif line.startswith('#### '):
                heading = line[5:].strip()
                paragraphs.append(('heading', heading, 4))

            elif line.startswith('##### '):
                heading = line[6:].strip()
                paragraphs.append(('heading', heading, 4))

            elif line.startswith('###### '):
                heading = line[7:].strip()
                paragraphs.append(('heading', heading, 4))
                
            elif line.startswith('!['):
                match = re.match(r'!\[([^\]]*)\]\(([^)]+)\)', line)
                if match:
                    paragraphs.append(('image', match.group(2)))
                else:
                    paragraphs.append(('body', line))
            
            elif re.match(r'^[\*\-\+]\s', line):
                item = re.sub(r'^[\*\-\+]\s', '', line)
                level = get_indent_level(raw_line)
                paragraphs.append(('list', level, 'bullet', item))
                
            elif re.match(r'^\d+\.\s', line):
                item = re.sub(r'^\d+\.\s', '', line)
                if re.match(r'^[一二三四五六七八九十]+[、\.]', item):
                    paragraphs.append(('heading', item, 2))
                else:
                    level = get_indent_level(raw_line)
                    paragraphs.append(('list', level, 'number', item))
                
            elif line == '**此致**' or line.startswith('此致'):
                paragraphs.append(('closing', line))
                
            elif paragraphs and paragraphs[-1][0] == 'closing' and len(line) < 40 and not line.endswith('。'):
                paragraphs.append(('closing_address', line))

            elif self._has_salutation_after(lines, i):
                paragraphs.append(('recipient', line))
                
            elif ('人民检察院' in line or '人民法院' in line or '公安局' in line) and len(line) < 30 and i > 0:
                prev_types = [p[0] for p in paragraphs[-2:]]
                if 'doc_title' in prev_types or 'case_title' in prev_types:
                    paragraphs.append(('recipient', line))
                elif 'closing' in prev_types:
                    paragraphs.append(('closing_address', line))
                
            elif line.startswith('尊敬的') and ('检察官' in line or '审判长' in line or '法官' in line or '警官' in line):
                paragraphs.append(('salutation', line))
                
            elif re.match(r'^(?:\*\*)?(?:控告人|提交人)[:：][^，。；]{1,25}(?:\*\*)?$', line):
                paragraphs.append(('signature', line))

            elif '律师' in line and len(line) < 50 and ('辩护人' in line or '申请人' in line or '代理人' in line or line.startswith('律师')):
                paragraphs.append(('signature', line))
                
            elif re.match(r'^\d{4}年\d{1,2}月\d{1,2}日$', line) or \
                 re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日$', line) or \
                 re.match(r'^[一二三四五六七八九十〇]{4}年[一二三四五六七八九十]{1,2}月[一二三四五六七八九十]{1,3}日$', line):
                paragraphs.append(('date', line))
                
            elif '律师事务所' in line and len(line) < 50:
                paragraphs.append(('signature', line))
                
            else:
                if re.match(r'^[一二三四五六七八九十]+[、\.]', line):
                    paragraphs.append(('heading', line, 2))
                elif line.startswith('综上所述') or line.startswith('综上') or line.startswith('基于以上'):
                    paragraphs.append(('body', line))
                else:
                    paragraphs.append(('body', line))
                
            i += 1
            
        return paragraphs


class LegalDocumentGenerator:
    """法律文书Word文档生成器"""
    
    # 文书类型与模板文件映射
    TEMPLATE_MAP = {
        '取保候审申请书': '侦查阶段文书/取保候审申请书.docx',
        '不提请批准逮捕律师意见书': '侦查阶段文书/不予批准逮捕申请书.docx',
        '不予批准逮捕申请书': '侦查阶段文书/不予批准逮捕申请书.docx',
        '羁押必要性审查申请书': '侦查阶段文书/取保候审申请书.docx',
        '侦查阶段法律意见书': '侦查阶段文书/取保候审申请书.docx',
        '管辖异议申请书': '侦查阶段文书/取保候审申请书.docx',
        '回避申请书': '侦查阶段文书/取保候审申请书.docx',
        '会见笔录提纲': '侦查阶段文书/取保候审申请书.docx',
        '会见笔录': '侦查阶段文书/会见笔录.docx',
        '律师意见书': '审查起诉阶段文书/审查起诉阶段法律意见书.docx',
        '审查起诉阶段法律意见书': '审查起诉阶段文书/审查起诉阶段法律意见书.docx',
        '调查取证申请书': '审查起诉阶段文书/审查起诉阶段法律意见书.docx',
        '非法证据排除申请书': '审查起诉阶段文书/审查起诉阶段法律意见书.docx',
        # 开庭材料是综合性模板，包含发问提纲+质证意见+举证目录
        '开庭材料': '审判阶段文书/开庭材料.docx',
        '辩护词': '审判阶段文书/开庭材料.docx',
        '一审辩护词': '审判阶段文书/开庭材料.docx',
        '二审辩护词': '审判阶段文书/开庭材料.docx',
        '质证意见书': '审判阶段文书/开庭材料.docx',
        '质证意见': '审判阶段文书/开庭材料.docx',
        '证据目录': '审判阶段文书/开庭材料.docx',
        '发问提纲': '审判阶段文书/开庭材料.docx',
        '庭前会议申请书': '审判阶段文书/开庭材料.docx',
        '通知证人出庭申请书': '审判阶段文书/开庭材料.docx',
        '通知鉴定人出庭申请书': '审判阶段文书/开庭材料.docx',
        '延期审理申请书': '审判阶段文书/开庭材料.docx',
        '刑事上诉状': '审判阶段文书/开庭材料.docx',
        '上诉状': '审判阶段文书/开庭材料.docx',
        '刑事再审申诉书': '审判阶段文书/开庭材料.docx',
        '再审申诉书': '审判阶段文书/开庭材料.docx',
        '阅卷笔录': '审查起诉阶段文书/阅卷笔录.docx',
        '量刑辩护意见书': '审判阶段文书/开庭材料.docx',
    }
    
    # 统一格式规范（正文执行政府公文格式 GB/T 9704 精神；页眉页脚沿用某律师事务所模板，适用于全部文书）
    # 标题层级（Markdown → 公文）：
    #   ## / 一、   → heading  一级标题：3号黑体（公文"一、"）
    #   ###         → heading2 二级标题：3号楷体（公文"（一）"）
    #   ####+       → heading3 三级标题：3号仿宋加粗（公文"1."）
    FORMAT_SPEC = {
        'page': {
            'width': Cm(21.00),
            'height': Cm(29.70),
            'top_margin': Cm(2.54),
            'bottom_margin': Cm(2.54),
            'left_margin': Cm(3.17),
            'right_margin': Cm(3.17),
        },
        'line_spacing': 29,  # 公文行距：3号字固定值29磅，每页约22行
        'first_line_indent': Cm(1.13),  # 3号字首行缩进两字符（2×16pt）
        'space_before': Pt(0),  # 公文段前段后均为0
        'space_after': Pt(0),
        'fonts': {
            'case_title': {'name': '宋体', 'size': Pt(22), 'bold': True, 'alignment': WD_ALIGN_PARAGRAPH.CENTER},   # 案件标题：2号宋体加粗
            'doc_title': {'name': '宋体', 'size': Pt(22), 'bold': True, 'alignment': WD_ALIGN_PARAGRAPH.CENTER},    # 文书标题：2号宋体加粗
            'heading': {'name': '黑体', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},    # 一级标题：3号黑体
            'heading2': {'name': '楷体', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},   # 二级标题：3号楷体
            'heading3': {'name': '仿宋', 'size': Pt(16), 'bold': True, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},    # 三级标题：3号仿宋加粗
            'body': {'name': '仿宋', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},       # 正文：3号仿宋
            'recipient': {'name': '仿宋', 'size': Pt(16), 'bold': True, 'alignment': WD_ALIGN_PARAGRAPH.LEFT},      # 抬头：3号仿宋加粗顶格
            'salutation': {'name': '仿宋', 'size': Pt(16), 'bold': True, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},  # 称呼：3号仿宋加粗
            'closing': {'name': '仿宋', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},   # 此致：3号仿宋
            'closing_address': {'name': '仿宋', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.JUSTIFY},
            'signature': {'name': '仿宋', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.RIGHT},   # 落款：3号仿宋右对齐
            'date': {'name': '仿宋', 'size': Pt(16), 'bold': False, 'alignment': WD_ALIGN_PARAGRAPH.RIGHT},         # 日期：3号仿宋右对齐
        }
    }
    
    TRIAL_DOC_TYPES = {
        '开庭材料', '辩护词', '一审辩护词', '二审辩护词', '质证意见书', '质证意见',
        '证据目录', '发问提纲', '庭前会议申请书', '通知证人出庭申请书',
        '通知鉴定人出庭申请书', '延期审理申请书', '刑事上诉状', '上诉状',
        '刑事再审申诉书', '再审申诉书', '量刑辩护意见书'
    }
    
    def __init__(self, skill_path=None):
        """
        初始化生成器
        
        Args:
            skill_path: 技能根目录路径，默认从环境变量或默认位置获取
        """
        if skill_path:
            self.skill_path = Path(skill_path)
        else:
            # 默认路径
            self.skill_path = Path(__file__).resolve().parent
        
        self.template_path = self.skill_path / 'templates'
        
    def get_template_path(self, doc_type):
        """
        获取文书类型对应的模板路径
        
        强制规则：所有文书默认以"审查起诉阶段法律意见书"模板为格式基准，
        确保页眉页脚、脚注格式、页面设置完全一致。
        
        Args:
            doc_type: 文书类型
            
        Returns:
            模板文件路径
        """
        if not doc_type:
            doc_type = '审查起诉阶段法律意见书'
        
        doc_type = doc_type.strip()
        
        # 获取默认模板路径
        default_template = self.template_path / '审查起诉阶段文书' / '审查起诉阶段法律意见书.docx'
        
        # 从映射表中查找对应模板
        template_file = self.TEMPLATE_MAP.get(doc_type)
        if template_file:
            mapped_path = self.template_path / template_file
            if mapped_path.exists():
                return str(mapped_path)
        
        # 如果映射表中的模板不存在，强制回退到审查起诉阶段法律意见书模板
        # 这是格式唯一标准——审查起诉阶段法律意见书模板
        if default_template.exists():
            return str(default_template)
        
        return None
        
    def is_trial_document(self, doc_type):
        """判断是否为审判阶段文书"""
        if not doc_type:
            return False
        return doc_type.strip() in self.TRIAL_DOC_TYPES
        
    def set_run_font(self, run, font_name=None, font_size=None, bold=None, italic=None):
        """
        设置run的字体格式
        
        Args:
            run: 文本运行对象
            font_name: 字体名称
            font_size: 字号（Pt对象或磅值）
            bold: 是否加粗
            italic: 是否斜体
        """
        if font_name:
            run.font.name = font_name
            run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)
        if font_size:
            if isinstance(font_size, Pt):
                run.font.size = font_size
            else:
                run.font.size = Pt(font_size)
        if bold is not None:
            run.font.bold = bold
        if italic is not None:
            run.font.italic = italic
            
    def apply_paragraph_format(self, paragraph, line_spacing=None, first_line_indent=None,
                              space_before=None, space_after=None, alignment=None,
                              line_spacing_rule=WD_LINE_SPACING.EXACTLY):
        """
        应用段落格式
        
        Args:
            paragraph: 段落对象
            line_spacing: 行距（Pt对象或磅值）
            first_line_indent: 首行缩进
            space_before: 段前间距
            space_after: 段后间距
            alignment: 对齐方式
            line_spacing_rule: 行距规则
        """
        pf = paragraph.paragraph_format
        
        if line_spacing is not None:
            # 使用Pt对象设置固定行距
            if isinstance(line_spacing, (int, float)):
                pf.line_spacing = Pt(line_spacing)
            else:
                pf.line_spacing = line_spacing
            pf.line_spacing_rule = line_spacing_rule
        if first_line_indent is not None:
            pf.first_line_indent = first_line_indent
        if space_before is not None:
            pf.space_before = space_before
        if space_after is not None:
            pf.space_after = space_after
        if alignment is not None:
            pf.alignment = alignment
            
    def setup_section(self, section):
        """
        设置页面节格式
        
        Args:
            section: 节对象
        """
        page = self.FORMAT_SPEC['page']
        section.page_width = page['width']
        section.page_height = page['height']
        section.top_margin = page['top_margin']
        section.bottom_margin = page['bottom_margin']
        section.left_margin = page['left_margin']
        section.right_margin = page['right_margin']
        
    def setup_header_footer(self, doc):
        """
        设置页眉页脚（与审查起诉阶段法律意见书模板一致）
        
        模板设置：
        - 页眉：空白，不链接到前一节
        - 页脚：空白，不链接到前一节
        - 无页码
        
        Args:
            doc: Document对象
        """
        for section in doc.sections:
            # 获取页眉并设置为不链接到前一节
            header = section.header
            header.is_linked_to_previous = False
            
            # 清空页眉内容
            for para in header.paragraphs[:]:
                p_element = para._element
                p_element.getparent().remove(p_element)
            # 添加一个空段落
            header_para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
            
            # 获取页脚并设置为不链接到前一节
            footer = section.footer
            footer.is_linked_to_previous = False
            
            # 清空页脚内容
            for para in footer.paragraphs[:]:
                p_element = para._element
                p_element.getparent().remove(p_element)
            # 添加一个空段落
            footer_para = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
            
    def restore_header_footer_refs(self, doc, header_refs=None, footer_refs=None):
        """
        恢复 sectPr 中的页眉页脚引用
        
        python-docx 在保存时可能会删除 sectPr 中的 headerReference/footerReference，
        此方法在保存前将这些引用重新添加回去。
        
        Args:
            doc: Document对象
            header_refs: 页眉引用列表，每项为 (type, rId) 元组
            footer_refs: 页脚引用列表，每项为 (type, rId) 元组
        """
        if not header_refs and not footer_refs:
            return
            
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        
        for section in doc.sections:
            sectPr = section._sectPr
            
            # 先移除已有的重复引用
            existing_headers = sectPr.findall(qn('w:headerReference'))
            existing_footers = sectPr.findall(qn('w:footerReference'))
            for h in existing_headers:
                sectPr.remove(h)
            for f in existing_footers:
                sectPr.remove(f)
            
            # 重新插入页眉引用（按原顺序）
            for h_type, h_rId in (header_refs or []):
                header_ref = OxmlElement('w:headerReference')
                header_ref.set(qn('w:type'), h_type)
                header_ref.set(qn('r:id'), h_rId)
                sectPr.insert(0, header_ref)
            
            # 重新插入页脚引用
            for f_type, f_rId in (footer_refs or []):
                footer_ref = OxmlElement('w:footerReference')
                footer_ref.set(qn('w:type'), f_type)
                footer_ref.set(qn('r:id'), f_rId)
                sectPr.insert(0, footer_ref)
        
    def clean_markdown_text(self, text):
        """清理Markdown格式标记（如**加粗**）"""
        if not isinstance(text, str):
            return text
        # 移除 ** 加粗标记
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        return text
        
    def parse_markdown(self, content, doc_type=None):
        """委托给 MarkdownParser"""
        parser = MarkdownParser(doc_type=doc_type)
        return parser.parse(content)
    
    def _run_document_validator(self, content, suspect_name='', crime_name=''):
        """调用 document_validator.py 进行自动质检，返回 (report: str, blocking: bool)"""
        import tempfile
        sys.path.insert(0, str(self.skill_path / 'scripts'))
        try:
            from document_validator import DocumentValidator
        except Exception as e:
            return f"无法加载质检模块: {e}", False
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
            f.write(content)
            tmp_md = f.name
        
        try:
            validator = DocumentValidator(content, suspect_name=suspect_name or None, crime=crime_name or None)
            validator.validate()
            return validator.report(), validator.is_blocking()
        finally:
            Path(tmp_md).unlink(missing_ok=True)
    
    def _apply_header_footer(self, docx_path):
        """调用 apply_header_footer.py 注入页眉页脚"""
        hf_script = self.skill_path / 'scripts' / 'apply_header_footer.py'
        hf_template = self.skill_path / 'assets' / '页眉页脚页码模板.docx'
        if hf_script.exists() and hf_template.exists():
            try:
                import subprocess
                subprocess.run([
                    sys.executable, str(hf_script),
                    '--input', str(docx_path),
                    '--template', str(hf_template)
                ], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False)
            except Exception:
                pass  # 页眉页脚注入失败不应阻断主流程
    
    def _inject_footnotes(self, docx_path):
        """二次处理 docx，将 Markdown 风格脚注 [^N] 转换为 Word 脚注引用和脚注文本"""
        import zipfile
        import re
        import tempfile
        import shutil
        from pathlib import Path
        
        docx_path = Path(docx_path)
        if not docx_path.exists():
            return
        
        tmpdir = Path(tempfile.mkdtemp(prefix="footnote_inj_"))
        try:
            with zipfile.ZipFile(docx_path, 'r') as zf:
                zf.extractall(tmpdir)
            
            doc_xml_path = tmpdir / 'word' / 'document.xml'
            fn_xml_path = tmpdir / 'word' / 'footnotes.xml'
            
            if not doc_xml_path.exists():
                return
            
            with open(doc_xml_path, 'r', encoding='utf-8') as f:
                doc_xml = f.read()
            
            # 1. 提取并删除 Markdown 风格脚注定义段落 [^N]: 内容
            footnote_defs = {}
            
            def extract_def(m):
                num = m.group(1)
                text = m.group(2).strip()
                footnote_defs[num] = text
                return ''
            
            doc_xml = re.sub(
                r'<w:p\b[^>]*>(?:(?!</w:p>).)*?<w:t[^>]*>\[\^(\d+)\]:\s*([^<]+)</w:t>(?:(?!</w:p>).)*?</w:p>',
                extract_def,
                doc_xml,
                flags=re.DOTALL
            )
            
            if not footnote_defs:
                return  # 没有脚注定义，无需处理
            
            # 2. 确定下一个可用的 footnote ID
            next_fid = 1
            if fn_xml_path.exists():
                with open(fn_xml_path, 'r', encoding='utf-8') as f:
                    fn_xml = f.read()
                existing_ids = [int(x) for x in re.findall(r'<w:footnote w:id="(\d+)"', fn_xml)]
                if existing_ids:
                    next_fid = max(existing_ids) + 1
            else:
                fn_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote><w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote></w:footnotes>'
            
            id_map = {}
            for md_num in sorted(footnote_defs.keys(), key=int):
                id_map[md_num] = next_fid
                next_fid += 1
            
            # 3. 替换正文中的 [^N] 为 footnoteReference（支持同一 <w:t> 内出现多个）
            def replace_ref(m):
                full_run = m.group(0)
                t_text = m.group(1)
                refs = re.findall(r'\[\^(\d+)\]', t_text)
                if not refs:
                    return full_run
                # 提取原 run 的 rPr（含字体字号），保证拆分后的文本 run 格式不丢失
                rpr_match = re.search(r'<w:rPr>(?:(?!</w:rPr>).)*?</w:rPr>', full_run, flags=re.DOTALL)
                rpr = rpr_match.group(0) if rpr_match else ''
                parts = []
                cursor = 0
                for md_num in refs:
                    if md_num not in id_map:
                        continue
                    word_id = id_map[md_num]
                    marker = f'[^{md_num}]'
                    idx = t_text.index(marker, cursor)
                    before = t_text[cursor:idx]
                    if before:
                        parts.append(f'<w:r>{rpr}<w:t>{before}</w:t></w:r>')
                    parts.append(f'<w:r><w:rPr><w:rStyle w:val="7"/></w:rPr><w:footnoteReference w:id="{word_id}"/></w:r>')
                    cursor = idx + len(marker)
                after = t_text[cursor:]
                if after:
                    parts.append(f'<w:r>{rpr}<w:t>{after}</w:t></w:r>')
                return ''.join(parts) if parts else full_run
            
            doc_xml = re.sub(
                r'<w:r>(?:(?!</w:r>).)*?<w:t[^>]*>([^<]*\[\^\d+\][^<]*)</w:t>(?:(?!</w:r>).)*?</w:r>',
                replace_ref,
                doc_xml,
                flags=re.DOTALL
            )
            
            # 4. 向 footnotes.xml 追加新脚注条目
            new_entries = []
            for md_num in sorted(footnote_defs.keys(), key=int):
                wid = id_map[md_num]
                text = footnote_defs[md_num]
                entry = (
                    f'<w:footnote w:id="{wid}">'
                    f'<w:p><w:pPr><w:pStyle w:val="4"/><w:snapToGrid w:val="0"/></w:pPr>'
                    f'<w:r><w:rPr><w:rStyle w:val="7"/></w:rPr><w:footnoteRef/></w:r>'
                    f'<w:r><w:t xml:space="preserve"> </w:t></w:r>'
                    f'<w:r><w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体" w:cs="宋体"/>'
                    f'<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
                    f'<w:t>{text}</w:t></w:r></w:p></w:footnote>'
                )
                new_entries.append(entry)
            
            fn_xml = fn_xml.replace('</w:footnotes>', '\n'.join(new_entries) + '\n</w:footnotes>')
            
            with open(doc_xml_path, 'w', encoding='utf-8') as f:
                f.write(doc_xml)
            with open(fn_xml_path, 'w', encoding='utf-8') as f:
                f.write(fn_xml)
            
            # 重新打包
            with zipfile.ZipFile(docx_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for root, dirs, files in os.walk(tmpdir):
                    for file in files:
                        fp = os.path.join(root, file)
                        arcname = os.path.relpath(fp, tmpdir)
                        zf.write(fp, arcname)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
        

    def _extract_titles(self, paragraphs):
        """从解析后的段落中提取案件标题和文书标题"""
        case_title = ""
        doc_title = ""
        for p in paragraphs:
            if p[0] == 'case_title' and not case_title:
                case_title = self.clean_markdown_text(p[1])
            elif p[0] == 'doc_title' and not doc_title:
                doc_title = self.clean_markdown_text(p[1])
            if case_title and doc_title:
                break
        return case_title, doc_title

    def _add_cover_page(self, doc, case_title, doc_title, suspect_name='', crime_name=''):
        """添加封面页"""
        from docx.shared import Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        # 如果 case_title 为空，尝试用 suspect_name + crime_name 组合
        if not case_title and suspect_name and crime_name:
            case_title = f"{suspect_name}涉嫌{crime_name}案"

        # 空行占位，使内容大致居中
        for _ in range(4):
            para = doc.add_paragraph()
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run()
            run.font.size = Pt(15)

        # 律师事务所名称（固定文字，但后续可被模板替换）
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run("某律师事务所")
        run.font.name = "黑体"
        run._element.rPr.rFonts.set(qn('w:eastAsia'), "黑体")
        run.font.size = Pt(22)
        run.font.bold = True

        # 空行
        for _ in range(3):
            doc.add_paragraph()

        # 案件标题
        if case_title:
            para = doc.add_paragraph()
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run(case_title)
            run.font.name = "华文楷体"
            run._element.rPr.rFonts.set(qn('w:eastAsia'), "华文楷体")
            run.font.size = Pt(18)
            run.font.bold = True

        # 空行
        doc.add_paragraph()

        # 文书标题
        if doc_title:
            para = doc.add_paragraph()
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run(doc_title)
            run.font.name = "黑体"
            run._element.rPr.rFonts.set(qn('w:eastAsia'), "黑体")
            run.font.size = Pt(26)
            run.font.bold = True

        # 空行占位底部
        for _ in range(5):
            doc.add_paragraph()

    def _add_toc_page(self, doc):
        """添加目录页（插入Word TOC域代码）"""
        from docx.shared import Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run("目  录")
        run.font.name = "黑体"
        run._element.rPr.rFonts.set(qn('w:eastAsia'), "黑体")
        run.font.size = Pt(22)
        run.font.bold = True

        # 空行
        doc.add_paragraph()

        # 构造 TOC 域代码段落
        toc_para = doc.add_paragraph()
        toc_para.alignment = WD_ALIGN_PARAGRAPH.LEFT

        # begin
        r1 = toc_para.add_run()
        fldChar1 = OxmlElement('w:fldChar')
        fldChar1.set(qn('w:fldCharType'), 'begin')
        r1._r.append(fldChar1)

        # instrText
        r2 = toc_para.add_run()
        instrText = OxmlElement('w:instrText')
        instrText.set(qn('xml:space'), 'preserve')
        instrText.text = ' TOC \\o "1-3" \\h \\z \\u '
        r2._r.append(instrText)

        # separate
        r3 = toc_para.add_run()
        fldChar2 = OxmlElement('w:fldChar')
        fldChar2.set(qn('w:fldCharType'), 'separate')
        r3._r.append(fldChar2)

        # placeholder text
        r4 = toc_para.add_run("（请按 F9 更新目录）")
        r4.font.name = "宋体"
        r4._element.rPr.rFonts.set(qn('w:eastAsia'), "宋体")
        r4.font.size = Pt(12)
        r4.font.color.rgb = None  # 默认色

        # end
        r5 = toc_para.add_run()
        fldChar3 = OxmlElement('w:fldChar')
        fldChar3.set(qn('w:fldCharType'), 'end')
        r5._r.append(fldChar3)

        # 设置目录段落格式
        from docx.enum.text import WD_LINE_SPACING
        pf = toc_para.paragraph_format
        pf.line_spacing = Pt(28)
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY

        # 提示信息
        hint = doc.add_paragraph()
        hint.alignment = WD_ALIGN_PARAGRAPH.LEFT
        hr = hint.add_run("提示：在Word中打开后，选中目录区域按 F9 或右键选择“更新域”即可自动生成完整目录及页码。")
        hr.font.name = "宋体"
        hr._element.rPr.rFonts.set(qn('w:eastAsia'), "宋体")
        hr.font.size = Pt(10)
        hr.font.italic = True


    def generate_document(self, content, doc_type=None, output_path=None,
                         suspect_name='', crime_name='', template_path=None,
                         skip_validation=False, include_cover_toc=False):
        """
        生成Word文档
        
        Args:
            content: Markdown格式的文书内容
            doc_type: 文书类型
            output_path: 输出文件路径
            suspect_name: 嫌疑人姓名
            crime_name: 罪名
            template_path: 指定模板路径（优先使用）
            
        Returns:
            生成的文件路径
        """
        # 确定模板路径
        if template_path is None:
            template_path = self.get_template_path(doc_type)
        
        # 强制使用模板：如果指定模板不存在，回退到审查起诉阶段法律意见书模板
        if template_path and Path(template_path).exists():
            actual_template = template_path
        else:
            actual_template = self.get_template_path('审查起诉阶段法律意见书')
        
        # 用于保存模板的页眉页脚引用信息
        template_header_refs = []
        template_footer_refs = []
        template_footnote_pr = None
        
        # 基于模板创建文档（强制模板优先，确保页眉页脚、脚注格式与模板完全一致）
        if actual_template and Path(actual_template).exists():
            doc = Document(actual_template)
            
            # 备份 sectPr 中的页眉页脚引用和脚注设置
            from docx.oxml.ns import qn
            for section in doc.sections:
                sectPr = section._sectPr
                for child in sectPr:
                    tag = child.tag.split('}')[-1]
                    if tag == 'headerReference':
                        template_header_refs.append((
                            child.get(qn('w:type'), 'default'),
                            child.get(qn('r:id'))
                        ))
                    elif tag == 'footerReference':
                        template_footer_refs.append((
                            child.get(qn('w:type'), 'default'),
                            child.get(qn('r:id'))
                        ))
                    elif tag == 'footnotePr':
                        # 克隆脚注属性节点
                        template_footnote_pr = child
            
            # 清空模板内容（保留页面设置、页眉页脚结构、脚注格式、sectPr）
            body = doc.element.body
            for child in list(body):
                if not child.tag.endswith('sectPr'):
                    body.remove(child)
            from docx.opc.constants import RELATIONSHIP_TYPE as RT
            for rId in list(doc.part.rels):
                rel = doc.part.rels[rId]
                if (not rel.is_external and rel.reltype in (RT.IMAGE, RT.OLE_OBJECT, RT.PACKAGE)) or rel.reltype == RT.HYPERLINK:
                    del doc.part.rels[rId]
        else:
            # 极端情况：模板完全缺失时的备用方案
            doc = Document()
            if doc.sections:
                self.setup_section(doc.sections[0])
                self.setup_header_footer(doc)  # 设置页眉页脚（空白）
        
        fmt = self.FORMAT_SPEC

        # 解析Markdown内容
        paragraphs = self.parse_markdown(content, doc_type)

        # 若用户选择添加封面和目录
        if include_cover_toc:
            case_title, doc_title = self._extract_titles(paragraphs)
            self._add_cover_page(doc, case_title, doc_title, suspect_name=suspect_name, crime_name=crime_name)
            doc.add_page_break()
            self._add_toc_page(doc)
            doc.add_page_break()

        # 添加正文内容
        for para_item in paragraphs:
            p_type = para_item[0]

            if p_type == 'table':
                p_text = para_item[1]
            elif p_type == 'list':
                _, level, list_type, p_text = para_item
            else:
                p_text = self.clean_markdown_text(para_item[1])

            if p_type == 'case_title':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['case_title']['name'],
                                 fmt['fonts']['case_title']['size'].pt,
                                 fmt['fonts']['case_title']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    alignment=fmt['fonts']['case_title']['alignment']
                )

            elif p_type == 'doc_title':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['doc_title']['name'],
                                 fmt['fonts']['doc_title']['size'].pt,
                                 fmt['fonts']['doc_title']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    alignment=fmt['fonts']['doc_title']['alignment']
                )

            elif p_type == 'recipient':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['recipient']['name'],
                                 fmt['fonts']['recipient']['size'].pt,
                                 fmt['fonts']['recipient']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    first_line_indent=fmt['first_line_indent'],
                    alignment=fmt['fonts']['recipient']['alignment']
                )

            elif p_type == 'closing_address':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['closing_address']['name'],
                                 fmt['fonts']['closing_address']['size'].pt,
                                 fmt['fonts']['closing_address']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    alignment=fmt['fonts']['closing_address']['alignment']
                )

            elif p_type == 'salutation':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['salutation']['name'],
                                 fmt['fonts']['salutation']['size'].pt,
                                 fmt['fonts']['salutation']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    alignment=fmt['fonts']['salutation']['alignment']
                )

            elif p_type == 'heading':
                # 按公文标题层级选字体：##→一级黑体 / ###→二级楷体 / ####+→三级仿宋加粗
                heading_level = para_item[2] if len(para_item) > 2 else 2
                font_key = {2: 'heading', 3: 'heading2'}.get(heading_level, 'heading3')
                font_spec = fmt['fonts'][font_key]
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, font_spec['name'],
                                 font_spec['size'].pt,
                                 font_spec['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    first_line_indent=fmt['first_line_indent'],
                    space_before=fmt['space_before'],
                    space_after=fmt['space_after'],
                    alignment=font_spec['alignment']
                )

            elif p_type == 'body':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['body']['name'],
                                 fmt['fonts']['body']['size'].pt,
                                 fmt['fonts']['body']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    first_line_indent=fmt['first_line_indent'],
                    alignment=fmt['fonts']['body']['alignment']
                )

            elif p_type == 'closing':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['closing']['name'],
                                 fmt['fonts']['closing']['size'].pt,
                                 fmt['fonts']['closing']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    first_line_indent=fmt['first_line_indent'],
                    alignment=fmt['fonts']['closing']['alignment']
                )

            elif p_type == 'signature':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['signature']['name'],
                                 fmt['fonts']['signature']['size'].pt,
                                 fmt['fonts']['signature']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    alignment=fmt['fonts']['signature']['alignment']
                )

            elif p_type == 'date':
                para = doc.add_paragraph()
                run = para.add_run(p_text)
                self.set_run_font(run, fmt['fonts']['date']['name'],
                                 fmt['fonts']['date']['size'].pt,
                                 fmt['fonts']['date']['bold'])
                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    alignment=fmt['fonts']['date']['alignment']
                )

            elif p_type == 'list':
                # 嵌套列表处理
                level = para_item[1]
                list_type = para_item[2]
                item_text = self.clean_markdown_text(para_item[3])

                # 项目符号
                if level == 1:
                    bullet = '• '
                elif level == 2:
                    bullet = '○ '
                else:
                    bullet = '▪ '

                para = doc.add_paragraph()
                run = para.add_run(bullet + item_text)

                font_name = fmt['fonts']['body']['name']
                font_size = fmt['fonts']['body']['size'].pt
                font_bold = fmt['fonts']['body']['bold']

                self.set_run_font(run, font_name, font_size, font_bold)

                # 计算缩进：首行缩进1.06cm + 每级额外0.5cm
                from docx.shared import Cm
                base_indent = fmt['first_line_indent']
                additional_indent = Cm((level - 1) * 0.5)

                self.apply_paragraph_format(
                    para,
                    line_spacing=fmt['line_spacing'],
                    first_line_indent=base_indent,
                    alignment=fmt['fonts']['body']['alignment']
                )
                # 设置左缩进
                para.paragraph_format.left_indent = base_indent + additional_indent

            elif p_type == 'table':
                # Markdown表格转换为Word表格
                table_data = para_item[1]
                if not table_data or len(table_data) < 1:
                    continue

                num_cols = max(len(row) for row in table_data)
                table = doc.add_table(rows=len(table_data), cols=num_cols)
                try:
                    table.style = 'Table Grid'
                except KeyError:
                    try:
                        table.style = 'Table Normal'
                    except KeyError:
                        pass

                font_name = fmt['fonts']['body']['name']
                font_size = fmt['fonts']['body']['size'].pt

                for row_idx, row_data in enumerate(table_data):
                    row = table.rows[row_idx]
                    for col_idx, cell_text in enumerate(row_data):
                        if col_idx >= num_cols:
                            break
                        cell = row.cells[col_idx]
                        cell.text = self.clean_markdown_text(str(cell_text))
                        # 设置单元格字体
                        for paragraph in cell.paragraphs:
                            for run in paragraph.runs:
                                self.set_run_font(run, font_name, font_size, False)
                            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            # 单元格行距
                            self.apply_paragraph_format(
                                paragraph,
                                line_spacing=fmt['line_spacing'],
                                alignment=WD_ALIGN_PARAGRAPH.CENTER
                            )

                # 表格后添加空段落
                doc.add_paragraph()
                
            elif p_type == 'image':
                try:
                    from docx.shared import Inches, Cm
                    from PIL import Image as PILImage
                    img_path = Path(p_text).expanduser().resolve()
                    # 防止目录遍历：图片路径必须在当前工作目录或其子目录下
                    cwd = Path.cwd().resolve()
                    try:
                        img_path.relative_to(cwd)
                    except ValueError:
                        run = para.add_run(f"[图片路径不在当前工作目录内：{p_text}]")
                        self.set_run_font(run, fmt['fonts']['body']['name'],
                                         fmt['fonts']['body']['size'].pt,
                                         fmt['fonts']['body']['bold'])
                        continue
                    if img_path.exists() and img_path.is_file():
                        para = doc.add_paragraph()
                        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        run = para.add_run()
                        
                        # 计算可用宽度：A4宽度21cm - 左边距3.17cm - 右边距3.17cm = 14.66cm
                        max_width_cm = 14.66
                        
                        try:
                            with PILImage.open(str(img_path)) as pil_img:
                                img_width_cm = pil_img.width / pil_img.info.get('dpi', (72, 72))[0] * 2.54
                                img_height_cm = pil_img.height / pil_img.info.get('dpi', (72, 72))[0] * 2.54
                                
                                if img_width_cm > max_width_cm:
                                    # 按比例缩放
                                    ratio = max_width_cm / img_width_cm
                                    new_width = Cm(max_width_cm)
                                else:
                                    new_width = Cm(img_width_cm)
                        except Exception:
                            # 如果PIL读取失败，默认使用最大宽度
                            new_width = Cm(max_width_cm)
                        
                        run.add_picture(str(img_path), width=new_width)
                    else:
                        para = doc.add_paragraph()
                        run = para.add_run(f"[图片：{p_text}]")
                        self.set_run_font(run, fmt['fonts']['body']['name'],
                                         fmt['fonts']['body']['size'].pt,
                                         fmt['fonts']['body']['bold'])
                except Exception:
                    para = doc.add_paragraph()
                    run = para.add_run(f"[图片插入失败：{p_text}]")
                    self.set_run_font(run, fmt['fonts']['body']['name'],
                                     fmt['fonts']['body']['size'].pt,
                                     fmt['fonts']['body']['bold'])

        # 强制自动质检（可跳过，用于检索报告、分析草稿等非正式文书）
        if not skip_validation:
            report, blocking = self._run_document_validator(content, suspect_name, crime_name)
            if blocking:
                raise RuntimeError(f"法律文书自动质检未通过，禁止生成正式文书。\n\n{report}")
        
        # 生成输出路径
        if output_path is None:
            date_str = datetime.now().strftime('%Y%m%d')
            # 清理文件名中的非法字符，防止路径遍历
            def _safe_name(s):
                if not s:
                    return ''
                s = str(s).replace('..', '').replace('/', '').replace('\\', '').replace(':', '').replace('*', '').replace('?', '').replace('"', '').replace('<', '').replace('>', '').replace('|', '').strip()
                return s
            safe_suspect = _safe_name(suspect_name)
            safe_crime = _safe_name(crime_name)
            safe_doc_type = _safe_name(doc_type) or '文书'
            if safe_suspect and safe_crime:
                filename = f"{date_str}_{safe_suspect}_涉嫌{safe_crime}_{safe_doc_type}.docx"
            elif safe_suspect:
                filename = f"{date_str}_{safe_suspect}_{safe_doc_type}.docx"
            else:
                filename = f"{date_str}_{safe_doc_type}.docx"
            output_path = Path.home() / 'Desktop' / filename
        else:
            output_path = Path(output_path)
            
        # 确保输出目录存在
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 恢复页眉页脚引用（必须在保存前执行）
        if actual_template and Path(actual_template).exists():
            self.restore_header_footer_refs(doc, template_header_refs, template_footer_refs)
            
            # 恢复脚注格式设置（优先克隆模板 footnotePr，确保编号格式/位置/分隔线与模板完全一致）
            import copy
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn
            for section in doc.sections:
                sectPr = section._sectPr
                existing_fp = sectPr.find(qn('w:footnotePr'))
                if existing_fp is not None:
                    sectPr.remove(existing_fp)
                if template_footnote_pr is not None:
                    sectPr.append(copy.deepcopy(template_footnote_pr))
                else:
                    # 兜底：添加默认 footnotePr
                    fp = OxmlElement('w:footnotePr')
                    numFmt = OxmlElement('w:numFmt')
                    numFmt.set(qn('w:val'), 'decimal')
                    fp.append(numFmt)
                    # 位置：页面底端
                    pos = OxmlElement('w:pos')
                    pos.set(qn('w:val'), 'pageBottom')
                    fp.append(pos)
                    sectPr.append(fp)
        
        # 保存文档
        doc.save(str(output_path))
        
        # 自动注入 Markdown 风格脚注（[^N] -> Word footnoteReference + footnote）
        self._inject_footnotes(output_path)
        
        # 自动注入页眉页脚
        self._apply_header_footer(output_path)
        
        return str(output_path)


    def merge_trial_documents(self, doc_paths, output_path, suspect_name='', crime_name='', include_cover_toc=False):
        """
        合并审判阶段开庭材料（发问提纲、质证意见书、辩护词）
        
        Args:
            doc_paths: 按开庭使用顺序排列的文档路径列表
            output_path: 输出文件路径（可选）
            suspect_name: 嫌疑人姓名
            crime_name: 罪名
            
        Returns:
            合并后的文件路径
        """
        if not doc_paths:
            return None

        from docx.oxml.ns import qn
        import copy

        # 使用开庭材料模板创建新文档
        template_path = self.get_template_path('开庭材料')
        if template_path and Path(template_path).exists():
            doc = Document(template_path)
            template_header_refs = []
            template_footer_refs = []
            template_footnote_pr = None
            for section in doc.sections:
                sectPr = section._sectPr
                for child in sectPr:
                    tag = child.tag.split('}')[-1]
                    if tag == 'headerReference':
                        template_header_refs.append((child.get(qn('w:type'), 'default'), child.get(qn('r:id'))))
                    elif tag == 'footerReference':
                        template_footer_refs.append((child.get(qn('w:type'), 'default'), child.get(qn('r:id'))))
                    elif tag == 'footnotePr':
                        template_footnote_pr = child
            body = doc.element.body
            for child in list(body):
                if child.tag.endswith(('p', 'tbl')):
                    body.remove(child)
        else:
            doc = Document()
            if doc.sections:
                self.setup_section(doc.sections[0])
                self.setup_header_footer(doc)
            template_header_refs = []
            template_footer_refs = []
            template_footnote_pr = None

        # 添加封面和目录
        if include_cover_toc:
            case_title = f"关于{suspect_name}涉嫌{crime_name}一案" if suspect_name and crime_name else ""
            self._add_cover_page(doc, case_title, "开庭材料")
            doc.add_page_break()
            self._add_toc_page(doc)
            doc.add_page_break()

        # 复制各文档内容
        for idx, path in enumerate(doc_paths):
            if idx > 0:
                doc.add_page_break()
            source_doc = Document(path)
            for para in source_doc.paragraphs:
                new_para = doc.add_paragraph()
                new_para.paragraph_format.alignment = para.paragraph_format.alignment
                new_para.paragraph_format.line_spacing = para.paragraph_format.line_spacing
                new_para.paragraph_format.line_spacing_rule = para.paragraph_format.line_spacing_rule
                new_para.paragraph_format.first_line_indent = para.paragraph_format.first_line_indent
                new_para.paragraph_format.space_before = para.paragraph_format.space_before
                new_para.paragraph_format.space_after = para.paragraph_format.space_after
                new_para.paragraph_format.left_indent = para.paragraph_format.left_indent
                new_para.paragraph_format.right_indent = para.paragraph_format.right_indent
                for run in para.runs:
                    new_run = new_para.add_run(run.text)
                    new_run.font.name = run.font.name
                    new_run.font.size = run.font.size
                    new_run.font.bold = run.font.bold
                    new_run.font.italic = run.font.italic
                    new_run.font.underline = run.font.underline
                    if run.font.color and run.font.color.rgb:
                        new_run.font.color.rgb = run.font.color.rgb
                    if run.font.name:
                        new_run._element.rPr.rFonts.set(qn('w:eastAsia'), run.font.name)

            for table in source_doc.tables:
                new_table = doc.add_table(rows=len(table.rows), cols=len(table.columns))
                new_table.style = table.style
                for i, row in enumerate(table.rows):
                    for j, cell in enumerate(row.cells):
                        new_cell = new_table.rows[i].cells[j]
                        # 清空单元格默认生成的段落
                        for p in new_cell.paragraphs:
                            p.clear()
                        # 复制源单元格的段落和run
                        for p_idx, para in enumerate(cell.paragraphs):
                            if p_idx < len(new_cell.paragraphs):
                                np = new_cell.paragraphs[p_idx]
                            else:
                                np = new_cell.add_paragraph()
                            np.paragraph_format.alignment = para.paragraph_format.alignment
                            for run in para.runs:
                                nr = np.add_run(run.text)
                                nr.font.name = run.font.name
                                nr.font.size = run.font.size
                                nr.font.bold = run.font.bold
                                if run.font.name:
                                    nr._element.rPr.rFonts.set(qn('w:eastAsia'), run.font.name)

        # 恢复页眉页脚引用和脚注格式
        if template_footnote_pr is not None:
            for section in doc.sections:
                sectPr = section._sectPr
                existing_fp = sectPr.find(qn('w:footnotePr'))
                if existing_fp is not None:
                    sectPr.remove(existing_fp)
                sectPr.append(copy.deepcopy(template_footnote_pr))

        # 确定输出路径
        if output_path is None:
            if suspect_name and crime_name:
                filename = f"{suspect_name}涉嫌{crime_name}案开庭材料.docx"
            elif suspect_name:
                filename = f"{suspect_name}案开庭材料.docx"
            else:
                filename = "开庭材料.docx"
            output_path = Path.home() / 'Desktop' / filename
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(output_path))
        return str(output_path)
        
    def generate_reading_notes(self, content, missing_parts=None, output_path=None,
                               suspect_name='', crime_name=''):
        """
        生成阅卷笔录（支持待补充内容标记）
        
        Args:
            content: 阅卷笔录主要内容（Markdown格式）
            missing_parts: 无法读取的内容列表，每项为字典 {
                'volume': '卷X',
                'pages': '第XX-XX页',
                'evidence_type': '证据类型',
                'issue': '问题描述',
                'required': '需要补充的内容',
                'current_info': '当前可获取的信息（可选）'
            }
            output_path: 输出文件路径
            suspect_name: 嫌疑人姓名
            crime_name: 罪名
            
        Returns:
            生成的文件路径
        """
        # 如果有无法读取的内容，先提示用户
        if missing_parts and len(missing_parts) > 0:
            print("\n" + "=" * 70)
            print("⚠️ 阅卷笔录制作提示")
            print("=" * 70)
            print("\n在阅卷过程中，发现以下案卷内容无法读取，需要您补充：\n")
            
            for i, part in enumerate(missing_parts, 1):
                print(f"{i}、【{part['volume']}{part['pages']}】{part['evidence_type']}")
                print(f"   问题：{part['issue']}")
                print(f"   需要：{part['required']}")
                if part.get('current_info'):
                    print(f"   当前可获取：{part['current_info']}")
                print()
            
            print("=" * 70)
            print("请补充以上材料后，我将继续为您完善阅卷笔录。")
            print("=" * 70 + "\n")
            
            # 生成待补充清单（Markdown格式）
            supplement_section = "\n## 八、待补充内容清单\n\n"
            supplement_section += "以下案卷内容因无法读取，需要补充后方可完善阅卷笔录：\n\n"
            
            for i, part in enumerate(missing_parts, 1):
                supplement_section += f"{i}、【{part['volume']}{part['pages']}】{part['evidence_type']}\n"
                supplement_section += f"   问题：{part['issue']}\n"
                supplement_section += f"   需要：{part['required']}\n\n"
            
            supplement_section += "请补充以上材料后继续完善阅卷笔录。\n"
            
            # 将待补充清单添加到内容末尾
            full_content = content + supplement_section
            
            # 先生成草稿文件
            date_str = datetime.now().strftime('%Y%m%d')
            draft_path = Path.home() / 'Desktop' / f"{date_str}_阅卷笔录_{suspect_name}_{crime_name}_草稿.md"
            draft_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(draft_path, 'w', encoding='utf-8') as f:
                f.write(full_content)
            
            print(f"已生成草稿文件：{draft_path}")
            print(f"补充材料后，将生成正式文档。")
            
            return str(draft_path)
        
        # 如果没有待补充内容，或用户已补充，生成正式Word文档
        return self.generate_document(
            content=content,
            doc_type='阅卷笔录',
            output_path=output_path,
            suspect_name=suspect_name,
            crime_name=crime_name
        )


def main():
    """命令行入口"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='刑事辩护文书Word文档生成工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  %(prog)s input.md -t "辩护词" -n "张三" -c "诈骗罪"
  %(prog)s input.md -o output.docx
  echo "# 标题\n正文" | %(prog)s -t "取保候审申请书"

格式说明:
  生成的文档将严格按照统一格式标准排版（所有文书通用）：
  - 页面: A4，页边距上下2.54cm，左右3.17cm
  - 案件标题: 华文楷体，15pt，加粗，居中
  - 文书标题: 黑体，24pt，加粗，居中
  - 正文/一级标题/落款/日期: 宋体，15pt，首行缩进1.06cm，行距固定值28磅
  - 页眉页脚: 与模板完全一致（保留header/footer引用）
  - 脚注格式: 与模板完全一致（保留footnotePr设置）
        '''
    )
    
    parser.add_argument('input', nargs='?', help='输入Markdown文件路径')
    parser.add_argument('-o', '--output', help='输出Word文件路径')
    parser.add_argument('-t', '--type', help='文书类型（如：辩护词、取保候审申请书等）')
    parser.add_argument('-n', '--name', dest='suspect_name', help='嫌疑人/被告人姓名')
    parser.add_argument('-c', '--crime', dest='crime_name', help='罪名')
    parser.add_argument('--content', help='直接提供Markdown内容（替代文件输入）')
    parser.add_argument('--template', help='指定模板文件路径')
    parser.add_argument('--merge', help='合并开庭材料，传入逗号分隔的Word文件路径列表')
    parser.add_argument('--skip-validation', action='store_true', help='跳过自动质检（仅限检索报告、分析草稿等非正式文书）')
    parser.add_argument('--include-cover-toc', action='store_true', help='添加封面和目录')
    parser.add_argument('--no-include-cover-toc', action='store_true', help='不添加封面和目录')
    
    args = parser.parse_args()
    
    generator = LegalDocumentGenerator()
    
    # 合并模式
    if args.merge:
        doc_paths = [p.strip() for p in args.merge.split(',') if p.strip()]
        output_path = generator.merge_trial_documents(
            doc_paths=doc_paths,
            output_path=args.output,
            suspect_name=args.suspect_name or '',
            crime_name=args.crime_name or ''
        )
        if output_path:
            print(f"开庭材料已合并：{output_path}")
        else:
            print("错误：未提供有效的文档路径")
        sys.exit(0)
    
    # 读取内容
    if args.content:
        content = args.content
    elif args.input:
        with open(args.input, 'r', encoding='utf-8') as f:
            content = f.read()
    else:
        # 从标准输入读取
        content = sys.stdin.read()
        
    if not content.strip():
        print("错误：未提供内容")
        sys.exit(1)
        
    # 封面和目录：命令行显式指定 > 默认不添加
    if args.include_cover_toc:
        include_cover_toc = True
    elif args.no_include_cover_toc:
        include_cover_toc = False
    else:
        include_cover_toc = False  # 默认不添加，避免自动化流程阻塞

    # 生成文档
    try:
        output_path = generator.generate_document(
            content=content,
            doc_type=args.type,
            output_path=args.output,
            suspect_name=args.suspect_name or '',
            crime_name=args.crime_name or '',
            template_path=args.template,
            skip_validation=args.skip_validation,
            include_cover_toc=include_cover_toc
        )
    except RuntimeError as e:
        print(str(e))
        sys.exit(1)
    except Exception as e:
        print(f"文档生成失败：{e}")
        sys.exit(1)
    
    print(f"文档已生成：{output_path}")


def _cli_main():
    """CLI入口包装，捕获意外异常"""
    try:
        main()
    except KeyboardInterrupt:
        print("\n操作已取消")
        sys.exit(130)
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)


if __name__ == '__main__':
    _cli_main()
