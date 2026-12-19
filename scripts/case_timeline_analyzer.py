#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全案时间轴重构与矛盾标红分析器
整合讯问笔录、强制措施文书、鉴定意见、银行流水、视听资料等时间信息，
构建统一时间轴，自动标红空间冲突、时序倒置、程序违法等矛盾点。
"""

import argparse
import csv
import json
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


def _normalize_datetime(text):
    """通用日期时间解析"""
    text = str(text).strip().replace("０", "0").replace("１", "1").replace("２", "2") \
                           .replace("３", "3").replace("４", "4").replace("５", "5") \
                           .replace("６", "6").replace("７", "7").replace("８", "8") \
                           .replace("９", "9")
    patterns = [
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2})时\s*(\d{1,2})分", 5),
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2}):(\d{2})", 5),
        (r"(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})", 5),
        (r"(\d{4})/(\d{2})/(\d{2})\s+(\d{2}):(\d{2})", 5),
        (r"(\d{4})\.(\d{2})\.(\d{2})\s+(\d{2}):(\d{2})", 5),
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2})时", 4),
        (r"(\d{4})-(\d{2})-(\d{2})", 3),
        (r"(\d{4})/(\d{2})/(\d{2})", 3),
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日", 3),
    ]
    for pattern, groups in patterns:
        m = re.search(pattern, text)
        if m:
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if groups >= 5:
                hour, minute = int(m.group(4)), int(m.group(5))
            elif groups == 4:
                hour, minute = int(m.group(4)), 0
            else:
                hour, minute = 0, 0
            try:
                return datetime(year, month, day, hour, minute)
            except ValueError:
                continue
    return None


# =============================================================================
# 事件提取器
# =============================================================================

def extract_events_from_interrogation(record):
    """从讯问笔录记录中提取事件"""
    events = []
    if record.get("start_time"):
        events.append({
            "datetime": record["start_time"],
            "end_datetime": record.get("end_time"),
            "type": "讯问笔录",
            "subtype": record.get("type", "笔录"),
            "subject": record.get("subject", ""),
            "location": record.get("location", ""),
            "description": f"{record.get('type','笔录')}：{record.get('subject','')} ({'、'.join(record.get('investigators', []))})",
            "source": record.get("source", ""),
            "tags": []
        })
    return events


def extract_events_from_document(text, filename=""):
    """从强制措施文书、起诉书等通用文档中提取时间事件"""
    events = []
    text = text.replace("\n", " ")
    
    # 拘留
    for m in re.finditer(r"(?:拘留|刑事拘留).*?(\d{4}年\d{1,2}月\d{1,2}日(?:\s*\d{1,2}时(?:\d{1,2}分)?)?)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            # 提取被拘留人
            name_match = re.search(r"(?:对|将)(?:犯罪嫌疑人|被告人|证人|罪犯)?\s*([^，,、\s]{2,4})(?:予以|执行|决定|拘留)", text[max(0, m.start()-50):m.end()])
            subject = name_match.group(1).strip() if name_match else ""
            events.append({
                "datetime": dt,
                "type": "强制措施",
                "subtype": "拘留",
                "subject": subject,
                "description": f"拘留：{subject}" if subject else "拘留",
                "source": filename,
                "tags": ["关键节点"]
            })
    
    # 逮捕
    for m in re.finditer(r"(?:逮捕|批准逮捕|决定逮捕).*?(\d{4}年\d{1,2}月\d{1,2}日(?:\s*\d{1,2}时(?:\d{1,2}分)?)?)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            events.append({
                "datetime": dt,
                "type": "强制措施",
                "subtype": "逮捕",
                "subject": "",
                "description": "逮捕",
                "source": filename,
                "tags": ["关键节点"]
            })
    
    # 取保候审
    for m in re.finditer(r"(?:取保候审).*?(\d{4}年\d{1,2}月\d{1,2}日(?:\s*\d{1,2}时(?:\d{1,2}分)?)?)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            events.append({
                "datetime": dt,
                "type": "强制措施",
                "subtype": "取保候审",
                "subject": "",
                "description": "取保候审",
                "source": filename,
                "tags": ["关键节点"]
            })
    
    # 传唤/拘传
    for m in re.finditer(r"(?:传唤|拘传).*?(\d{4}年\d{1,2}月\d{1,2}日(?:\s*\d{1,2}时(?:\d{1,2}分)?)?)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            events.append({
                "datetime": dt,
                "type": "强制措施",
                "subtype": "传唤",
                "subject": "",
                "description": "传唤/拘传",
                "source": filename,
                "tags": ["关键节点"]
            })
    
    # 鉴定意见出具时间
    for m in re.finditer(r"(?:鉴定意见|鉴定书|检验报告).*?(?:出具|作出|完成).*?(\d{4}年\d{1,2}月\d{1,2}日)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            events.append({
                "datetime": dt,
                "type": "鉴定",
                "subtype": "鉴定意见出具",
                "subject": "",
                "description": "鉴定意见出具",
                "source": filename,
                "tags": []
            })
    
    # 检材提取/送检
    for m in re.finditer(r"(?:检材|样本).*?(\d{4}年\d{1,2}月\d{1,2}日).*?(?:提取|采集|收取)|(?:检材|样本).*?(?:提取|采集|收取).*?(\d{4}年\d{1,2}月\d{1,2}日)", text):
        dt = _normalize_datetime(m.group(1))
        dt = _normalize_datetime(m.group(1) or m.group(2))
        if dt:
            events.append({
                "datetime": dt,
                "type": "鉴定",
                "subtype": "检材提取",
                "subject": "",
                "description": "检材提取",
                "source": filename,
                "tags": []
            })
    
    for m in re.finditer(r"(?:送检|提交鉴定).*?(\d{4}年\d{1,2}月\d{1,2}日)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            events.append({
                "datetime": dt,
                "type": "鉴定",
                "subtype": "送检",
                "subject": "",
                "description": "送检",
                "source": filename,
                "tags": []
            })
    
    # 视听资料录制时间
    for m in re.finditer(r"(?:录制时间|拍摄时间|监控时间)[:：\s]*(\d{4}年\d{1,2}月\d{1,2}日(?:\s*\d{1,2}时(?:\d{1,2}分)?)?)", text):
        dt = _normalize_datetime(m.group(1))
        if dt:
            events.append({
                "datetime": dt,
                "type": "视听资料",
                "subtype": "录制",
                "subject": "",
                "description": "视听资料录制",
                "source": filename,
                "tags": []
            })
    
    # 去重（同一来源同一天同一类型只保留一个）
    seen = set()
    unique_events = []
    for e in events:
        key = (e["source"], e["type"], e["subtype"], e["datetime"].strftime("%Y-%m-%d"))
        if key not in seen:
            seen.add(key)
            unique_events.append(e)
    return unique_events


def extract_events_from_bank_csv(csv_path, threshold=100000):
    """从银行流水CSV中提取大额交易事件"""
    events = []
    try:
        with open(csv_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # 尝试找日期和金额列
                date_val = None
                amount_val = 0.0
                counterparty = ""
                for k, v in row.items():
                    kl = k.strip().lower()
                    if not date_val and any(x in kl for x in ["日期", "时间", "date", "txn"]):
                        date_val = _normalize_datetime(v)
                    if any(x in kl for x in ["金额", "收入", "支出", "发生额", "amount", "money"]):
                        try:
                            amount_val = abs(float(str(v).replace(",", "").replace("，", "")))
                        except ValueError:
                            pass
                    if any(x in kl for x in ["对方", "对手", "户名", "counterparty", "name"]):
                        counterparty = str(v).strip()
                
                if date_val and amount_val >= threshold:
                    events.append({
                        "datetime": date_val,
                        "type": "银行流水",
                        "subtype": "大额交易",
                        "subject": "",
                        "description": f"大额交易 {amount_val:,.2f} 元（对方：{counterparty}）",
                        "source": Path(csv_path).name,
                        "tags": ["财务证据"]
                    })
    except Exception:
        pass
    return events


# =============================================================================
# 矛盾检测
# =============================================================================

def detect_spatial_conflicts(events, overlap_minutes=30):
    """检测同一主体在同一时段出现在不同地点"""
    conflicts = []
    subject_events = defaultdict(list)
    for e in events:
        if e.get("subject") and e.get("location"):
            subject_events[e["subject"]].append(e)
    
    for subject, evs in subject_events.items():
        sorted_evs = sorted(evs, key=lambda x: x["datetime"])
        for i in range(len(sorted_evs)):
            for j in range(i + 1, len(sorted_evs)):
                e1 = sorted_evs[i]
                e2 = sorted_evs[j]
                # 计算时间重叠
                end1 = e1.get("end_datetime") or (e1["datetime"] + timedelta(minutes=overlap_minutes))
                start2 = e2["datetime"]
                if end1 > start2 and e1["location"] != e2["location"]:
                    conflicts.append({
                        "level": "error",
                        "type": "同一主体空间冲突",
                        "message": (
                            f"'{subject}'在 {e1['datetime'].strftime('%Y-%m-%d %H:%M')} "
                            f"至 {end1.strftime('%Y-%m-%d %H:%M')} 期间，"
                            f"同时在 '{e1['location']}'（{e1['source']}）"
                            f"和 '{e2['location']}'（{e2['source']}）出现"
                        )
                    })
    return conflicts


def detect_temporal_inversions(events):
    """检测强制措施的时序倒置"""
    conflicts = []
    
    # 收集每个主体的强制措施时间
    subject_coercions = defaultdict(list)
    for e in events:
        if e["type"] == "强制措施" and e.get("subject"):
            subject_coercions[e["subject"]].append(e)
    
    # 如果主体为空，也放入一个通用池
    general_coercions = [e for e in events if e["type"] == "强制措施" and not e.get("subject")]
    if general_coercions:
        subject_coercions["【未识别主体】"] = general_coercions
    
    # 规则：逮捕应在拘留之后
    for subject, evs in subject_coercions.items():
        detention = [e for e in evs if e["subtype"] == "拘留"]
        arrest = [e for e in evs if e["subtype"] == "逮捕"]
        for d in detention:
            for a in arrest:
                if a["datetime"] < d["datetime"]:
                    conflicts.append({
                        "level": "error",
                        "type": "时序倒置",
                        "message": (
                            f"{subject}：逮捕时间（{a['datetime'].strftime('%Y-%m-%d %H:%M')}）"
                            f"早于拘留时间（{d['datetime'].strftime('%Y-%m-%d %H:%M')}）"
                        )
                    })
    
    return conflicts


def detect_procedure_conflicts(events):
    """检测首次讯问与拘留/传唤的程序冲突"""
    conflicts = []
    
    # 按主体分组
    subject_events = defaultdict(list)
    for e in events:
        if e.get("subject"):
            subject_events[e["subject"]].append(e)
    
    for subject, evs in subject_events.items():
        interrogations = [e for e in evs if e["type"] == "讯问笔录"]
        coercions = [e for e in evs if e["subtype"] in ("拘留", "传唤")]
        
        if not interrogations or not coercions:
            continue
        
        first_interrogation = min(interrogations, key=lambda x: x["datetime"])
        first_coercion = min(coercions, key=lambda x: x["datetime"])
        
        if first_interrogation["datetime"] < first_coercion["datetime"]:
            delta = first_coercion["datetime"] - first_interrogation["datetime"]
            conflicts.append({
                "level": "warning",
                "type": "首次讯问程序存疑",
                "message": (
                    f"'{subject}'首次讯问时间（{first_interrogation['datetime'].strftime('%Y-%m-%d %H:%M')}）"
                    f"早于{first_coercion['subtype']}时间（{first_coercion['datetime'].strftime('%Y-%m-%d %H:%M')}），"
                    f"提前了 {delta.total_seconds()/3600:.1f} 小时，可能存在先讯后拘/传程序违法"
                )
            })
    
    return conflicts


def analyze_conflicts(events):
    """运行全部矛盾检测"""
    issues = []
    issues.extend(detect_spatial_conflicts(events))
    issues.extend(detect_temporal_inversions(events))
    issues.extend(detect_procedure_conflicts(events))
    return issues


# =============================================================================
# 报告生成
# =============================================================================

def generate_timeline_report(events, issues, output_path):
    """生成Markdown时间轴报告"""
    sorted_events = sorted(events, key=lambda x: x["datetime"])
    lines = []
    lines.append("# 全案证据时间轴与矛盾审查报告\n")
    lines.append(f"**时间轴事件总数**：{len(sorted_events)}\n")
    
    errors = [i for i in issues if i["level"] == "error"]
    warnings = [i for i in issues if i["level"] == "warning"]
    lines.append(f"**矛盾/风险发现**：🔴 {len(errors)} 条，🟡 {len(warnings)} 条\n")
    
    # 时间轴
    lines.append("## 一、全案时间轴\n")
    lines.append("| 时间 | 类型 | 主体 | 事件描述 | 来源 | 标记 |")
    lines.append("|------|------|------|----------|------|------|")
    for e in sorted_events:
        dt_str = e["datetime"].strftime("%Y-%m-%d %H:%M")
        if e.get("end_datetime"):
            dt_str += f" ~ {e['end_datetime'].strftime('%H:%M')}"
        tags = "、".join(e.get("tags", []))
        # 如果该事件涉及矛盾，标红
        related_issues = [i for i in issues if dt_str[:10] in i["message"] or e["description"] in i["message"]]
        mark = ""
        if related_issues:
            max_level = max(i["level"] for i in related_issues)
            mark = "🔴 " if max_level == "error" else "🟡 "
        lines.append(f"| {dt_str} | {e['type']} | {e.get('subject','')} | {e['description']} | {e['source']} | {mark}{tags} |")
    lines.append("")
    
    # 矛盾清单
    if issues:
        lines.append("## 二、证据矛盾与程序风险\n")
        if errors:
            lines.append("### 🔴 重大矛盾/程序违法\n")
            for issue in errors:
                lines.append(f"- **{issue['type']}**：{issue['message']}")
            lines.append("")
        if warnings:
            lines.append("### 🟡 程序风险/存疑事项\n")
            for issue in warnings:
                lines.append(f"- **{issue['type']}**：{issue['message']}")
            lines.append("")
    else:
        lines.append("## 二、证据矛盾与程序风险\n")
        lines.append("✅ 未发现明显时间冲突或程序倒置。\n")
    
    # 按主体的子时间轴
    lines.append("## 三、按主体分组时间轴\n")
    subject_events = defaultdict(list)
    for e in sorted_events:
        subj = e.get("subject") or "未识别主体"
        subject_events[subj].append(e)
    
    for subject in sorted(subject_events.keys()):
        lines.append(f"### {subject}\n")
        for e in sorted(subject_events[subject], key=lambda x: x["datetime"]):
            dt_str = e["datetime"].strftime("%Y-%m-%d %H:%M")
            lines.append(f"- **{dt_str}** [{e['type']}] {e['description']}（来源：{e['source']}）")
        lines.append("")
    
    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return output_path


def load_interrogation_records(input_dir):
    """从目录中加载已解析的讯问笔录记录（OCR文本文件）"""
    from interrogation_analyzer import extract_record_info
    input_dir = Path(input_dir)
    records = []
    for f in sorted(input_dir.rglob("*.txt")):
        text = f.read_text(encoding="utf-8")
        if any(k in text[:1000] for k in ["讯问", "询问", "笔录", "侦查员"]):
            rec = extract_record_info(text, filename=f.name, source=str(f.relative_to(input_dir)))
            records.append(rec)
    return records


def process_case_directory(input_dir, output_path=None, bank_csv=None):
    """批量处理案件目录，构建全案时间轴"""
    input_dir = Path(input_dir)
    if output_path is None:
        output_path = input_dir / "全案时间轴审查报告.md"
    
    all_events = []
    
    # 1. 讯问笔录
    interrogation_records = load_interrogation_records(input_dir)
    for rec in interrogation_records:
        all_events.extend(extract_events_from_interrogation(rec))
    
    # 2. 其他文书（txt/md）
    for f in sorted(input_dir.rglob("*.txt")) + sorted(input_dir.rglob("*.md")):
        # 跳过已作为笔录处理的文件
        text = f.read_text(encoding="utf-8")
        if any(k in text[:1000] for k in ["讯问", "询问", "笔录", "侦查员"]):
            # 如果同时包含强制措施关键词，也提取
            pass
        evs = extract_events_from_document(text, filename=str(f.relative_to(input_dir)))
        all_events.extend(evs)
    
    # 3. 银行流水CSV
    if bank_csv:
        all_events.extend(extract_events_from_bank_csv(bank_csv))
    else:
        for csv_file in input_dir.rglob("*.csv"):
            all_events.extend(extract_events_from_bank_csv(str(csv_file)))
    
    issues = analyze_conflicts(all_events)
    md_output = Path(output_path).with_suffix(".md")
    md_content = generate_timeline_report(all_events, issues, str(md_output))
    save_word_report(md_content, output_path)
    return str(md_output), all_events, issues


def main():
    parser = argparse.ArgumentParser(description="全案时间轴重构与矛盾标红分析器")
    parser.add_argument("input", help="输入案件材料目录")
    parser.add_argument("-o", "--output", help="输出Markdown报告路径")
    parser.add_argument("--bank-csv", help="指定银行流水CSV文件路径")
    args = parser.parse_args()
    
    output_path, events, issues = process_case_directory(args.input, args.output, args.bank_csv)
    print(f"时间轴报告已生成：{Path(output_path).with_suffix('.docx')}")
    print(f"共提取 {len(events)} 个时间事件，发现 {len(issues)} 个矛盾/风险")


if __name__ == "__main__":
    main()
