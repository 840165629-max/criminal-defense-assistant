#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通话记录/微信聊天记录分析器
支持从手机取证导出的 CSV/Excel/TXT 中解析聊天记录，
提取与案件关键词相关的对话上下文，标记时间/地点矛盾。
输出：Markdown 报告 + Word 报告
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

try:
    import openpyxl

    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# --- 解析部分 ---


def _normalize_datetime(dt_str):
    """标准化各种日期时间格式"""
    dt_str = str(dt_str).strip()
    patterns = [
        (r"(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2}):(\d{2})", "%Y-%m-%d %H:%M:%S"),
        (r"(\d{4})/(\d{2})/(\d{2})\s+(\d{2}):(\d{2}):(\d{2})", "%Y/%m/%d %H:%M:%S"),
        (r"(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})", "%Y-%m-%d %H:%M"),
        (r"(\d{4})/(\d{2})/(\d{2})\s+(\d{2}):(\d{2})", "%Y/%m/%d %H:%M"),
        (r"(\d{4})年(\d{2})月(\d{2})日\s+(\d{2}):(\d{2})", "%Y年%m月%d日 %H:%M"),
    ]
    for pattern, fmt in patterns:
        m = re.match(pattern, dt_str)
        if m:
            try:
                return datetime.strptime(dt_str[: len(m.group(0))], fmt)
            except ValueError:
                continue
    return None


def _detect_columns(header):
    """自动识别聊天数据列名"""
    mapping = {}
    h_lower = [str(h).strip().lower().replace("\ufeff", "") for h in header]

    # 时间列
    time_keywords = [
        "时间",
        "日期",
        "发送时间",
        "接收时间",
        "msgtime",
        "time",
        "date",
        "发送日期",
    ]
    for idx, h in enumerate(h_lower):
        if any(k in h for k in time_keywords):
            mapping["time"] = idx
            break

    # 发送方
    sender_keywords = [
        "发送人",
        "发送方",
        "本方",
        "本方号码",
        "sender",
        "from",
        "发信人",
        "发送账号",
        "发送者",
    ]
    for idx, h in enumerate(h_lower):
        if any(k in h for k in sender_keywords):
            mapping["sender"] = idx
            break

    # 接收方
    receiver_keywords = [
        "接收人",
        "接收方",
        "对方",
        "对方号码",
        "receiver",
        "to",
        "收信人",
        "接收账号",
        "接收者",
    ]
    for idx, h in enumerate(h_lower):
        if any(k in h for k in receiver_keywords):
            mapping["receiver"] = idx
            break

    # 内容
    content_keywords = [
        "内容",
        "消息内容",
        "短信内容",
        "聊天内容",
        "content",
        "消息",
        "文本",
        "body",
    ]
    for idx, h in enumerate(h_lower):
        if any(k in h for k in content_keywords):
            mapping["content"] = idx
            break

    # 类型
    type_keywords = ["类型", "消息类型", "msgtype", "type", "消息种类"]
    for idx, h in enumerate(h_lower):
        if any(k in h for k in type_keywords):
            mapping["msg_type"] = idx
            break

    return mapping


def parse_csv(file_path):
    """解析 CSV/TSV 格式的聊天记录"""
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

    delimiter = ","
    if sample.count("\t") > sample.count(","):
        delimiter = "\t"

    with open(path, "r", encoding=encoding) as f:
        reader = csv.reader(f, delimiter=delimiter)
        try:
            header = next(reader)
        except StopIteration:
            return records

        mapping = _detect_columns(header)
        if not mapping:
            return records

        for row in reader:
            if not row or all(not c.strip() for c in row):
                continue
            rec = {
                "time": None,
                "sender": "",
                "receiver": "",
                "content": "",
                "msg_type": "文本",
            }
            if "time" in mapping and len(row) > mapping["time"]:
                rec["time"] = _normalize_datetime(row[mapping["time"]])
            if "sender" in mapping and len(row) > mapping["sender"]:
                rec["sender"] = row[mapping["sender"]].strip()
            if "receiver" in mapping and len(row) > mapping["receiver"]:
                rec["receiver"] = row[mapping["receiver"]].strip()
            if "content" in mapping and len(row) > mapping["content"]:
                rec["content"] = row[mapping["content"]].strip()
            if "msg_type" in mapping and len(row) > mapping["msg_type"]:
                rec["msg_type"] = row[mapping["msg_type"]].strip()
            if rec["time"] or rec["content"]:
                records.append(rec)
    return records


