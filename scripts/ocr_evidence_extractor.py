#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OCR证据提取分析脚本（增强版）
对证据材料图片（PNG/JPG/PDF扫描件）进行OCR文字提取，
并自动识别证据类型（银行流水、发票、笔录、鉴定意见等），对可分析类型自动调用专项分析器生成结构化报告。
最终将所有分析报告合并为一份带封面和目录的综合阅卷审查报告。
"""

import argparse
import sys
import os
import subprocess
from pathlib import Path
from datetime import datetime

try:
    from PIL import Image
except ImportError:
    print("缺少依赖: Pillow。请执行: pip3 install Pillow")
    sys.exit(1)

try:
    import pytesseract
except ImportError:
    print("缺少依赖: pytesseract。请执行: pip3 install pytesseract")
    sys.exit(1)

try:
    from pdf2image import convert_from_path
    HAS_PDF2IMAGE = True
except ImportError:
    HAS_PDF2IMAGE = False
    print("警告: pdf2image 未安装，PDF文件将无法处理。请执行: pip3 install pdf2image")


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def ocr_image(image_path, lang='chi_sim+eng'):
    """对单张图片进行OCR识别"""
    try:
        img = Image.open(image_path)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        text = pytesseract.image_to_string(img, lang=lang)
        text = text.replace('\x0c', '').strip()
        return text
    except Exception as e:
        return f"[OCR识别失败: {e}]"


def process_pdf(pdf_path, lang='chi_sim+eng'):
    """将PDF转换为图片后逐页OCR"""
    if not HAS_PDF2IMAGE:
        return {"error": "pdf2image 未安装，无法处理PDF文件"}
    
    results = {}
    try:
        images = convert_from_path(str(pdf_path), dpi=300)
        for i, img in enumerate(images, 1):
            text = pytesseract.image_to_string(img, lang=lang)
            text = text.replace('\x0c', '').strip()
            results[f"第{i}页"] = text
        return results
    except Exception as e:
        return {"error": f"PDF处理失败: {e}"}


def detect_evidence_type(text, filename=""):
    """基于关键词和文件名自动识别证据类型"""
    text_sample = text[:2000] + text[-1000:]  # 取首尾样本提高效率
    filename_lower = filename.lower()

    # 银行流水识别规则
    bank_keywords = ["银行流水", "交易明细", "卡号", "借记卡", "贷记卡", "网银转账",
                     "ATM", "交易日期", "收入", "支出", "余额", "对方户名", "交易对手"]
    bank_filename_hints = ["流水", "交易明细", "bank", "statement"]
    bank_score = sum(1 for k in bank_keywords if k in text_sample)
    bank_score += sum(2 for h in bank_filename_hints if h in filename_lower)

    # 发票识别规则
    invoice_keywords = ["发票代码", "发票号码", "开票日期", "增值税", "专用发票",
                        "普通发票", "电子发票", "销售方", "购买方", "价税合计", "不含税金额"]
    invoice_filename_hints = ["发票", "invoice", "vat"]
    invoice_score = sum(1 for k in invoice_keywords if k in text_sample)
    invoice_score += sum(2 for h in invoice_filename_hints if h in filename_lower)

    # 笔录识别规则
    record_keywords = ["讯问笔录", "询问笔录", "供述", "证人", "被讯问人", "侦查员", "记录人"]
    record_filename_hints = ["笔录", "讯问", "询问"]
    record_score = sum(1 for k in record_keywords if k in text_sample)
    record_score += sum(2 for h in record_filename_hints if h in filename_lower)

    # 鉴定意见识别规则
    expert_keywords = ["司法鉴定", "鉴定意见", "鉴定书", "检验报告", "鉴定人", "鉴定机构", "检材", "鉴定方法"]
    expert_filename_hints = ["鉴定", "司法鉴定", "检验报告", "expert"]
    expert_score = sum(1 for k in expert_keywords if k in text_sample)
    expert_score += sum(2 for h in expert_filename_hints if h in filename_lower)

    scores = {
        "银行流水": bank_score,
        "发票": invoice_score,
        "笔录": record_score,
        "鉴定意见": expert_score,
    }

    best_type = max(scores, key=scores.get)
    if scores[best_type] >= 3:
        return best_type
    return "其他书证"


def run_analyzer(evidence_type, text_content, output_dir, source_name, threshold=50000):
    """对特定证据类型调用专项分析器（生成独立报告）"""
    skill_path = get_skill_path()
    temp_text_path = output_dir / f"_temp_{source_name}_{datetime.now().strftime('%H%M%S')}.txt"
    temp_text_path.write_text(text_content, encoding="utf-8")

    report_path = output_dir / f"{source_name}_分析报告.docx"

    if evidence_type == "银行流水":
        cmd = [
            sys.executable,
            str(skill_path / "scripts" / "bank_statement_analyzer.py"),
            "--input", str(temp_text_path),
            "--output", str(report_path),
            "--source", source_name,
            "--threshold", str(threshold),
        ]
    elif evidence_type == "发票":
        cmd = [
            sys.executable,
            str(skill_path / "scripts" / "invoice_analyzer.py"),
            "--input", str(temp_text_path),
            "--output", str(report_path),
            "--source", source_name,
        ]
    else:
        temp_text_path.unlink(missing_ok=True)
        return None

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)
        temp_text_path.unlink(missing_ok=True)
        if result.returncode == 0:
            return str(report_path)
        else:
            print(f"  分析器报错: {result.stderr}", file=sys.stderr)
            return None
    except Exception as e:
        temp_text_path.unlink(missing_ok=True)
        print(f"  调用分析器失败: {e}", file=sys.stderr)
        return None


def _generate_merged_report(output_dir, merged_md_path, merged_docx_path):
    """合并所有子报告为一份带封面和目录的 Word 文档"""
    md_files = sorted(output_dir.glob("*.md"))
    # 排除主OCR结果和最终合并报告本身
    exclude_names = {merged_md_path.name, "OCR结果.md"}
    report_mds = [f for f in md_files if f.name not in exclude_names]

    # 逻辑排序
    order = {
        "笔录时空审查": 1,
        "鉴定意见审查": 2,
        "银行流水分析": 3,
        "发票分析": 4,
        "全案时间轴": 5,
        "人物关系图谱": 6,
    }
    def sort_key(f):
        for k, v in order.items():
            if k in f.name:
                return v
        return 99
    report_mds.sort(key=sort_key)

    lines = ["# 智能阅卷综合分析报告\n"]
    for md_file in report_mds:
        content = md_file.read_text(encoding="utf-8")
        lines.append(f"\n---\n")
        lines.append(content)

    merged_content = "\n".join(lines)
    merged_md_path.write_text(merged_content, encoding="utf-8")

    # 生成Word（带封面和目录）
    sys.path.insert(0, str(get_skill_path()))
    from word_generator import LegalDocumentGenerator
    import os

    gen = LegalDocumentGenerator()
    orig_cwd = os.getcwd()
    try:
        os.chdir(output_dir)
        gen.generate_document(
            content=merged_content,
            doc_type="阅卷审查报告",
            output_path=str(merged_docx_path),
            skip_validation=True,
            include_cover_toc=True
        )
    finally:
        os.chdir(orig_cwd)

    return str(merged_docx_path)


def process_directory(input_dir, output_file, lang='chi_sim+eng', auto_analyze=True, threshold=50000):
    """处理目录下的所有图片和PDF文件"""
    input_path = Path(input_dir).expanduser()
    output_path = Path(output_file).expanduser()
    
    if not input_path.exists():
        print(f"输入目录不存在: {input_path}")
        sys.exit(1)
    
    image_extensions = {'.png', '.jpg', '.jpeg', '.tiff', '.tif', '.bmp', '.gif'}
    pdf_extension = {'.pdf'}
    
    # 递归扫描子目录
    files = sorted([
        f for f in input_path.rglob('*')
        if f.is_file() and (f.suffix.lower() in image_extensions or f.suffix.lower() in pdf_extension)
    ])
    
    if not files:
        print(f"目录下未找到支持的文件: {input_path}")
        sys.exit(1)
    
    output_dir = output_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    # 用于保存单份OCR文本的目录
    ocr_texts_dir = output_dir / "ocr_texts"
    ocr_texts_dir.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as out:
        out.write(f"# OCR证据提取结果\n\n")
        out.write(f"**提取时间**: {datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}\n\n")
        out.write(f"**来源目录**: `{input_path}`\n\n")
        out.write(f"**文件数量**: {len(files)}\n\n")
        out.write("---\n\n")
        
        for idx, file_path in enumerate(files, 1):
            rel_path = file_path.relative_to(input_path)
            out.write(f"## {idx}. {rel_path}\n\n")
            
            full_text = ""
            if file_path.suffix.lower() in pdf_extension:
                results = process_pdf(file_path, lang)
                if "error" in results:
                    out.write(f"> ⚠️ {results['error']}\n\n")
                else:
                    for page_name, text in results.items():
                        out.write(f"### {page_name}\n\n")
                        out.write(f"```\n{text}\n```\n\n")
                        full_text += text + "\n"
            else:
                text = ocr_image(file_path, lang)
                out.write(f"```\n{text}\n```\n\n")
                full_text = text

            # 保存单份OCR文本供目录级分析器使用
            ocr_txt_path = ocr_texts_dir / f"{file_path.stem}.txt"
            ocr_txt_path.write_text(full_text, encoding="utf-8")
            
            # 自动识别证据类型并调用分析器
            if auto_analyze and full_text and not full_text.startswith("[OCR识别失败"):
                evidence_type = detect_evidence_type(full_text, file_path.name)
                out.write(f"**自动识别证据类型**: {evidence_type}\n\n")
                
                # 银行流水、发票：按文件生成独立报告；笔录、鉴定意见：由目录级分析器统一处理
                if evidence_type in ("银行流水", "发票"):
                    source_name = file_path.stem
                    report_path = run_analyzer(
                        evidence_type, full_text, output_dir,
                        source_name, threshold=threshold
                    )
                    if report_path:
                        out.write(f"> ✅ 已生成专项分析报告: `{Path(report_path).name}`\n\n")
                    else:
                        out.write("> ⚠️ 专项分析失败，请检查原始OCR文本质量\n\n")
                else:
                    out.write(f"> 该证据类型将纳入综合审查报告统一分析。\n\n")
            
            out.write("---\n\n")
    
    print(f"OCR提取完成，结果保存至: {output_path}")
    print(f"共处理 {len(files)} 个文件")

    # 目录级综合分析
    if auto_analyze:
        print("\n开始生成目录级综合分析报告...")
        _run_directory_analyzers(str(ocr_texts_dir), str(output_dir))

        # 合并所有报告
        merged_md = output_dir / "综合阅卷审查报告.md"
        merged_docx = output_dir / "综合阅卷审查报告.docx"
        result = _generate_merged_report(output_dir, merged_md, merged_docx)
        print(f"\n✅ 综合阅卷审查报告已生成: {result}")


def _run_directory_analyzers(ocr_texts_dir, output_dir):
    """调用目录级分析器生成统一报告"""
    skill_path = get_skill_path()
    out_dir = Path(output_dir)

    analyzers = [
        (
            "笔录时空审查",
            str(skill_path / "scripts" / "interrogation_analyzer.py"),
            str(out_dir / "笔录时空审查报告.docx"),
        ),
        (
            "鉴定意见审查",
            str(skill_path / "scripts" / "expert_opinion_analyzer.py"),
            str(out_dir / "鉴定意见审查报告.docx"),
        ),
        (
            "全案时间轴",
            str(skill_path / "scripts" / "case_timeline_analyzer.py"),
            str(out_dir / "全案时间轴审查报告.docx"),
        ),
        (
            "人物关系图谱",
            str(skill_path / "scripts" / "case_relationship_graph.py"),
            str(out_dir / "人物关系图谱报告.docx"),
        ),
    ]

    for name, script, report_path in analyzers:
        cmd = [sys.executable, script, ocr_texts_dir, "--output", report_path]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=180)
            if result.returncode == 0:
                print(f"  ✅ {name}报告已生成")
            else:
                print(f"  ⚠️ {name}报告生成失败: {result.stderr.strip()}")
        except Exception as e:
            print(f"  ⚠️ {name}报告调用异常: {e}")


def main():
    parser = argparse.ArgumentParser(description='OCR证据提取分析（增强版）')
    parser.add_argument('--input', '-i', required=True, help='输入目录或文件路径')
    parser.add_argument('--output', '-o', required=True, help='输出主报告Markdown文件路径（综合分析报告将保存在同一目录）')
    parser.add_argument('--lang', '-l', default='chi_sim+eng', help='OCR语言包（默认: chi_sim+eng）')
    parser.add_argument('--no-auto-analyze', action='store_true', help='关闭证据类型自动识别与专项分析')
    parser.add_argument('--threshold', '-t', type=float, default=50000, help='银行流水大额交易阈值（默认50000）')
    args = parser.parse_args()
    
    input_path = Path(args.input).expanduser()
    
    if input_path.is_dir():
        process_directory(
            input_path, args.output, args.lang,
            auto_analyze=not args.no_auto_analyze,
            threshold=args.threshold
        )
    elif input_path.is_file():
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as out:
            out.write(f"# OCR证据提取结果\n\n")
            out.write(f"**提取时间**: {datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}\n\n")
            out.write(f"**来源文件**: `{input_path}`\n\n")
            out.write("---\n\n")
            
            full_text = ""
            if input_path.suffix.lower() == '.pdf':
                results = process_pdf(input_path, args.lang)
                if "error" in results:
                    out.write(f"> ⚠️ {results['error']}\n\n")
                else:
                    for page_name, text in results.items():
                        out.write(f"## {page_name}\n\n")
                        out.write(f"```\n{text}\n```\n\n")
                        full_text += text + "\n"
            else:
                text = ocr_image(input_path, args.lang)
                out.write(f"```\n{text}\n```\n\n")
                full_text = text
            
            if not args.no_auto_analyze and full_text and not full_text.startswith("[OCR识别失败"):
                evidence_type = detect_evidence_type(full_text, input_path.name)
                out.write(f"**自动识别证据类型**: {evidence_type}\n\n")
                
                if evidence_type in ("银行流水", "发票"):
                    source_name = input_path.stem
                    report_path = run_analyzer(
                        evidence_type, full_text, output_path.parent,
                        source_name, threshold=args.threshold
                    )
                    if report_path:
                        out.write(f"> ✅ 已生成专项分析报告: `{Path(report_path).name}`\n\n")
                    else:
                        out.write("> ⚠️ 专项分析失败，请检查原始OCR文本质量\n\n")
                else:
                    out.write(f"> 该证据类型暂无自动分析器，已输出原始OCR文本。\n\n")
        
        print(f"OCR提取完成，结果保存至: {output_path}")
    else:
        print(f"输入路径不存在: {input_path}")
        sys.exit(1)


if __name__ == '__main__':
    main()
