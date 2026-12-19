#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
案卷文档OCR转换器 - 刑事辩护助手集成版

将案件工作区 03_证据材料/ 中的PDF自动转换为Markdown格式，便于AI分析处理。
支持：文本型PDF直接提取、扫描版PDF OCR识别、加密PDF密码处理。

使用方式：
    # 转换指定案件的全部PDF证据材料
    python3 scripts/case_document_converter.py --case-dir ~/Desktop/张三涉嫌诈骗罪案材料

    # 转换单个PDF文件
    python3 scripts/case_document_converter.py --input ~/Desktop/笔录卷一.pdf --output-dir ~/Desktop/output

    # 提供密码（加密PDF）
    python3 scripts/case_document_converter.py --case-dir ~/Desktop/张三涉嫌诈骗罪案材料 --password your_password

    # 交互式输入密码
    python3 scripts/case_document_converter.py --case-dir ~/Desktop/张三涉嫌诈骗罪案材料 --interactive
"""

import sys
import os
import argparse
import getpass
from pathlib import Path
from datetime import datetime

# 技能根目录（用于调用 update_case_index.py）
SKILL_DIR = Path(__file__).resolve().parent.parent

try:
    import fitz
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("❌ 错误: 未安装 PyMuPDF (pymupdf)。请执行: pip3 install pymupdf")
    sys.exit(1)

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    print("⚠️ 警告: 未安装 pytesseract 或 PIL，扫描版PDF的OCR功能不可用")


def pdf_page_to_image(doc, page_num, zoom=3):
    """使用 PyMuPDF 将 PDF 页面渲染为 PIL Image"""
    page = doc[page_num]
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    return img


class PDFOCR:
    """PDF OCR处理类"""

    def __init__(self, pdf_path, password=None):
        self.pdf_path = Path(pdf_path)
        self.password = password

    def is_scanned_pdf(self, doc):
        """检测是否为扫描版PDF"""
        sample_pages = min(5, len(doc))
        image_pages = 0

        for page_num in range(sample_pages):
            page = doc[page_num]
            text = page.get_text().strip()
            image_list = page.get_images()

            if len(text) < 50 and len(image_list) > 0:
                image_pages += 1

        return image_pages >= sample_pages * 0.6

    def process_pdf_with_ocr(self, progress_callback=None):
        """使用OCR处理整个PDF"""
        if not OCR_AVAILABLE:
            return None

        try:
            pytesseract.get_tesseract_version()
        except pytesseract.TesseractNotFoundError:
            print("   ❌ OCR识别失败: 未找到 tesseract 引擎")
            print("   💡 请安装 Tesseract OCR: brew install tesseract tesseract-lang")
            return None

        try:
            doc = fitz.open(str(self.pdf_path))
            if self.password:
                doc.authenticate(self.password)

            all_text = []
            total_pages = len(doc)

            for i in range(total_pages):
                if progress_callback:
                    progress_callback(i + 1, total_pages)

                image = pdf_page_to_image(doc, i, zoom=3)
                text = pytesseract.image_to_string(image, lang='chi_sim+eng')
                all_text.append(f"\n<!-- 第{i+1}页 OCR -->")
                all_text.append(text)

            doc.close()
            return '\n'.join(all_text)
        except Exception as e:
            print(f"   OCR处理失败: {e}")
            return None


class PDFToMarkdown:
    """PDF转Markdown转换器（案件集成版）"""

    def __init__(self, pdf_path, output_dir=None, password=None):
        self.pdf_path = Path(pdf_path)
        self.output_dir = Path(output_dir) if output_dir else self.pdf_path.parent
        self.password = password
        self.doc = None
        self.used_ocr = False

    def open_pdf(self):
        """打开PDF文件，处理加密"""
        try:
            self.doc = fitz.open(str(self.pdf_path))

            if self.doc.is_encrypted:
                return False, "ENCRYPTED"

            return True, None
        except Exception as e:
            return False, str(e)

    def try_decrypt(self, password):
        """尝试用密码解密"""
        if not self.doc or not self.doc.is_encrypted:
            return True
        try:
            # 重新打开（authenticate失败后可能需要重新打开）
            self.doc.close()
            self.doc = fitz.open(str(self.pdf_path))
            if self.doc.authenticate(password):
                self.password = password
                return True
            return False
        except Exception:
            return False

    def close_pdf(self):
        if self.doc:
            self.doc.close()
            self.doc = None

    def convert(self):
        """执行转换，返回 (success, result_or_error)"""
        success, error = self.open_pdf()
        if not success:
            return False, error

        try:
            # 检测是否为扫描版PDF
            ocr_processor = PDFOCR(self.pdf_path, self.password)
            is_scanned = ocr_processor.is_scanned_pdf(self.doc)

            if is_scanned:
                if OCR_AVAILABLE:
                    ocr_text = ocr_processor.process_pdf_with_ocr()
                    if ocr_text:
                        md_content = self.build_markdown_from_ocr(ocr_text)
                        self.used_ocr = True
                    else:
                        return False, "OCR识别失败"
                else:
                    md_content = self.extract_text_normal()
            else:
                md_content = self.extract_text_normal()

            # 保持原文件名，只改扩展名
            output_filename = self.pdf_path.stem + '.md'
            output_path = self.output_dir / output_filename

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(md_content)

            return True, str(output_path)

        except Exception as e:
            return False, str(e)
        finally:
            self.close_pdf()

    def extract_text_normal(self):
        """正常提取PDF文字"""
        metadata = self.doc.metadata

        md_content = []
        md_content.append('---')
        md_content.append(f'title: "{self.pdf_path.stem}"')
        md_content.append(f'source: "{self.pdf_path.name}"')
        md_content.append(f'pages: {self.doc.page_count}')
        md_content.append(f'converted_at: "{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}"')
        md_content.append(f'converter: case_document_converter.py')
        if metadata.get('author'):
            md_content.append(f'author: "{metadata["author"]}"')
        md_content.append('---')
        md_content.append('')
        md_content.append(f'# {self.pdf_path.stem}')
        md_content.append('')

        for page_num in range(self.doc.page_count):
            page = self.doc[page_num]
            text = page.get_text()

            if text.strip():
                md_content.append(f'\n<!-- 第{page_num + 1}页 -->\n')
                md_content.append(text)
                md_content.append('\n')

        return '\n'.join(md_content)

    def build_markdown_from_ocr(self, ocr_text):
        """从OCR结果构建Markdown"""
        md_content = []
        md_content.append('---')
        md_content.append(f'title: "{self.pdf_path.stem}"')
        md_content.append(f'source: "{self.pdf_path.name}"')
        md_content.append(f'ocr_processed: true')
        md_content.append(f'pages: {self.doc.page_count}')
        md_content.append(f'converted_at: "{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}"')
        md_content.append(f'converter: case_document_converter.py')
        md_content.append('---')
        md_content.append('')
        md_content.append(f'# {self.pdf_path.stem}')
        md_content.append('')
        md_content.append('> ⚠️ 本文件由OCR识别生成，可能存在识别错误，请核对原文。')
        md_content.append('')
        md_content.append('---')
        md_content.append('')
        md_content.append(ocr_text)

        return '\n'.join(md_content)


def get_case_evidence_dir(case_dir):
    """获取案件证据材料目录"""
    case_path = Path(case_dir)
    evidence_dir = case_path / '03_证据材料'
    if evidence_dir.exists():
        return evidence_dir
    # 兼容旧版或其他命名
    for alt in ['证据材料', 'evidence', '案卷', '卷宗']:
        alt_path = case_path / alt
        if alt_path.exists():
            return alt_path
    return evidence_dir  # 默认返回标准路径（不存在时会创建）


def get_default_output_dir(case_dir):
    """获取默认输出目录（01_分析草稿/ocr_output/）"""
    case_path = Path(case_dir)
    output_dir = case_path / '01_分析草稿' / 'ocr_output'
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def update_case_index(case_dir, converted_files):
    """更新案件总览索引"""
    try:
        script_path = SKILL_DIR / 'scripts' / 'update_case_index.py'
        if not script_path.exists():
            return
        for fpath in converted_files:
            fname = Path(fpath).name
            # 调用 update_case_index.py 更新索引
            import subprocess
            subprocess.run([
                sys.executable, str(script_path),
                '--case-dir', str(case_dir),
                '--file', fname,
                '--type', '案卷OCR转换'
            ], capture_output=True)
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(description='案卷文档OCR转换器 - 刑事辩护助手集成版')
    parser.add_argument('--case-dir', type=str, help='案件工作区目录路径')
    parser.add_argument('--input', '-i', type=str, help='单个PDF文件路径')
    parser.add_argument('--output-dir', '-o', type=str, help='输出目录（默认：案件目录/01_分析草稿/ocr_output/）')
    parser.add_argument('--password', '-p', type=str, help='PDF密码（加密PDF使用）')
    parser.add_argument('--interactive', action='store_true', help='交互式输入密码')
    parser.add_argument('--no-index', action='store_true', help='不更新案件总览索引')

    args = parser.parse_args()

    if not args.case_dir and not args.input:
        print("❌ 错误: 必须指定 --case-dir 或 --input")
        parser.print_help()
        sys.exit(1)

    # 确定输入文件列表
    pdf_files = []
    output_dir = None
    case_dir = None

    if args.input:
        pdf_path = Path(args.input)
        if not pdf_path.exists():
            print(f"❌ 错误: 文件不存在: {pdf_path}")
            sys.exit(1)
        pdf_files.append(pdf_path)
        output_dir = Path(args.output_dir) if args.output_dir else pdf_path.parent
        case_dir = Path(args.case_dir) if args.case_dir else pdf_path.parent
    else:
        case_dir = Path(args.case_dir)
        evidence_dir = get_case_evidence_dir(case_dir)
        if not evidence_dir.exists():
            print(f"⚠️ 警告: 证据材料目录不存在: {evidence_dir}")
            print("   将尝试在案件根目录下查找PDF文件...")
            pdf_files = list(case_dir.glob('**/*.pdf'))
        else:
            pdf_files = list(evidence_dir.glob('*.pdf'))
            if not pdf_files:
                pdf_files = list(evidence_dir.glob('**/*.pdf'))

        output_dir = Path(args.output_dir) if args.output_dir else get_default_output_dir(case_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    if not pdf_files:
        print("⚠️ 未找到PDF文件，无需转换。")
        sys.exit(0)

    print(f"\n{'='*60}")
    print(f"📄 案卷文档OCR转换器")
    print(f"{'='*60}")
    print(f"📂 案件目录: {case_dir}")
    print(f"📥 输入文件: {len(pdf_files)} 个PDF")
    print(f"📤 输出目录: {output_dir}")
    print(f"{'='*60}\n")

    # 统计
    success_files = []
    failed_files = []
    encrypted_files = []
    ocr_files = []

    for pdf_file in pdf_files:
        print(f"📄 处理: {pdf_file.name}")

        converter = PDFToMarkdown(pdf_file, output_dir, password=args.password)
        success, result = converter.convert()

        if not success and result == "ENCRYPTED":
            print(f"   🔒 检测到加密PDF")
            encrypted_files.append(str(pdf_file))

            password = args.password
            if args.interactive or not password:
                # 交互式提示
                prompt_msg = f"PDF文件「{pdf_file.name}」已加密，请输入密码（直接回车跳过）: "
                try:
                    password = getpass.getpass(prompt_msg)
                except (EOFError, KeyboardInterrupt):
                    password = None

            if password:
                # 重新尝试
                converter = PDFToMarkdown(pdf_file, output_dir)
                if converter.try_decrypt(password):
                    success, result = converter.convert()
                    if success:
                        print(f"   ✅ 解密成功，已转换: {Path(result).name}")
                        success_files.append(result)
                        if converter.used_ocr:
                            ocr_files.append(result)
                        continue
                    else:
                        print(f"   ❌ 解密后转换失败: {result}")
                        failed_files.append((str(pdf_file), result))
                        continue
                else:
                    print(f"   ❌ 密码错误")
                    failed_files.append((str(pdf_file), "密码错误"))
                    continue
            else:
                print(f"   ⏭️  跳过（未提供密码）")
                failed_files.append((str(pdf_file), "未提供密码"))
                continue

        if success:
            print(f"   ✅ 转换完成: {Path(result).name}")
            success_files.append(result)
            if converter.used_ocr:
                ocr_files.append(result)
                print(f"   🔤 使用了OCR识别")
        else:
            print(f"   ❌ 转换失败: {result}")
            failed_files.append((str(pdf_file), result))

    # 生成转换报告
    report_path = output_dir / f'_conversion_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.md'
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write('# 案卷OCR转换报告\n\n')
        f.write(f'**转换时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}\n\n')
        f.write(f'**案件目录**: `{case_dir}`\n\n')
        f.write(f'**输出目录**: `{output_dir}`\n\n')
        f.write('## 转换统计\n\n')
        f.write(f'- ✅ 成功: {len(success_files)} 个\n')
        f.write(f'- ❌ 失败: {len(failed_files)} 个\n')
        f.write(f'- 🔒 加密: {len(encrypted_files)} 个\n')
        f.write(f'- 🔤 OCR识别: {len(ocr_files)} 个\n\n')

        if success_files:
            f.write('## 转换成功的文件\n\n')
            for fp in success_files:
                flag = ' (OCR)' if fp in ocr_files else ''
                f.write(f'- ✅ `{Path(fp).name}`{flag}\n')
            f.write('\n')

        if failed_files:
            f.write('## 转换失败的文件\n\n')
            for fp, err in failed_files:
                f.write(f'- ❌ `{Path(fp).name}`: {err}\n')
            f.write('\n')

        if encrypted_files and not args.password:
            f.write('## 加密PDF处理提示\n\n')
            f.write('以下文件需要密码才能转换，请使用 `--password` 参数重新运行：\n\n')
            f.write('```bash\n')
            rel = '--case-dir' if args.case_dir else '--input'
            val = f'"{case_dir}"' if args.case_dir else f'"{pdf_files[0]}"'
            f.write(f'python3 scripts/case_document_converter.py {rel} {val} --password "你的密码"\n')
            f.write('```\n\n')

    print(f"\n{'='*60}")
    print(f"📊 转换完成")
    print(f"{'='*60}")
    print(f"   ✅ 成功: {len(success_files)} 个")
    print(f"   ❌ 失败: {len(failed_files)} 个")
    print(f"   🔤 OCR: {len(ocr_files)} 个")
    print(f"   📋 报告: {report_path}")
    print(f"{'='*60}")

    # 更新案件索引
    if success_files and not args.no_index and args.case_dir:
        update_case_index(case_dir, success_files)
        print("   📝 已更新案件总览索引")

    # 如果有失败的加密文件且不是交互模式，返回非零退出码
    if failed_files and any(err == "未提供密码" for _, err in failed_files):
        sys.exit(2)

    sys.exit(0 if not failed_files else 1)


if __name__ == '__main__':
    main()
