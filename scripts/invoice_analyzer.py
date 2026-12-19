#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发票智能分析器
从 OCR 文本或结构化文件中提取发票要素，自动去重、统计、异常检测。
输出：结构化发票清单 + 统计摘要 + 异常标记 + Markdown 报告。
"""

import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


def parse_amount(val):
    """解析金额"""
    if val is None:
        return 0.0
    val = str(val).replace(",", "").replace("，", "").strip()
    if val in ("", "-", "—", "/"):
        return 0.0
    try:
        return float(val)
    except ValueError:
        return 0.0


def normalize_date(date_str):
    """标准化日期"""
    if not date_str:
        return ""
    date_str = str(date_str).strip()
    if re.match(r"\d{4}-\d{2}-\d{2}", date_str):
        return date_str[:10]
    if re.match(r"\d{4}/\d{2}/\d{2}", date_str):
        return date_str.replace("/", "-")
    m = re.match(r"(\d{4})年(\d{1,2})月(\d{1,2})日", date_str)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    if re.match(r"\d{8}", date_str):
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
    return date_str


def extract_invoices_from_ocr(text):
    """从 OCR 文本中提取发票信息"""
    invoices = []

    # 发票通常有明显的分段：每张发票以 "发票代码" 开头
    # 策略：按 "发票代码" 拆分块，使每个块包含一张完整发票
    blocks = re.split(r"(发票代码)", text)
    merged_blocks = []
    current = ""
    for piece in blocks:
        if piece == "发票代码":
            if current.strip():
                merged_blocks.append(current)
            current = piece
        else:
            current += piece
    if current.strip():
        merged_blocks.append(current)

    # 如果拆分效果不好，尝试按换行分段
    if len(merged_blocks) < 2:
        merged_blocks = [text]

    for block in merged_blocks:
        block = block.strip()
        if len(block) < 10:
            continue

        inv = {
            "code": "", "number": "", "date": "",
            "seller": "", "buyer": "", "amount": 0.0, "tax": 0.0, "total": 0.0,
            "goods": "", "type": "",
        }

        # 发票代码：10位或12位数字
        code_match = re.search(r"发票代码[：:]\s*(\d{10,12})", block)
        if code_match:
            inv["code"] = code_match.group(1)

        # 发票号码：8位或20位数字
        number_match = re.search(r"发票号码[：:]\s*(\d{8,20})", block)
        if number_match:
            inv["number"] = number_match.group(1)

        # 如果按关键字没找到，尝试在整个文本中找孤立的代码和号码
        if not inv["code"]:
            codes = re.findall(r"\b(\d{12})\b", block)
            if codes:
                inv["code"] = codes[0]
        if not inv["number"]:
            numbers = re.findall(r"\b(\d{8,20})\b", block)
            # 排除已用作代码的数字
            candidates = [n for n in numbers if n != inv["code"]]
            if candidates:
                inv["number"] = candidates[0]

        # 开票日期
        date_match = re.search(r"开票日期[：:]\s*(\d{4}[年/-]\d{1,2}[月/-]\d{1,2}[日]?)", block)
        if date_match:
            inv["date"] = normalize_date(date_match.group(1))

        # 购销方
        seller_match = re.search(r"销售方[^\n]*名称[：:]\s*([^\n]{2,50})", block)
        if seller_match:
            inv["seller"] = seller_match.group(1).strip()
        buyer_match = re.search(r"购买方[^\n]*名称[：:]\s*([^\n]{2,50})", block)
        if buyer_match:
            inv["buyer"] = buyer_match.group(1).strip()

        # 如果购销方关键字没找到，尝试 "名称:" 后面跟公司名
        if not inv["seller"]:
            names = re.findall(r"名称[：:]\s*([^\n]{2,50}?)(?:纳税人识别号|统一社会信用代码)", block)
            if len(names) >= 2:
                inv["buyer"] = names[0].strip()
                inv["seller"] = names[1].strip()
            elif len(names) == 1:
                inv["buyer"] = names[0].strip()

        # 金额：通常有"合计金额"、"价税合计"、"¥"等
        # 先找价税合计（总额）
        total_match = re.search(r"价税合计[（(]大写[)）][^\n]*[¥￥]\s*([\d,]+\.\d{2})", block)
        if total_match:
            inv["total"] = parse_amount(total_match.group(1))

        # 金额（不含税）
        amount_match = re.search(r"(?:合计金额|金额[（(]小写[)）])[：:]\s*[¥￥]?\s*([\d,]+\.\d{2})", block)
        if amount_match:
            inv["amount"] = parse_amount(amount_match.group(1))

        # 税额
        tax_match = re.search(r"(?:合计税额|税额[（(]小写[)）])[：:]\s*[¥￥]?\s*([\d,]+\.\d{2})", block)
        if tax_match:
            inv["tax"] = parse_amount(tax_match.group(1))

        # 如果没有总额但有金额+税额，推算总额
        if inv["total"] == 0 and inv["amount"] > 0:
            inv["total"] = inv["amount"] + inv["tax"]

        # 货物/服务名称
        goods_match = re.search(r"(?:货物或应税劳务、服务名称|项目名称)[^\n]*\n([^\n]{2,100})", block)
        if goods_match:
            inv["goods"] = goods_match.group(1).strip()

        # 发票类型
        if "专用发票" in block:
            inv["type"] = "增值税专用发票"
        elif "普通发票" in block:
            inv["type"] = "增值税普通发票"
        elif "电子" in block:
            inv["type"] = "电子发票"
        else:
            inv["type"] = "未知"

        # 只有当至少找到代码、号码、日期、金额之一时才保留
        if any([inv["code"], inv["number"], inv["date"], inv["total"] > 0, inv["amount"] > 0]):
            invoices.append(inv)

    return invoices


def parse_csv_invoices(file_path):
    """解析 CSV/Excel 导出的发票清单"""
    invoices = []
    path = Path(file_path)
    encoding = "utf-8"
    try:
        with open(path, "r", encoding=encoding) as f:
            sample = f.read(4096)
    except UnicodeDecodeError:
        encoding = "gbk"
        with open(path, "r", encoding=encoding) as f:
            sample = f.read(4096)

    delimiter = "," if sample.count(",") > sample.count("\t") else "\t"

    with open(path, "r", encoding=encoding) as f:
        reader = csv.reader(f, delimiter=delimiter)
        try:
            header = next(reader)
        except StopIteration:
            return invoices

        headers = [h.strip().replace("\ufeff", "") for h in header]
        lower_headers = [h.lower() for h in headers]

        # 列名映射
        col_map = {}
        keywords = {
            "code": ["发票代码", "代码"],
            "number": ["发票号码", "发票号码", "号码", "票号"],
            "date": ["开票日期", "日期"],
            "seller": ["销售方", "销方", "销售方名称"],
            "buyer": ["购买方", "购方", "购买方名称"],
            "amount": ["金额", "不含税金额"],
            "tax": ["税额", "税率"],
            "total": ["价税合计", "合计金额", "总金额"],
            "goods": ["货物名称", "商品名称", "项目名称", "服务名称"],
            "type": ["发票类型", "发票种类"],
        }
        for field, kws in keywords.items():
            for idx, h in enumerate(lower_headers):
                if any(k in h for k in kws):
                    col_map[field] = idx
                    break

        for row in reader:
            if not row:
                continue
            inv = {"code": "", "number": "", "date": "", "seller": "", "buyer": "",
                   "amount": 0.0, "tax": 0.0, "total": 0.0, "goods": "", "type": ""}
            for field, idx in col_map.items():
                if idx < len(row):
                    val = row[idx].strip()
                    if field in ("amount", "tax", "total"):
                        inv[field] = parse_amount(val)
                    elif field == "date":
                        inv[field] = normalize_date(val)
                    else:
                        inv[field] = val
            if any([inv["code"], inv["number"], inv["date"], inv["total"] > 0]):
                invoices.append(inv)

    return invoices


def analyze_invoices(invoices):
    """分析发票数据"""
    if not invoices:
        return {}

    total_amount = sum(inv["amount"] for inv in invoices)
    total_tax = sum(inv["tax"] for inv in invoices)
    total_sum = sum(inv["total"] for inv in invoices)

    # 去重（按代码+号码）
    seen = set()
    duplicates = []
    unique_invoices = []
    for inv in invoices:
        key = f"{inv['code']}_{inv['number']}"
        if key in seen and key != "_":
            duplicates.append(inv)
        else:
            seen.add(key)
            unique_invoices.append(inv)

    # 按购销方统计
    seller_stats = defaultdict(lambda: {"count": 0, "amount": 0.0, "total": 0.0})
    buyer_stats = defaultdict(lambda: {"count": 0, "amount": 0.0, "total": 0.0})
    for inv in unique_invoices:
        if inv["seller"]:
            seller_stats[inv["seller"]]["count"] += 1
            seller_stats[inv["seller"]]["amount"] += inv["amount"]
            seller_stats[inv["seller"]]["total"] += inv["total"]
        if inv["buyer"]:
            buyer_stats[inv["buyer"]]["count"] += 1
            buyer_stats[inv["buyer"]]["amount"] += inv["amount"]
            buyer_stats[inv["buyer"]]["total"] += inv["total"]

    # 异常检测
    anomalies = []

    # 1. 连号发票
    numbered = [inv for inv in unique_invoices if inv["number"].isdigit()]
    numbered.sort(key=lambda x: int(x["number"]))
    for i in range(1, len(numbered)):
        prev_num = int(numbered[i - 1]["number"])
        curr_num = int(numbered[i]["number"])
        if curr_num - prev_num == 1 and numbered[i]["code"] == numbered[i - 1]["code"]:
            anomalies.append({
                "type": "连号发票",
                "message": f"发票 {numbered[i-1]['number']} 与 {numbered[i]['number']} 连号",
            })

    # 2. 金额异常（单日大额、零金额）
    for inv in unique_invoices:
        if inv["total"] == 0 and inv["amount"] == 0:
            anomalies.append({
                "type": "零金额发票",
                "message": f"发票 {inv['number']} 金额为零",
            })
        if inv["total"] > 1000000:
            anomalies.append({
                "type": "超大额发票",
                "message": f"发票 {inv['number']} 价税合计 ¥{inv['total']:,.2f}",
            })

    # 3. 日期跨度异常（开票日期集中在同一天过多）
    date_counts = defaultdict(int)
    for inv in unique_invoices:
        if inv["date"]:
            date_counts[inv["date"]] += 1
    for d, cnt in date_counts.items():
        if cnt > 20:
            anomalies.append({
                "type": "单日开票异常集中",
                "message": f"{d} 当日开票 {cnt} 张",
            })

    return {
        "total_count": len(invoices),
        "unique_count": len(unique_invoices),
        "duplicate_count": len(duplicates),
        "total_amount": total_amount,
        "total_tax": total_tax,
        "total_sum": total_sum,
        "seller_stats": seller_stats,
        "buyer_stats": buyer_stats,
        "duplicates": duplicates,
        "anomalies": anomalies,
    }


def generate_markdown_report(invoices, analysis, output_path, source_name=""):
    """生成 Markdown 报告"""
    lines = [
        "# 发票智能分析报告",
        "",
        f"**来源**: {source_name or '未指定'}",
        f"**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 一、总体统计",
        "",
        f"- **发票总数**: {analysis['total_count']} 张",
        f"- **去重后**: {analysis['unique_count']} 张",
    ]
    if analysis["duplicate_count"] > 0:
        lines.append(f"- **重复发票**: {analysis['duplicate_count']} 张 ⚠️")
    else:
        lines.append(f"- **重复发票**: 无")
    lines.extend([
        f"- **不含税金额合计**: ¥{analysis['total_amount']:,.2f}",
        f"- **税额合计**: ¥{analysis['total_tax']:,.2f}",
        f"- **价税合计总额**: ¥{analysis['total_sum']:,.2f}",
        "",
        "## 二、销售方统计（Top 10）",
        "",
        "| 销售方 | 张数 | 不含税金额 | 价税合计 |",
        "|--------|------:|------:|------:|",
    ])

    for seller, stats in sorted(analysis["seller_stats"].items(), key=lambda x: x[1]["total"], reverse=True)[:10]:
        seller_clean = seller.replace("|", "｜")[:30]
        lines.append(f"| {seller_clean} | {stats['count']} | ¥{stats['amount']:,.2f} | ¥{stats['total']:,.2f} |")

    lines.extend([
        "",
        "## 三、购买方统计（Top 10）",
        "",
        "| 购买方 | 张数 | 不含税金额 | 价税合计 |",
        "|--------|------:|------:|------:|",
    ])

    for buyer, stats in sorted(analysis["buyer_stats"].items(), key=lambda x: x[1]["total"], reverse=True)[:10]:
        buyer_clean = buyer.replace("|", "｜")[:30]
        lines.append(f"| {buyer_clean} | {stats['count']} | ¥{stats['amount']:,.2f} | ¥{stats['total']:,.2f} |")

    lines.extend([
        "",
        "## 四、异常标记",
        "",
    ])

    if analysis["anomalies"]:
        for a in analysis["anomalies"]:
            lines.append(f"- **{a['type']}**: {a['message']}")
    else:
        lines.append("> 未发现明显异常。")

    if analysis["duplicates"]:
        lines.extend([
            "",
            "## 五、重复发票明细",
            "",
            "| 发票代码 | 发票号码 | 开票日期 | 销售方 | 金额 |",
            "|----------|----------|----------|--------|------:|",
        ])
        for inv in analysis["duplicates"]:
            lines.append(
                f"| {inv['code'] or '-'} | {inv['number'] or '-'} | {inv['date'] or '-'} | "
                f"{(inv['seller'] or '').replace('|', '｜')[:15]} | ¥{inv['total']:,.2f} |"
            )

    lines.extend([
        "",
        "## 六、辩护审阅要点提示",
        "",
        "1. **核对总额**: 发票总金额是否与起诉意见书指控的涉案金额一致。",
        "2. **去重核查**: 重复发票是否系扫描件重复录入，还是存在虚假开具。",
        "3. **交易真实性**: 购销双方是否真实存在业务往来，货物/服务是否实际交付。",
        "4. **异常发票**: 连号、单日大量开具、金额巨大的发票需重点审查原始凭证及资金流向。",
        "5. **抵扣链条**: 若涉及虚开，需审查发票是否已被抵扣、资金是否回流。",
        "",
        "---",
        "> **说明**: 本报告由AI基于OCR文本或CSV数据自动解析生成，发票代码、号码、金额等可能存在识别误差，关键信息请务必与原始发票核对。",
    ])

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ 发票分析报告已保存: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="发票智能分析器")
    parser.add_argument("--input", "-i", required=True, help="输入文件（OCR文本 .txt/.md / CSV）或目录")
    parser.add_argument("--output", "-o", required=True, help="输出 Word 报告路径（默认同时生成同名 .md）")
    parser.add_argument("--source", "-s", default="", help="来源名称")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser()
    invoices = []

    if input_path.is_file():
        suffix = input_path.suffix.lower()
        if suffix == ".csv":
            invoices = parse_csv_invoices(input_path)
        elif suffix in (".txt", ".md"):
            text = input_path.read_text(encoding="utf-8")
            invoices = extract_invoices_from_ocr(text)
        else:
            print(f"不支持的文件格式: {suffix}")
            sys.exit(1)
    elif input_path.is_dir():
        for f in sorted(input_path.rglob("*")):
            if f.suffix.lower() == ".csv":
                invoices.extend(parse_csv_invoices(f))
            elif f.suffix.lower() in (".txt", ".md"):
                invoices.extend(extract_invoices_from_ocr(f.read_text(encoding="utf-8")))
    else:
        print(f"输入路径不存在: {input_path}")
        sys.exit(1)

    if not invoices:
        print("未能解析出任何发票记录，请检查输入文件格式。")
        sys.exit(1)

    analysis = analyze_invoices(invoices)
    generate_markdown_report(invoices, analysis, args.output, source_name=args.source)

    print(f"\n分析完成: 共 {analysis['total_count']} 张发票（去重后 {analysis['unique_count']} 张）")
    print(f"  价税合计总额: ¥{analysis['total_sum']:,.2f}")
    print(f"  异常标记: {len(analysis['anomalies'])} 处")
    if analysis['duplicate_count']:
        print(f"  重复发票: {analysis['duplicate_count']} 张")


if __name__ == "__main__":
    main()