def parse_excel(file_path):
    """解析 Excel 格式的聊天记录"""
    records = []
    if not HAS_OPENPYXL:
        print("警告: 未安装 openpyxl，无法解析 Excel 文件")
        return records
    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return records
    header = [str(h) if h is not None else "" for h in rows[0]]
    mapping = _detect_columns(header)
    for row in rows[1:]:
        if not row or all(
            not (c is not None and str(c).strip()) for c in row
        ):
            continue
        rec = {
            "time": None,
            "sender": "",
            "receiver": "",
            "content": "",
            "msg_type": "文本",
        }
        if "time" in mapping and len(row) > mapping["time"]:
            rec["time"] = _normalize_datetime(row[mapping["time"]])
        if "sender" in mapping and len(row) > mapping["sender"]:
            rec["sender"] = str(row[mapping["sender"]]).strip()
        if "receiver" in mapping and len(row) > mapping["receiver"]:
            rec["receiver"] = str(row[mapping["receiver"]]).strip()
        if "content" in mapping and len(row) > mapping["content"]:
            rec["content"] = str(row[mapping["content"]]).strip()
        if "msg_type" in mapping and len(row) > mapping["msg_type"]:
            rec["msg_type"] = str(row[mapping["msg_type"]]).strip()
        if rec["time"] or rec["content"]:
            records.append(rec)
    return records


def parse_txt(file_path):
    """
    解析 TXT 格式的聊天记录（常见微信导出格式）
    支持格式：
    2024-01-05 14:30 张三: 消息内容
    2024/01/05 14:30 李四(12345678901): 你好
    [2024-01-05 14:30:00] 张三: 消息内容
    """
    records = []
    text = Path(file_path).read_text(encoding="utf-8")
    lines = text.splitlines()

    # 模式1: 2024-01-05 14:30 发送人: 内容
    pattern1 = re.compile(
        r"^(\d{4}[/-]\d{2}[/-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?)\s+"
        r"([^:\n]{1,30}?)\s*:\s*(.*)$"
    )
    # 模式2: [2024-01-05 14:30:00] 发送人: 内容
    pattern2 = re.compile(
        r"^\[(\d{4}[/-]\d{2}[/-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?)\]\s+"
        r"([^:\n]{1,30}?)\s*:\s*(.*)$"
    )

    for line in lines:
        line = line.strip()
        if not line:
            continue
        m = pattern1.match(line) or pattern2.match(line)
        if m:
            dt_str, sender, content = m.groups()
            dt = _normalize_datetime(dt_str)
            records.append(
                {
                    "time": dt,
                    "sender": sender.strip(),
                    "receiver": "",
                    "content": content.strip(),
                    "msg_type": "文本",
                }
            )
    return records


def parse_chat_records(file_path):
    """根据文件后缀自动选择解析器"""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv"):
        return parse_csv(path)
    elif suffix in (".xlsx", ".xls") and HAS_OPENPYXL:
        return parse_excel(path)
    elif suffix in (".txt", ".md"):
        return parse_txt(path)
    else:
        # 尝试按 CSV 解析
        return parse_csv(path)


# --- 分析部分 ---


def filter_by_keywords(records, keywords):
    """根据关键词过滤记录（不区分大小写）"""
    if not keywords:
        return records
    keywords = [k.lower() for k in keywords]
    results = []
    for rec in records:
        content = rec.get("content", "").lower()
        if any(k in content for k in keywords):
            results.append(rec)
    return results


def extract_context(records, keywords, context_size=3):
    """
    提取包含关键词的对话上下文
    返回: list of {"center_index": int, "messages": list[dict]}
    """
    if not keywords:
        return []
    keywords = [k.lower() for k in keywords]
    matched = []
    for i, rec in enumerate(records):
        content = rec.get("content", "").lower()
        if any(k in content for k in keywords):
            start = max(0, i - context_size)
            end = min(len(records), i + context_size + 1)
            matched.append(
                {"center_index": i, "messages": records[start:end]}
            )
    return matched


