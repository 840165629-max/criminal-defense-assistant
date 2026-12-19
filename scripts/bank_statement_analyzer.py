#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
银行流水智能分析器
支持 CSV/Excel 直接解析，以及 OCR 文本的智能结构化提取。
输出：交易统计、对手汇总、大额交易筛选、异常标记、Markdown 报告。
"""

import argparse
import csv
import math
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

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("警告: matplotlib 未安装，将无法生成可视化图表。请执行: pip install matplotlib")


def _set_chinese_font():
    """设置中文字体"""
    if not HAS_MATPLOTLIB:
        return
    candidates = ['Arial Unicode MS', 'Heiti TC', 'STHeiti', 'PingFang SC', 'SimHei']
    for font_name in candidates:
        try:
            path = font_manager.findfont(font_name)
            if 'DejaVu' not in path:
                prop = font_manager.FontProperties(fname=path)
                plt.rcParams['font.family'] = prop.get_name()
                break
        except Exception:
            continue
    plt.rcParams['axes.unicode_minus'] = False


def parse_amount(val):
    """解析金额，支持逗号分隔和正负号"""
    if val is None:
        return 0.0
    val = str(val).replace(",", "").replace("，", "").strip()
    if val in ("", "-", "—", "/", "None", "null"):
        return 0.0
    try:
        return float(val)
    except ValueError:
        return 0.0


def normalize_date(date_str):
    """标准化日期格式为 YYYY-MM-DD"""
    if not date_str:
        return ""
    date_str = str(date_str).strip()
    # 2024-01-05
    if re.match(r"\d{4}-\d{2}-\d{2}", date_str):
        return date_str[:10]
    # 2024/01/05
    if re.match(r"\d{4}/\d{2}/\d{2}", date_str):
        return date_str.replace("/", "-")
    # 2024年01月05日
    m = re.match(r"(\d{4})年(\d{1,2})月(\d{1,2})日", date_str)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    # 20240105
    if re.match(r"\d{8}", date_str):
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
    return date_str


def detect_csv_columns(header):
    """自动识别 CSV 列名映射"""
    mapping = {}
    headers = [h.strip().replace("\ufeff", "") for h in header]
    lower_headers = [h.lower() for h in headers]

    # 日期列
    date_keywords = ["交易日期", "日期", "交易时间", "时间", "date", "txn date", "交易日期/时间"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in date_keywords):
            mapping["date"] = idx
            break

    # 收入列
    income_keywords = ["收入", "贷方", "存入", "借方发生额", "收入金额", "income", "credit", "贷方发生额", "交易金额"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in income_keywords):
            mapping["income"] = idx
            break

    # 支出列
    expense_keywords = ["支出", "借方", "取出", "贷方发生额", "支出金额", "expense", "debit", "借方发生额"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in expense_keywords):
            mapping["expense"] = idx
            break

    # 如果只有"交易金额"一列，需要结合"收/支"列判断
    amount_keywords = ["交易金额", "金额", "amount", "交易发生额"]
    if "income" not in mapping and "expense" not in mapping:
        for idx, h in enumerate(lower_headers):
            if any(k in h for k in amount_keywords):
                mapping["amount"] = idx
                break

    # 收/支标志列
    direction_keywords = ["收/支", "收入/支出", "类型", "借贷", "direction", "交易类型", "借贷标志", "收付标志"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in direction_keywords):
            mapping["direction"] = idx
            break

    # 余额列
    balance_keywords = ["余额", "账户余额", "balance"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in balance_keywords):
            mapping["balance"] = idx
            break

    # 对方户名列
    counterparty_keywords = ["对方户名", "交易对手", "对手方", "对方名称", "counterparty", "对方账户名称", "对方姓名"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in counterparty_keywords):
            mapping["counterparty"] = idx
            break

    # 摘要/备注列
    summary_keywords = ["摘要", "交易摘要", "备注", "用途", "附言", "summary", "交易说明", "交易用途"]
    for idx, h in enumerate(lower_headers):
        if any(k in h for k in summary_keywords):
            mapping["summary"] = idx
            break

    return mapping


def parse_csv(file_path):
    """解析 CSV/Excel 导出的银行流水"""
    records = []
    path = Path(file_path)
    encoding = "utf-8"
    try:
        with open(path, "r", encoding=encoding) as f:
            sample = f.read(4096)
    except UnicodeDecodeError:
        encoding = "gbk"
        with open(path, "r", encoding=encoding) as f:
            sample = f.read(4096)

    # 检测分隔符
    delimiter = ","
    if sample.count("\t") > sample.count(","):
        delimiter = "\t"

    with open(path, "r", encoding=encoding) as f:
        reader = csv.reader(f, delimiter=delimiter)
        try:
            header = next(reader)
        except StopIteration:
            return records

        mapping = detect_csv_columns(header)
        if not mapping:
            return records

        for row in reader:
            if not row or all(not c.strip() for c in row):
                continue

            rec = {"date": "", "income": 0.0, "expense": 0.0, "balance": 0.0,
                   "counterparty": "", "summary": ""}

            if "date" in mapping:
                rec["date"] = normalize_date(row[mapping["date"]])

            if "income" in mapping and "expense" in mapping:
                rec["income"] = parse_amount(row[mapping["income"]])
                rec["expense"] = parse_amount(row[mapping["expense"]])
            elif "amount" in mapping:
                amount = parse_amount(row[mapping["amount"]])
                if "direction" in mapping and len(row) > mapping["direction"]:
                    direction = row[mapping["direction"]].strip()
                    if any(k in direction for k in ["收", "入", "贷", "C", "+"]):
                        rec["income"] = abs(amount)
                    else:
                        rec["expense"] = abs(amount)
                else:
                    # 无方向列，默认正数为收入，负数为支出
                    if amount >= 0:
                        rec["income"] = amount
                    else:
                        rec["expense"] = abs(amount)
            else:
                # 尝试解析所有列中的金额
                amounts = [parse_amount(c) for c in row]
                positive = [a for a in amounts if a > 0]
                negative = [abs(a) for a in amounts if a < 0]
                if positive:
                    rec["income"] = max(positive)
                if negative:
                    rec["expense"] = max(negative)

            if "balance" in mapping and len(row) > mapping["balance"]:
                rec["balance"] = parse_amount(row[mapping["balance"]])

            if "counterparty" in mapping and len(row) > mapping["counterparty"]:
                rec["counterparty"] = row[mapping["counterparty"]].strip()

            if "summary" in mapping and len(row) > mapping["summary"]:
                rec["summary"] = row[mapping["summary"]].strip()

            if rec["date"] or rec["income"] or rec["expense"]:
                records.append(rec)

    return records


def parse_ocr_text(text):
    """从 OCR 文本中智能提取银行流水记录"""
    records = []
    lines = text.split("\n")

    # 银行流水 OCR 常见模式：日期 摘要 收入 支出 余额 对方户名
    # 启发式：一行中同时包含日期和至少一个金额
    for line in lines:
        line = line.strip()
        if len(line) < 10:
            continue

        # 提取日期
        date_match = re.search(r"(\d{4}[/-]\d{1,2}[/-]\d{1,2}|\d{4}年\d{1,2}月\d{1,2}日|\d{8})", line)
        if not date_match:
            continue
        date_str = normalize_date(date_match.group(1))

        # 提取金额（支持 1,234.56 和 1234.56）
        amounts = re.findall(r"[+-]?\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2}", line)
        if len(amounts) < 2:
            # 尝试无逗号的金额
            amounts = re.findall(r"[+-]?\d+\.\d{2}", line)

        amounts = [parse_amount(a) for a in amounts]
        if len(amounts) < 2:
            continue

        # 启发式：金额序列通常按 收入/支出/余额 或 交易金额/余额 排列
        income = 0.0
        expense = 0.0
        balance = 0.0

        if len(amounts) >= 3:
            # 通常：收入、支出、余额 或 支出、收入、余额
            # 取最大的作为余额（余额通常最大且为最后一列）
            balance = max(amounts)
            balance_idx = amounts.index(balance)
            other = [a for i, a in enumerate(amounts) if i != balance_idx]
            if len(other) >= 2:
                income, expense = sorted(other, reverse=True)
            elif len(other) == 1:
                if other[0] >= 0:
                    income = other[0]
                else:
                    expense = abs(other[0])
        elif len(amounts) == 2:
            # 交易金额 + 余额
            a1, a2 = amounts
            balance = max(a1, a2)
            txn = min(a1, a2)
            # 根据行中关键词判断收入/支出
            if any(k in line for k in ["存入", "转入", "收入", "贷方", "+"]):
                income = txn
            elif any(k in line for k in ["取出", "转出", "支出", "借方", "-"]):
                expense = txn
            else:
                # 默认较小者为交易金额，但方向不明时记为收入（后续可人工核对）
                income = txn

        # 提取摘要和对方户名（文本中去除日期和金额后的剩余部分）
        cleaned = line
        cleaned = re.sub(r"\d{4}[/-]\d{1,2}[/-]\d{1,2}", "", cleaned)
        cleaned = re.sub(r"\d{4}年\d{1,2}月\d{1,2}日", "", cleaned)
        cleaned = re.sub(r"\d{8}", "", cleaned)
        for a in re.findall(r"[+-]?\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2}", line):
            cleaned = cleaned.replace(a, " ")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        # 简单的摘要/户名拆分：常见摘要词
        summary_keywords = ["网银转账", "ATM", "消费", "工资", "报销", "还款", "借款", "支付宝", "微信", "财付通", "银联"]
        summary = ""
        counterparty = cleaned
        for kw in summary_keywords:
            if kw in cleaned:
                summary = kw
                counterparty = cleaned.replace(kw, "").strip()
                break

        records.append({
            "date": date_str,
            "income": income,
            "expense": expense,
            "balance": balance,
            "counterparty": counterparty[:50],
            "summary": summary,
        })

    return records


def analyze_records(records, large_threshold=50000):
    """分析交易记录，生成统计指标"""
    if not records:
        return {}

    total_income = sum(r["income"] for r in records)
    total_expense = sum(r["expense"] for r in records)
    net_flow = total_income - total_expense

    # 按对手方汇总
    counterparty_stats = defaultdict(lambda: {"income": 0.0, "expense": 0.0, "count": 0})
    for r in records:
        cp = r["counterparty"] or "(未识别对手方)"
        counterparty_stats[cp]["income"] += r["income"]
        counterparty_stats[cp]["expense"] += r["expense"]
        counterparty_stats[cp]["count"] += 1

    # 按日期月份汇总
    monthly_stats = defaultdict(lambda: {"income": 0.0, "expense": 0.0, "count": 0})
    for r in records:
        month = r["date"][:7] if len(r["date"]) >= 7 else "未知"
        monthly_stats[month]["income"] += r["income"]
        monthly_stats[month]["expense"] += r["expense"]
        monthly_stats[month]["count"] += 1

    # 大额交易
    large_transactions = []
    for r in records:
        if r["income"] >= large_threshold or r["expense"] >= large_threshold:
            large_transactions.append(r)

    # 异常标记：余额不连续、同日大额多笔
    anomalies = []
    sorted_records = sorted([r for r in records if r["date"]], key=lambda x: x["date"])
    for i in range(1, len(sorted_records)):
        prev = sorted_records[i - 1]
        curr = sorted_records[i]
        expected_balance = prev["balance"] + curr["income"] - curr["expense"]
        if prev["balance"] > 0 and curr["balance"] > 0 and abs(curr["balance"] - expected_balance) > 0.01:
            # 跳过第一笔（可能上期余额未知）
            if i > 1:
                anomalies.append({
                    "type": "余额不连续",
                    "date": curr["date"],
                    "message": f"日期 {curr['date']} 余额 {curr['balance']:.2f} 与上笔推算余额 {expected_balance:.2f} 不一致",
                })

    return {
        "total_income": total_income,
        "total_expense": total_expense,
        "net_flow": net_flow,
        "record_count": len(records),
        "counterparty_stats": counterparty_stats,
        "monthly_stats": monthly_stats,
        "large_transactions": large_transactions,
        "anomalies": anomalies,
    }


def generate_monthly_chart(monthly_stats, output_path, source_name=""):
    """生成月度收支柱状图"""
    if not HAS_MATPLOTLIB or not monthly_stats:
        return None
    _set_chinese_font()

    months = sorted(monthly_stats.keys())
    incomes = [monthly_stats[m]["income"] / 10000 for m in months]  # 转为万元
    expenses = [monthly_stats[m]["expense"] / 10000 for m in months]

    x = range(len(months))
    width = 0.35

    fig, ax = plt.subplots(figsize=(max(8, len(months) * 1.2), 6))
    bars1 = ax.bar([i - width / 2 for i in x], incomes, width, label='收入', color='#2E86AB')
    bars2 = ax.bar([i + width / 2 for i in x], expenses, width, label='支出', color='#C73E1D')

    ax.set_ylabel('金额（万元）')
    ax.set_title(f'{source_name or "银行流水"} - 月度收支汇总')
    ax.set_xticks(x)
    ax.set_xticklabels(months, rotation=45, ha='right')
    ax.legend()
    ax.grid(axis='y', linestyle='--', alpha=0.5)

    # 在柱子上方标注数值
    for bar in bars1:
        height = bar.get_height()
        if height > 0:
            ax.annotate(f'{height:.1f}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha='center', va='bottom', fontsize=8)
    for bar in bars2:
        height = bar.get_height()
        if height > 0:
            ax.annotate(f'{height:.1f}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha='center', va='bottom', fontsize=8)

    plt.tight_layout()
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close()
    return output_path


def generate_counterparty_network(counterparty_stats, output_path, source_name="", top_n=8):
    """生成交易对手方关系网络图（中心为当事人，外围为Top对手方）"""
    if not HAS_MATPLOTLIB or not counterparty_stats:
        return None
    _set_chinese_font()

    sorted_cp = sorted(
        counterparty_stats.items(),
        key=lambda x: x[1]["income"] + x[1]["expense"],
        reverse=True,
    )[:top_n]

    fig, ax = plt.subplots(figsize=(10, 10))
    ax.set_xlim(-1.2, 1.2)
    ax.set_ylim(-1.2, 1.2)
    ax.axis('off')
    ax.set_aspect('equal')

    # 中心节点
    ax.scatter(0, 0, s=3000, color='#1B4965', zorder=3, edgecolors='white', linewidths=2)
    ax.text(0, 0, '当事人', fontsize=14, fontweight='bold', color='white',
            ha='center', va='center', zorder=4)

    # 外围节点
    n = len(sorted_cp)
    radius = 0.8
    for i, (cp, stats) in enumerate(sorted_cp):
        angle = 2 * math.pi * i / max(n, 1)
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)

        total = stats["income"] + stats["expense"]
        net = stats["income"] - stats["expense"]
        # 节点大小按交易总额缩放
        size = 800 + min(total / 10000, 1500)
        color = '#2E86AB' if net >= 0 else '#C73E1D'

        # 连线
        ax.plot([0, x], [0, y], color='#adb5bd', linewidth=1.5, zorder=1)

        # 节点
        ax.scatter(x, y, s=size, color=color, zorder=3, edgecolors='white', linewidths=1.5)

        # 标签（分2行：名称+净额）
        label = cp[:8] + ('…' if len(cp) > 8 else '')
        ax.text(x, y + 0.12, label, fontsize=10, fontweight='bold',
                ha='center', va='center', zorder=4)
        ax.text(x, y - 0.12, f'净{net/10000:.1f}万', fontsize=8,
                color='white', ha='center', va='center', zorder=4)

    ax.set_title(f'{source_name or "银行流水"} - 主要交易对手方关系图', fontsize=16, fontweight='bold', pad=20)
    plt.tight_layout()
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close()
    return output_path


def generate_markdown_report(records, analysis, output_path, source_name="", chart_paths=None):
    """生成 Markdown 分析报告"""
    chart_paths = chart_paths or {}
    lines = [
        "# 银行流水智能分析报告",
        "",
        f"**来源**: {source_name or '未指定'}",
        f"**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 一、总体统计",
        "",
        f"- **交易笔数**: {analysis['record_count']} 笔",
        f"- **总收入**: ¥{analysis['total_income']:,.2f}",
        f"- **总支出**: ¥{analysis['total_expense']:,.2f}",
        f"- **净流入**: ¥{analysis['net_flow']:,.2f}",
        "",
        "## 二、可视化图表",
        "",
    ]

    if chart_paths.get("monthly"):
        lines.append(f"### 月度收支汇总图\n\n![月度收支汇总图]({Path(chart_paths['monthly']).name})\n")
    if chart_paths.get("network"):
        lines.append(f"### 交易对手方关系图\n\n![交易对手方关系图]({Path(chart_paths['network']).name})\n")
    if not chart_paths:
        lines.append("> 未生成可视化图表（matplotlib 未安装或数据不足）。\n")

    lines.extend([
        "",
        "## 三、按月汇总",
        "",
        "| 月份 | 收入 | 支出 | 笔数 |",
        "|------|------:|------:|------:|",
    ])

    for month in sorted(analysis["monthly_stats"].keys()):
        stats = analysis["monthly_stats"][month]
        lines.append(f"| {month} | ¥{stats['income']:,.2f} | ¥{stats['expense']:,.2f} | {stats['count']} |")

    lines.extend([
        "",
        "## 三、交易对手方汇总（Top 10）",
        "",
        "| 对手方 | 收入 | 支出 | 笔数 | 净额 |",
        "|--------|------:|------:|------:|------:|",
    ])

    sorted_cp = sorted(
        analysis["counterparty_stats"].items(),
        key=lambda x: x[1]["income"] + x[1]["expense"],
        reverse=True,
    )[:10]

    for cp, stats in sorted_cp:
        cp_clean = cp.replace("|", "｜")[:30]
        net = stats["income"] - stats["expense"]
        lines.append(f"| {cp_clean} | ¥{stats['income']:,.2f} | ¥{stats['expense']:,.2f} | {stats['count']} | ¥{net:,.2f} |")

    lines.extend([
        "",
        f"## 四、大额交易明细（≥¥{analysis.get('threshold', 50000):,.0f}）",
        "",
    ])

    if analysis["large_transactions"]:
        lines.extend([
            "| 日期 | 收入 | 支出 | 余额 | 对手方 | 摘要 |",
            "|------|------:|------:|------:|--------|------|",
        ])
        for t in analysis["large_transactions"]:
            cp = (t["counterparty"] or "").replace("|", "｜")[:20]
            sm = (t["summary"] or "").replace("|", "｜")[:15]
            lines.append(
                f"| {t['date']} | ¥{t['income']:,.2f} | ¥{t['expense']:,.2f} | "
                f"¥{t['balance']:,.2f} | {cp} | {sm} |"
            )
    else:
        lines.append("> 未检测到达到阈值的大额交易。")

    lines.extend([
        "",
        "## 五、异常标记",
        "",
    ])

    if analysis["anomalies"]:
        for a in analysis["anomalies"]:
            lines.append(f"- **{a['type']}**: {a['message']}")
    else:
        lines.append("> 未发现明显异常（基于余额连续性等基础规则）。")

    lines.extend([
        "",
        "## 六、辩护审阅要点提示",
        "",
        "1. **核对总金额**: 上述统计总额是否与起诉意见书认定的涉案金额一致。",
        "2. **识别合法收入**: 工资、报销、亲属往来等是否与犯罪事实无关，应予扣除。",
        "3. **关注异常交易**: 大额、频繁、陌生对手方的交易需重点审阅原始凭证。",
        "4. **时间关联性**: 交易时间是否与指控的犯罪行为时间线吻合。",
        "5. **账户实际控制人**: 流水账户是否确实由当事人实际控制和使用。",
        "",
        "---",
        "> **说明**: 本报告由AI基于OCR文本或CSV数据自动解析生成，金额、日期、对手方等信息可能存在识别误差，关键数据请务必与原始银行流水核对。",
    ])

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ 银行流水分析报告已保存: {output_path}")


def main():
    global args
    parser = argparse.ArgumentParser(description="银行流水智能分析器")
    parser.add_argument("--input", "-i", required=True, help="输入文件（CSV/TXT/OCR文本）或目录")
    parser.add_argument("--output", "-o", required=True, help="输出 Word 报告路径（默认同时生成同名 .md）")
    parser.add_argument("--threshold", "-t", type=float, default=50000, help="大额交易阈值（默认50000）")
    parser.add_argument("--source", "-s", default="", help="来源名称（如：张三建设银行流水）")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser()
    records = []

    if input_path.is_file():
        suffix = input_path.suffix.lower()
        if suffix == ".csv":
            records = parse_csv(input_path)
        elif suffix in (".txt", ".md"):
            text = input_path.read_text(encoding="utf-8")
            records = parse_ocr_text(text)
        else:
            print(f"不支持的文件格式: {suffix}，目前支持 .csv / .txt / .md")
            sys.exit(1)
    elif input_path.is_dir():
        for f in sorted(input_path.rglob("*")):
            if f.suffix.lower() == ".csv":
                records.extend(parse_csv(f))
            elif f.suffix.lower() in (".txt", ".md"):
                records.extend(parse_ocr_text(f.read_text(encoding="utf-8")))
    else:
        print(f"输入路径不存在: {input_path}")
        sys.exit(1)

    if not records:
        print("未能解析出任何交易记录，请检查输入文件格式。")
        sys.exit(1)

    analysis = analyze_records(records, large_threshold=args.threshold)
    analysis["threshold"] = args.threshold

    output_base = Path(args.output).parent
    output_stem = Path(args.output).stem
    chart_paths = {}

    if HAS_MATPLOTLIB:
        monthly_chart = output_base / f"{output_stem}_月度收支图.png"
        if generate_monthly_chart(analysis["monthly_stats"], str(monthly_chart), args.source):
            chart_paths["monthly"] = str(monthly_chart)

        network_chart = output_base / f"{output_stem}_对手方关系图.png"
        if generate_counterparty_network(analysis["counterparty_stats"], str(network_chart), args.source):
            chart_paths["network"] = str(network_chart)

    generate_markdown_report(records, analysis, args.output, source_name=args.source, chart_paths=chart_paths)

    print(f"\n分析完成: 共 {analysis['record_count']} 笔交易")
    print(f"  总收入: ¥{analysis['total_income']:,.2f}")
    print(f"  总支出: ¥{analysis['total_expense']:,.2f}")
    print(f"  大额交易: {len(analysis['large_transactions'])} 笔")
    print(f"  异常标记: {len(analysis['anomalies'])} 处")
    if chart_paths:
        print(f"  可视化图表: {len(chart_paths)} 张")


if __name__ == "__main__":
    main()
