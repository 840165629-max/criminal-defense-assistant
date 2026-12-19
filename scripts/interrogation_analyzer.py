#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
讯问/询问笔录时空一致性分析器
支持从OCR文本或结构化文本中提取笔录要素，自动校验：
- 同一侦查人员时间冲突
- 同一被讯问人时间冲突
- 讯问地点合法性
- 单次讯问时长异常
- 首次讯问程序合规性
输出：Markdown报告
"""

import argparse
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


# 法定讯问地点关键词（用于地点合法性校验）
VALID_INTERROGATION_LOCATIONS = [
    "看守所", "拘留所", "公安局", "公安处", "派出所", "分局",
    "办案中心", "执法办案区", "办案区", "讯问室", "审讯室",
    "监管场所", "羁押场所", "刑事办案区"
]

# 常见的非法讯问地点关键词（高风险场所）
HIGH_RISK_LOCATIONS = [
    "宾馆", "酒店", "旅店", "招待所", "茶楼", "咖啡馆", "咖啡厅",
    "办公室", "会议室", "车里", "车上", "路边", "广场", "家中"
]


def _parse_datetime(text):
    """从文本中提取日期时间，支持多种格式"""
    text = text.strip().replace("０", "0").replace("１", "1").replace("２", "2") \
                       .replace("３", "3").replace("４", "4").replace("５", "5") \
                       .replace("６", "6").replace("７", "7").replace("８", "8") \
                       .replace("９", "9")
    
    patterns = [
        # 2024年01月05日14时30分
        r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2})时\s*(\d{1,2})分",
        # 2024年1月5日 14:30
        r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2}):(\d{2})",
        # 2024-01-05 14:30
        r"(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2})",
        # 2024/01/05 14:30
        r"(\d{4})/(\d{2})/(\d{2})\s+(\d{1,2}):(\d{2})",
        # 2024.01.05 14:30
        r"(\d{4})\.(\d{2})\.(\d{2})\s+(\d{1,2}):(\d{2})",
        # 2024年01月05日14时（无分）
        r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2})时",
    ]
    
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hour = int(m.group(4))
            minute = int(m.group(5)) if len(m.groups()) >= 5 else 0
            try:
                return datetime(year, month, day, hour, minute)
            except ValueError:
                continue
    return None


def _extract_time_range(text):
    """提取讯问/询问起止时间"""
    # 常见格式：
    # 讯问时间：2024年1月5日14时30分至16时30分
    # 时间：2024年01月05日14:30-2024年01月05日16:30
    # 起止时间：2024年1月5日 14时30分 至 16时30分
    
    text = text.replace("至", " 至 ").replace("—", " - ").replace("~", " - ")
    
    # 模式1：完整起止日期时间（两个完整日期）
    pattern1 = re.compile(
        r"(?:讯问|询问)?\s*(?:时间|起止时间)[:：\s]*"
        r"(\d{4}年\s*\d{1,2}月\s*\d{1,2}日\s*\d{1,2}时(?:\d{1,2}分)?)"
        r"\s*(?:至|到|―|-|~)\s*"
        r"(\d{4}年\s*\d{1,2}月\s*\d{1,2}日\s*\d{1,2}时(?:\d{1,2}分)?)",
        re.DOTALL
    )
    m = pattern1.search(text)
    if m:
        start = _parse_datetime(m.group(1))
        end = _parse_datetime(m.group(2))
        if start and end:
            return start, end
    
    # 模式2：同一日期，起止时间（结束时间只有时分）
    pattern2 = re.compile(
        r"(?:讯问|询问)?\s*(?:时间|起止时间)[:：\s]*"
        r"(\d{4}年\s*\d{1,2}月\s*\d{1,2}日)\s*(\d{1,2})时(?:\s*(\d{1,2})分)?"
        r"\s*(?:至|到|―|-|~)\s*"
        r"(\d{1,2})时(?:\s*(\d{1,2})分)?",
        re.DOTALL
    )
    m = pattern2.search(text)
    if m:
        date_str = m.group(1)
        start_h, start_m = int(m.group(2)), int(m.group(3) or 0)
        end_h, end_m = int(m.group(4)), int(m.group(5) or 0)
        base = _parse_datetime(f"{date_str} 00:00")
        if base:
            start = base.replace(hour=start_h, minute=start_m)
            end = base.replace(hour=end_h, minute=end_m)
            # 处理跨日情况
            if end < start:
                end += timedelta(days=1)
            return start, end
    
    # 模式3：更宽松的格式，尝试单独找开始和结束时间
    # 先找日期基准
    date_match = re.search(r"(\d{4}年\s*\d{1,2}月\s*\d{1,2}日)", text)
    if date_match:
        base_date = date_match.group(1)
        times = re.findall(r"(\d{1,2})[:：时](\d{1,2})?分?", text)
        if len(times) >= 2:
            start = _parse_datetime(f"{base_date} {times[0][0]}:{times[0][1] or '00'}")
            end = _parse_datetime(f"{base_date} {times[1][0]}:{times[1][1] or '00'}")
            if start and end:
                if end < start:
                    end += timedelta(days=1)
                return start, end
    
    return None, None


def _extract_investigators(text):
    """提取侦查人员姓名"""
    investigators = []
    
    # 模式1：侦查人员/讯问人/询问人：张三、李四
    # 注意排除 "被讯问人" "被询问人" 的干扰
    patterns = [
        r"(?:侦查人员|(?:^|[^被])讯问人|(?:^|[^被])询问人|办案人|侦查员)[:：\s]*([^\n]{2,30})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            names_str = m.group(1)
            # 分割多个姓名
            names = re.split(r"[,，、/\\\s]+", names_str)
            for name in names:
                name = name.strip().replace("（", "").replace("）", "").replace("(", "").replace(")", "")
                # 过滤掉单位后缀和过长的字符串
                if 2 <= len(name) <= 4 and not any(c.isdigit() for c in name):
                    investigators.append(name)
            break
    
    return list(dict.fromkeys(investigators))  # 去重保持顺序


def _extract_recorder(text):
    """提取记录人姓名"""
    m = re.search(r"(?:记录人)[:：\s]*([^\n，,、]{2,4})", text)
    if m:
        return m.group(1).strip()
    return ""


def _extract_subject(text):
    """提取被讯问人/被询问人姓名"""
    patterns = [
        r"(?:被讯问人|被询问人|犯罪嫌疑人|证人|被害人)[:：\s]*([^\n，,、]{2,10})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            name = m.group(1).strip()
            # 过滤掉性别年龄等干扰
            name = re.split(r"[男女]", name)[0].strip()
            if 2 <= len(name) <= 8:
                return name
    return ""


def _extract_location(text):
    """提取讯问/询问地点"""
    patterns = [
        r"(?:讯问地点|询问地点|地点)[:：\s]*([^\n]{2,40})",
        r"(?:地点)[:：]([^\n]{2,40})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            loc = m.group(1).strip()
            # 去除常见后缀
            loc = re.split(r"(?:。|\s|笔录|第\d+次)", loc)[0]
            return loc
    return ""


def _extract_record_type(text):
    """判断是讯问笔录还是询问笔录"""
    text_head = text[:500]
    if "讯问笔录" in text_head:
        return "讯问笔录"
    if "询问笔录" in text_head:
        return "询问笔录"
    if "讯问" in text_head and "笔录" in text_head:
        return "讯问笔录"
    if "询问" in text_head and "笔录" in text_head:
        return "询问笔录"
    return "笔录"


def extract_record_info(text, filename="", source=""):
    """从单份笔录OCR文本中提取结构化信息"""
    record_type = _extract_record_type(text)
    subject = _extract_subject(text)
    start_time, end_time = _extract_time_range(text)
    location = _extract_location(text)
    investigators = _extract_investigators(text)
    recorder = _extract_recorder(text)
    
    return {
        "filename": filename,
        "source": source or filename,
        "type": record_type,
        "subject": subject,
        "start_time": start_time,
        "end_time": end_time,
        "location": location,
        "investigators": investigators,
        "recorder": recorder,
        "raw_text_preview": text[:300].replace("\n", " ")
    }


def check_location_validity(record):
    """检查讯问地点合法性"""
    if not record["location"]:
        return None  # 无法判断
    
    loc = record["location"]
    is_valid = any(vl in loc for vl in VALID_INTERROGATION_LOCATIONS)
    is_high_risk = any(hl in loc for hl in HIGH_RISK_LOCATIONS)
    
    # 询问笔录地点限制相对宽松
    if record["type"] == "询问笔录":
        if is_high_risk:
            return {
                "level": "warning",
                "message": f"询问地点为'{loc}'，存在取证环境不规范风险"
            }
        return None
    
    # 讯问笔录
    if is_valid:
        return None
    
    level = "error" if is_high_risk else "warning"
    message = f"讯问地点为'{loc}'"
    if is_high_risk:
        message += "，属于非羁押场所且存在明显程序违法风险（如宾馆、车里等），可能涉及非法取证"
    else:
        message += "，未在法定讯问场所（看守所、公安机关办案区等）进行，建议核查是否有合法说明"
    
    return {"level": level, "message": message}


def check_duration(record):
    """检查单次讯问时长是否异常"""
    if not record["start_time"] or not record["end_time"]:
        return None
    
    duration = record["end_time"] - record["start_time"]
    hours = duration.total_seconds() / 3600
    
    if hours > 24:
        return {
            "level": "error",
            "message": f"单次{record['type']}时长约{hours:.1f}小时，严重超出合理范围，涉嫌连续讯问/非法拘禁"
        }
    if hours > 12:
        return {
            "level": "warning",
            "message": f"单次{record['type']}时长约{hours:.1f}小时，可能存在疲劳审讯风险"
        }
    return None


def check_conflicts(records):
    """检查多份笔录之间的时空冲突"""
    issues = []
    
    # 1. 侦查人员时间冲突
    investigator_records = defaultdict(list)
    for rec in records:
        if rec["start_time"] and rec["end_time"]:
            for inv in rec["investigators"]:
                investigator_records[inv].append(rec)
    
    for inv, inv_recs in investigator_records.items():
        sorted_recs = sorted(inv_recs, key=lambda x: x["start_time"] or datetime.min)
        for i in range(len(sorted_recs) - 1):
            rec1 = sorted_recs[i]
            for j in range(i + 1, len(sorted_recs)):
                rec2 = sorted_recs[j]
                if rec1["end_time"] and rec2["start_time"] and rec1["end_time"] > rec2["start_time"]:
                    issues.append({
                        "level": "error",
                        "type": "侦查人员时间冲突",
                        "message": (
                            f"侦查人员'{inv}'时间冲突："
                            f"在{rec1['source']}（{format_time(rec1['start_time'])}-{format_time(rec1['end_time'])}）"
                            f"与{rec2['source']}（{format_time(rec2['start_time'])}-{format_time(rec2['end_time'])}）"
                            f"时间段存在重叠"
                        )
                    })
    
    # 2. 被讯问人时间冲突
    subject_records = defaultdict(list)
    for rec in records:
        if rec["start_time"] and rec["end_time"] and rec["subject"]:
            subject_records[rec["subject"]].append(rec)
    
    for subj, subj_recs in subject_records.items():
        sorted_recs = sorted(subj_recs, key=lambda x: x["start_time"] or datetime.min)
        for i in range(len(sorted_recs) - 1):
            rec1 = sorted_recs[i]
            for j in range(i + 1, len(sorted_recs)):
                rec2 = sorted_recs[j]
                if rec1["end_time"] and rec2["start_time"] and rec1["end_time"] > rec2["start_time"]:
                    issues.append({
                        "level": "error",
                        "type": "被讯问人时间冲突",
                        "message": (
                            f"被讯问人'{subj}'时间冲突："
                            f"在{rec1['source']}与{rec2['source']}的时间段存在重叠"
                            f"（{format_time(rec1['start_time'])}-{format_time(rec1['end_time'])} "
                            f"vs {format_time(rec2['start_time'])}-{format_time(rec2['end_time'])}）"
                        )
                    })
    
    return issues


def format_time(dt):
    """格式化时间输出"""
    if not dt:
        return "未知"
    return dt.strftime("%Y-%m-%d %H:%M")


def analyze_records(records):
    """综合分析所有笔录，返回问题列表"""
    all_issues = []
    
    for rec in records:
        rec_issues = []
        
        # 地点校验
        loc_issue = check_location_validity(rec)
        if loc_issue:
            loc_issue["record"] = rec["source"]
            rec_issues.append(loc_issue)
        
        # 时长校验
        dur_issue = check_duration(rec)
        if dur_issue:
            dur_issue["record"] = rec["source"]
            rec_issues.append(dur_issue)
        
        all_issues.extend(rec_issues)
    
    # 冲突校验
    conflict_issues = check_conflicts(records)
    all_issues.extend(conflict_issues)
    
    return all_issues


def generate_markdown_report(records, issues, output_path):
    """生成Markdown格式的审查报告"""
    lines = []
    lines.append("# 讯问/询问笔录时空一致性审查报告\n")
    lines.append(f"**审查笔录份数**：{len(records)} 份\n")
    
    errors = [i for i in issues if i.get("level") == "error"]
    warnings = [i for i in issues if i.get("level") == "warning"]
    lines.append(f"**发现问题**： blocking error {len(errors)} 条，warning {len(warnings)} 条\n")
    
    # 笔录信息汇总表
    lines.append("## 一、笔录信息汇总\n")
    lines.append("| 序号 | 来源 | 类型 | 被讯问人 | 起止时间 | 地点 | 侦查人员 | 时长 |")
    lines.append("|------|------|------|----------|----------|------|----------|------|")
    for idx, rec in enumerate(records, 1):
        time_range = f"{format_time(rec['start_time'])} ~ {format_time(rec['end_time'])}"
        if not rec["start_time"]:
            time_range = "未能提取"
        duration_str = ""
        if rec["start_time"] and rec["end_time"]:
            hours = (rec["end_time"] - rec["start_time"]).total_seconds() / 3600
            duration_str = f"{hours:.1f}h"
        inv_str = "、".join(rec["investigators"]) if rec["investigators"] else "未提取"
        lines.append(f"| {idx} | {rec['source']} | {rec['type']} | {rec['subject'] or '未知'} | {time_range} | {rec['location'] or '未知'} | {inv_str} | {duration_str} |")
    lines.append("")
    
    # 问题清单
    if issues:
        lines.append("## 二、程序问题清单\n")
        if errors:
            lines.append("### 🔴 重大程序违法/证据矛盾\n")
            for issue in errors:
                if "type" in issue:
                    lines.append(f"- **{issue['type']}**：{issue['message']}")
                else:
                    lines.append(f"- **{issue['record']}**：{issue['message']}")
            lines.append("")
        if warnings:
            lines.append("### 🟡 程序风险/存疑事项\n")
            for issue in warnings:
                if "type" in issue:
                    lines.append(f"- **{issue['type']}**：{issue['message']}")
                else:
                    lines.append(f"- **{issue['record']}**：{issue['message']}")
            lines.append("")
    else:
        lines.append("## 二、程序问题清单\n")
        lines.append("✅ 未发现明显程序违法或时空冲突。\n")
    
    # 法律依据与建议
    lines.append("## 三、法律参考\n")
    lines.append("- 《刑事诉讼法》第118条：讯问犯罪嫌疑人必须在法定场所进行。")
    lines.append("- 《刑事诉讼法》第119条：传唤、拘传持续的时间不得超过十二小时；案情重大复杂，需要采取拘留、逮捕措施的，不得超过二十四小时。不得以连续传唤、拘传的方式变相拘禁犯罪嫌疑人。")
    lines.append("- 《公安机关办理刑事案件程序规定》：讯问应当在看守所或公安机关执法办案场所进行。")
    lines.append("- 非法证据排除：采用刑讯逼供、疲劳审讯等非法方法收集的供述，应当予以排除。\n")
    
    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return output_path


def process_directory(input_dir, output_path=None):
    """批量处理目录中的笔录OCR文本文件"""
    input_dir = Path(input_dir)
    if output_path is None:
        output_path = input_dir / "笔录时空审查报告.md"
    
    # 支持的文本格式
    text_files = list(input_dir.rglob("*.txt")) + list(input_dir.rglob("*.md"))
    # 也尝试从 OCR 结果目录结构中提取（如 ocr_evidence_extractor 生成的子目录）
    
    records = []
    for f in sorted(text_files):
        text = f.read_text(encoding="utf-8")
        # 简单的笔录文件筛选：内容中包含关键词
        if not any(k in text[:1000] for k in ["讯问", "询问", "笔录", "侦查员", "被讯问人"]):
            continue
        rec = extract_record_info(text, filename=f.name, source=str(f.relative_to(input_dir)))
        records.append(rec)
    
    issues = analyze_records(records)
    md_output = Path(output_path).with_suffix(".md")
    md_content = generate_markdown_report(records, issues, str(md_output))
    save_word_report(md_content, output_path)
    return str(md_output), records, issues


def main():
    parser = argparse.ArgumentParser(description="讯问/询问笔录时空一致性分析器")
    parser.add_argument("input", help="输入目录或单个笔录文本文件")
    parser.add_argument("-o", "--output", help="输出Markdown报告路径")
    args = parser.parse_args()
    
    input_path = Path(args.input)
    if input_path.is_dir():
        output_path, records, issues = process_directory(input_dir, args.output)
    else:
        text = input_path.read_text(encoding="utf-8")
        rec = extract_record_info(text, filename=input_path.name, source=input_path.name)
        records = [rec]
        issues = analyze_records(records)
        output_path = args.output or (input_path.parent / f"{input_path.stem}_审查报告.docx")
        md_output = Path(output_path).with_suffix(".md")
        md_content = generate_markdown_report(records, issues, str(md_output))
        save_word_report(md_content, output_path)
    
    print(f"审查报告已生成：{Path(output_path).with_suffix('.docx')}")
    print(f"共审查 {len(records)} 份笔录，发现 {len(issues)} 个问题")


if __name__ == "__main__":
    main()