def _extract_locations(text):
    """从文本中提取可能的地点"""
    patterns = [
        r"在([^\n，,。！!？?]{2,20})(?:附近|旁边|里面|外面|上班|见面|等|的)?",
        r"到([^\n，,。！!？?]{2,20})(?:去|来|了|见面|等|的)?",
        r"去([^\n，,。！!？?]{2,20})(?:了|上班|见面|等|的)?",
        r"位于([^\n，,。！!？?]{2,20})(?:附近|旁边|等|的)?",
        r"从([^\n，,。！!？?]{2,20})(?:出来|离开|出发|等|的)?",
    ]
    locations = []
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            loc = m.group(1).strip()
            # 简单过滤：排除纯数字、过短、常见非地点词
            if (
                len(loc) >= 2
                and not loc.isdigit()
                and not any(c.isdigit() for c in loc)
            ):
                locations.append(loc)
    return list(dict.fromkeys(locations))  # 去重保持顺序


def detect_location_contradictions(records, stated_locations):
    """
    检测聊天记录地点与供述地点的矛盾
    stated_locations: list of str，如 ["公安局办案中心", "看守所"]
    返回: list of dict
    """
    issues = []
    if not stated_locations:
        return issues
    stated_locations = [s.lower() for s in stated_locations]
    for rec in records:
        locs = _extract_locations(rec.get("content", ""))
        for loc in locs:
            loc_lower = loc.lower()
            # 如果提取到的地点不在供述地点列表中，标记为潜在矛盾
            if not any(
                stated in loc_lower or loc_lower in stated
                for stated in stated_locations
            ):
                issues.append(
                    {
                        "time": rec.get("time"),
                        "sender": rec.get("sender"),
                        "content": rec.get("content"),
                        "extracted_location": loc,
                        "stated_locations": stated_locations,
                        "type": "地点矛盾",
                    }
                )
    return issues


def detect_time_contradictions(records, stated_periods):
    """
    检测聊天记录时间与供述时间段的矛盾
    stated_periods: list of dict，
        如 [{"start": datetime, "end": datetime, "description": "讯问时间"}]
    返回: list of dict
    """
    issues = []
    if not stated_periods:
        return issues
    for rec in records:
        rec_time = rec.get("time")
        if not rec_time:
            continue
        for period in stated_periods:
            start = period.get("start")
            end = period.get("end")
            desc = period.get("description", "")
            if start and end and start <= rec_time <= end:
                issues.append(
                    {
                        "time": rec_time,
                        "sender": rec.get("sender"),
                        "content": rec.get("content"),
                        "period_description": desc,
                        "type": "时间矛盾",
                    }
                )
    return issues


def generate_statistics(records):
    """生成统计信息"""
    total = len(records)
    sender_counts = defaultdict(int)
    daily_counts = defaultdict(int)
    for rec in records:
        sender_counts[rec.get("sender", "未知")] += 1
        if rec.get("time"):
            daily_counts[rec["time"].strftime("%Y-%m-%d")] += 1
    return {
        "total": total,
        "sender_counts": dict(sender_counts),
        "daily_counts": dict(daily_counts),
    }


# --- 报告生成 ---


def _format_time(dt):
    if not dt:
        return "未知"
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def generate_markdown_report(
    records, keywords, contexts, loc_issues, time_issues, stats, output_path,
):
    lines = [
        "# 通话/聊天记录分析报告",
        "",
        f"**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**关键词**: {', '.join(keywords) if keywords else '无'}",
        f"**记录总数**: {stats['total']} 条",
        "",
        "## 一、总体统计",
        "",
        f"- **总消息数**: {stats['total']} 条",
    ]

    if stats.get("sender_counts"):
        lines.append("- **发送方分布**: ")
        for sender, count in sorted(
            stats["sender_counts"].items(), key=lambda x: -x[1]
        )[:5]:
            lines.append(f"  - {sender}: {count} 条")

    if stats.get("daily_counts"):
        lines.append("- **按日分布（Top 5）**: ")
        for day, count in sorted(
            stats["daily_counts"].items(), key=lambda x: -x[1]
        )[:5]:
            lines.append(f"  - {day}: {count} 条")

    lines.extend(["", "## 二、关键词相关对话上下文", ""])
    if contexts:
        for idx, ctx in enumerate(contexts, 1):
            center = ctx["center_index"]
            msgs = ctx["messages"]
            lines.append(f"### 片段 {idx}（中心第 {center+1} 条）")
            lines.append("")
            lines.append("| 时间 | 发送方 | 内容 |")
            lines.append("|------|--------|------|")
            for m in msgs:
                t = _format_time(m.get("time"))
                s = m.get("sender", "") or "未知"
                c = m.get("content", "").replace("|", "｜")[:100]
                lines.append(f"| {t} | {s} | {c} |")
            lines.append("")
    else:
        lines.append("> 未找到包含关键词的对话内容。")
        lines.append("")

    lines.extend(["", "## 三、矛盾与风险提示", ""])
    if loc_issues:
        lines.append("### 地点矛盾")
        for issue in loc_issues[:20]:
            t = _format_time(issue.get("time"))
            lines.append(
                f"- **{t}** {issue.get('sender', '')}: 提到地点「{issue['extracted_location']}」，"
                f"与供述地点 {issue['stated_locations']} 不一致"
            )
        lines.append("")
    if time_issues:
        lines.append("### 时间矛盾")
        for issue in time_issues[:20]:
            t = _format_time(issue.get("time"))
            lines.append(
                f"- **{t}** {issue.get('sender', '')}: "
                f"「{issue.get('content', '')[:50]}」"
                f"发生在 {issue.get('period_description', '指定时间段')} 内"
            )
        lines.append("")
    if not loc_issues and not time_issues:
        lines.append("> 未发现明显的地点或时间矛盾。")
        lines.append("")

    lines.extend(
        [
            "",
            "## 四、辩护审阅要点提示",
            "",
            "1. **上下文完整性**：AI 提取的上下文可能遗漏关键信息，务必回溯原始聊天记录。",
            "2. **身份核实**：确认聊天双方身份是否与案件当事人一致。",
            "3. **时间线核对**：聊天记录时间与供述、银行流水、监控时间是否存在冲突。",
            "4. **地点矛盾价值**：如果聊天记录显示当事人当时不在犯罪现场，可能构成不在场证明。",
            "5. **证据来源合法性**：确保聊天记录取证程序合法，原始载体封存完整。",
            "",
            "---",
            "> **说明**: 本报告由AI基于取证数据自动解析生成，仅供参考，关键信息请务必与原始卷宗核对。",
        ]
    )

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 聊天记录分析报告已保存: {output_path}")
    return content




def main():
    parser = argparse.ArgumentParser(
        description="通话记录/微信聊天记录分析器"
    )
    parser.add_argument(
        "--input", "-i", required=True,
        help="输入文件或目录（CSV/Excel/TXT）"
    )
    parser.add_argument(
        "--output", "-o", required=True,
        help="输出 Word 报告路径"
    )
    parser.add_argument(
        "--keywords", "-k", default="",
        help="关键词，多个用逗号分隔"
    )
    parser.add_argument(
        "--stated-locations", default="",
        help="供述地点，多个用逗号分隔"
    )
    parser.add_argument(
        "--context-size", type=int, default=3,
        help="关键词上下文条数（默认3）"
    )
    parser.add_argument(
        "--include-cover-toc", action="store_true",
        help="是否包含封面目录"
    )
    args = parser.parse_args()

    input_path = Path(args.input).expanduser()
    records = []

    if input_path.is_file():
        records = parse_chat_records(input_path)
    elif input_path.is_dir():
        for f in sorted(input_path.rglob("*")):
            if f.suffix.lower() in (
                ".csv",
                ".tsv",
                ".xlsx",
                ".xls",
                ".txt",
                ".md",
            ):
                records.extend(parse_chat_records(f))
    else:
        print(f"输入路径不存在: {input_path}")
        sys.exit(1)

    if not records:
        print("未能解析出任何聊天记录，请检查输入文件格式。")
        sys.exit(1)

    # 按时间排序
    records = sorted(records, key=lambda x: x.get("time") or datetime.min)

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    contexts = extract_context(records, keywords, context_size=args.context_size)

    stated_locations = [
        s.strip() for s in args.stated_locations.split(",") if s.strip()
    ]
    loc_issues = detect_location_contradictions(records, stated_locations)

    # 暂不通过命令行接收时间段
    time_issues = []

    stats = generate_statistics(records)

    md_output = Path(args.output).with_suffix(".md")
    md_content = generate_markdown_report(
        records, keywords, contexts, loc_issues, time_issues, stats, str(md_output)
    )
    save_word_report(
        md_content, args.output, include_cover_toc=args.include_cover_toc
    )

    print(f"\n分析完成: 共 {stats['total']} 条消息")
    print(f"  关键词匹配片段: {len(contexts)} 个")
    print(f"  地点矛盾: {len(loc_issues)} 条")


if __name__ == "__main__":
    main()
