#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
诉讼时间轴图谱生成器（HTML/A4打印版）

基于 pan-legal-litigation-viz 规范，为刑事/民事案件生成可直接打印的
三页 HTML 诉讼时间轴图谱：
  第1页：时间轴图谱
  第2页：事件明细表
  第3页：综合分析

用法示例:
  python3 litigation_timeline_generator.py \
    --input case_timeline.json \
    --output ~/Desktop/案件时间轴图谱.html

JSON 输入格式示例:
{
  "case_name": "张三涉嫌盗窃罪一案",
  "case_no": "(2024)浙0102刑初123号",
  "crime": "盗窃罪",
  "events": [
    {
      "date": "2024-01-15",
      "title": "实施盗窃行为",
      "icon": "⚠️",
      "phase": "犯罪行为实施",
      "evidence": "监控录像、被害人陈述",
      "legal_significance": "犯罪事实发生之日",
      "party": "被告人",
      "is_dispute": false,
      "is_key": true
    }
  ],
  "disputes": [
    {
      "title": "盗窃数额的认定",
      "our_claim": "指控金额中包含非被盗物品，应予扣除",
      "their_claim": "鉴定意见认定的金额准确",
      "court_finding": "待认定"
    }
  ],
  "evidence_chain": [
    {"name": "监控录像", "status": "已提交"},
    {"name": "价格认定结论书", "status": "已质证"}
  ],
  "results": [
    {"procedure": "侦查", "result": "移送审查起诉", "date": "2024-03-10"}
  ],
  "basic_info": {
    "被告人": "张三",
    "涉嫌罪名": "盗窃罪",
    "强制措施": "取保候审"
  },
  "procedure_info": {
    "侦查机关": "杭州市公安局上城区分局",
    "审查起诉机关": "杭州市上城区人民检察院",
    "一审法院": "杭州市上城区人民法院"
  },
  "summary": "本案系因生活拮据而实施的临时起意盗窃..."
}
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path


PHASE_COLORS = {
    "案发前": ("#87CEEB", "#5dade2"),
    "犯罪行为实施": ("#FF7F50", "#e74c3c"),
    "侦查阶段": ("#DDA0DD", "#9b59b6"),
    "审查起诉阶段": ("#FFD700", "#f39c12"),
    "审判阶段": ("#DDA0DD", "#9b59b6"),
    "执行阶段": ("#90EE90", "#27ae60"),
    "履约期": ("#87CEEB", "#5dade2"),
    "违约期": ("#FF7F50", "#e74c3c"),
    "协商期": ("#FFFFE0", "#f39c12"),
    "诉讼期": ("#DDA0DD", "#9b59b6"),
    "复审期": ("#FFD700", "#f39c12"),
    "其他": ("#bdc3c7", "#7f8c8d"),
}

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{case_name}</title>
    <style>
        @page {{
            size: A4 portrait;
            margin: 1.2cm;
        }}
        body {{
            font-family: "Microsoft YaHei", "SimSun", "Microsoft JhengHei", sans-serif;
            font-size: 11pt;
            line-height: 1.4;
            color: #333;
            background: #fff;
            margin: 0;
            padding: 0;
        }}
        .page {{
            width: 210mm;
            min-height: 297mm;
            margin: 0 auto;
            padding: 1.2cm;
            background: #fff;
            position: relative;
            page-break-after: always;
            box-sizing: border-box;
        }}
        .page:last-child {{
            page-break-after: avoid;
        }}
        @media print {{
            body {{ background: #fff; }}
            .page {{ margin: 0; box-shadow: none; }}
        }}
        h1 {{
            font-size: 18pt;
            text-align: center;
            color: #2c3e50;
            margin-bottom: 5pt;
            border-bottom: 2px solid #3498db;
            padding-bottom: 8pt;
            word-wrap: break-word;
        }}
        h2 {{
            font-size: 14pt;
            color: #34495e;
            margin: 12pt 0 6pt 0;
            padding-left: 8pt;
            border-left: 4px solid #3498db;
        }}
        h3 {{
            font-size: 12pt;
            color: #555;
            margin: 8pt 0 4pt 0;
        }}
        .page-header-info {{
            text-align: center;
            margin-bottom: 12pt;
            font-size: 10pt;
            color: #7f8c8d;
            padding: 5pt;
            background: #f8f9fa;
            border-radius: 3px;
        }}
        .page-footer {{
            position: absolute;
            bottom: 1cm;
            left: 1.2cm;
            right: 1.2cm;
            text-align: center;
            font-size: 9pt;
            color: #7f8c8d;
            border-top: 1px solid #ecf0f1;
            padding-top: 6pt;
        }}
        .timeline {{
            position: relative;
            margin: 6pt 0;
        }}
        .timeline::before {{
            content: '';
            position: absolute;
            left: 70pt;
            top: 0;
            bottom: 0;
            width: 2px;
            background: #bdc3c7;
        }}
        .timeline-item {{
            position: relative;
            margin: 6pt 0;
            padding-left: 90pt;
        }}
        .timeline-date {{
            position: absolute;
            left: 0;
            width: 60pt;
            font-size: 8pt;
            color: #7f8c8d;
            text-align: right;
            padding-right: 6pt;
            line-height: 1.3;
        }}
        .timeline-content {{
            background: #fff;
            border: 1px solid #ddd;
            border-radius: 3px;
            padding: 5pt 8pt;
            position: relative;
        }}
        .timeline-content::before {{
            content: '';
            position: absolute;
            left: -5px;
            top: 8px;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            border: 2px solid #fff;
        }}
        .timeline-icon {{
            display: inline-block;
            margin-right: 4pt;
            font-size: 11pt;
        }}
        .timeline-title {{
            font-weight: bold;
            color: #2c3e50;
            font-size: 10pt;
        }}
        .timeline-evidence {{
            font-size: 8pt;
            color: #7f8c8d;
            margin-top: 2pt;
        }}
        .phase-title {{
            font-size: 11pt;
            font-weight: bold;
            color: #fff;
            padding: 4pt 10pt;
            margin: 10pt 0 6pt 0;
            border-radius: 3px;
            display: inline-block;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 8pt 0;
            font-size: 10pt;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 4pt 6pt;
            text-align: left;
            vertical-align: top;
        }}
        th {{
            background: #3498db;
            color: #fff;
            font-weight: bold;
            font-size: 10pt;
        }}
        tr:nth-child(even) {{
            background: #f8f9fa;
        }}
        .dispute-item {{
            background: #fff5f5;
            border-left: 3px solid #e74c3c;
            padding: 6pt 10pt;
            margin: 6pt 0;
        }}
        .dispute-title {{
            font-weight: bold;
            color: #c0392b;
            font-size: 10pt;
            margin-bottom: 3pt;
        }}
        .dispute-claim {{
            font-size: 9pt;
            margin: 2pt 0;
        }}
        .claim-label {{
            font-weight: bold;
            color: #7f8c8d;
        }}
        .evidence-list {{
            display: flex;
            flex-wrap: wrap;
            gap: 6pt;
            margin: 8pt 0;
        }}
        .evidence-item {{
            background: #e8f5e9;
            border: 1px solid #81c784;
            border-radius: 3px;
            padding: 3pt 8pt;
            font-size: 9pt;
        }}
        .two-col {{
            display: flex;
            gap: 15pt;
            margin: 8pt 0;
        }}
        .two-col > div {{
            flex: 1;
        }}
        .info-table td:first-child {{
            background: #f8f9fa;
            width: 35%;
            font-weight: bold;
        }}
        .summary-box {{
            background: #f0f8ff;
            border: 1px solid #3498db;
            border-radius: 3px;
            padding: 8pt;
            margin: 8pt 0;
            font-size: 10pt;
        }}
        {phase_css}
    </style>
</head>
<body>
{pages}
</body>
</html>
"""


def get_phase_color(phase):
    return PHASE_COLORS.get(phase, PHASE_COLORS["其他"])


def build_phase_css(phases):
    lines = []
    seen = set()
    for phase in phases:
        if phase in seen:
            continue
        seen.add(phase)
        cls = "phase-" + "".join(c for c in phase if c.isalnum())
        bg, title = get_phase_color(phase)
        lines.append(f""".{cls} .timeline-content {{ border-left: 3px solid {bg}; background: {bg}15; }}
.{cls} .timeline-content::before {{ background: {bg}; }}
.{cls} .phase-title {{ background: {title}; }}""")
    return "\n".join(lines)


def format_date(date_str):
    if not date_str:
        return "待定"
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return date_str


def page_1(data):
    case_name = data.get("case_name", "")
    case_no = data.get("case_no", "")
    crime = data.get("crime", "")
    events = data.get("events", [])

    lines = []
    lines.append('<div class="page">')
    title = f"{case_name}<br>时间轴图谱" if case_name else "案件时间轴图谱"
    lines.append(f"<h1>{title}</h1>")

    header_info = []
    if case_no:
        header_info.append(f"案号：{case_no}")
    if crime:
        header_info.append(f"案由：{crime}")
    if header_info:
        lines.append(f'<div class="page-header-info">{" | ".join(header_info)}</div>')

    lines.append("<h2>案件时间轴</h2>")

    # Group events by phase
    groups = defaultdict(list)
    for e in events:
        groups[e.get("phase", "其他")].append(e)

    for phase, items in groups.items():
        cls = "phase-" + "".join(c for c in phase if c.isalnum())
        lines.append(f'<div class="timeline">')
        lines.append(f'<div class="phase-title {cls}">{phase}</div>')
        for item in items:
            date_str = format_date(item.get("date", ""))
            icon = item.get("icon", "📄")
            title_text = item.get("title", "")
            evidence = item.get("evidence", "")
            markers = []
            if item.get("is_dispute"):
                markers.append("🔴")
            if item.get("is_key"):
                markers.append("⭐")
            marker_str = " ".join(markers)
            if marker_str:
                title_text = f"{marker_str} {title_text}"

            lines.append(f'<div class="timeline-item {cls}">')
            lines.append(f'<div class="timeline-date">{date_str}</div>')
            lines.append('<div class="timeline-content">')
            lines.append(f'<span class="timeline-icon">{icon}</span>')
            lines.append(f'<span class="timeline-title">{title_text}</span>')
            if evidence:
                lines.append(f'<div class="timeline-evidence">证据：{evidence}</div>')
            lines.append('</div></div>')
        lines.append('</div>')

    lines.append('<div class="page-footer">第 1 页 / 共 3 页</div>')
    lines.append('</div>')
    return "\n".join(lines)


def page_2(data):
    case_name = data.get("case_name", "")
    case_no = data.get("case_no", "")
    events = data.get("events", [])

    lines = []
    lines.append('<div class="page">')
    title = f"{case_name}<br>事件明细表" if case_name else "案件事件明细表"
    lines.append(f"<h1>{title}</h1>")

    header_info = []
    if case_no:
        header_info.append(f"案号：{case_no}")
    if header_info:
        lines.append(f'<div class="page-header-info">{" | ".join(header_info)}</div>')

    # Phase summary table
    lines.append("<h2>法律阶段划分</h2>")
    lines.append('<table class="phase-table"><thead><tr><th>阶段</th><th>时间区间</th><th>状态</th><th>事件数</th></tr></thead><tbody>')

    groups = defaultdict(list)
    for e in events:
        groups[e.get("phase", "其他")].append(e)

    for phase, items in groups.items():
        dates = [i.get("date", "") for i in items if i.get("date")]
        dates = sorted(set(dates))
        time_range = f"{format_date(dates[0])} ~ {format_date(dates[-1])}" if len(dates) >= 2 else (format_date(dates[0]) if dates else "待定")
        status = "进行中" if phase in ["侦查阶段", "审查起诉阶段", "审判阶段"] else "已完成"
        bg = get_phase_color(phase)[0]
        lines.append(f'<tr style="background:{bg}25;"><td>{phase}</td><td>{time_range}</td><td>{status}</td><td>{len(items)}</td></tr>')
    lines.append('</tbody></table>')

    # Event details table
    lines.append("<h2>事件明细表</h2>")
    lines.append('<table><thead><tr><th>序号</th><th>时间</th><th>事件</th><th>证据</th><th>法律意义</th><th>主体</th></tr></thead><tbody>')
    for i, item in enumerate(events, 1):
        markers = []
        if item.get("is_dispute"):
            markers.append("🔴")
        if item.get("is_key"):
            markers.append("⭐")
        title_text = item.get("title", "")
        if markers:
            title_text = f"{' '.join(markers)} {title_text}"
        lines.append(f'<tr><td>{i}</td><td>{format_date(item.get("date",""))}</td><td>{title_text}</td><td>{item.get("evidence","")}</td><td>{item.get("legal_significance","")}</td><td>{item.get("party","")}</td></tr>')
    lines.append('</tbody></table>')

    lines.append('<div class="page-footer">第 2 页 / 共 3 页</div>')
    lines.append('</div>')
    return "\n".join(lines)


def page_3(data):
    case_name = data.get("case_name", "")
    case_no = data.get("case_no", "")
    disputes = data.get("disputes", [])
    evidence_chain = data.get("evidence_chain", [])
    results = data.get("results", [])
    basic_info = data.get("basic_info", {})
    procedure_info = data.get("procedure_info", {})
    summary = data.get("summary", "")

    lines = []
    lines.append('<div class="page">')
    title = f"{case_name}<br>综合分析" if case_name else "案件综合分析"
    lines.append(f"<h1>{title}</h1>")

    header_info = []
    if case_no:
        header_info.append(f"案号：{case_no}")
    if header_info:
        lines.append(f'<div class="page-header-info">{" | ".join(header_info)}</div>')

    # Disputes
    if disputes:
        lines.append("<h2>一、争议焦点提炼 🔴</h2>")
        for i, d in enumerate(disputes, 1):
            marker = "🔴" if i <= 3 else "⭐"
            lines.append('<div class="dispute-item">')
            lines.append(f'<div class="dispute-title">{marker} {d.get("title", "")}</div>')
            if d.get("our_claim"):
                lines.append(f'<p class="dispute-claim"><span class="claim-label">辩护方主张：</span>{d.get("our_claim")}</p>')
            if d.get("their_claim"):
                lines.append(f'<p class="dispute-claim"><span class="claim-label">控方主张：</span>{d.get("their_claim")}</p>')
            if d.get("court_finding"):
                lines.append(f'<p class="dispute-claim"><span class="claim-label">法院认定：</span>{d.get("court_finding")}</p>')
            lines.append('</div>')

    # Evidence chain
    if evidence_chain:
        lines.append("<h2>二、证据链完整性</h2>")
        lines.append('<div class="evidence-list">')
        for ev in evidence_chain:
            status = ev.get("status", "")
            prefix = "✓" if status in ["已提交", "已质证", "无异议"] else "?"
            lines.append(f'<div class="evidence-item">{prefix} {ev.get("name", "")} ({status})</div>')
        lines.append('</div>')

    # Results
    if results:
        lines.append("<h2>三、案件结果分析</h2>")
        lines.append('<table><thead><tr><th>程序</th><th>结果</th><th>时间</th></tr></thead><tbody>')
        for r in results:
            lines.append(f'<tr><td>{r.get("procedure","")}</td><td>{r.get("result","")}</td><td>{format_date(r.get("date",""))}</td></tr>')
        lines.append('</tbody></table>')

    # Two-column info
    if basic_info or procedure_info:
        lines.append('<div class="two-col">')
        if basic_info:
            lines.append('<div>')
            lines.append('<h2>四、案件基本信息</h2>')
            lines.append('<table class="info-table"><tbody>')
            for k, v in basic_info.items():
                lines.append(f'<tr><td>{k}</td><td>{v}</td></tr>')
            lines.append('</tbody></table>')
            lines.append('</div>')
        if procedure_info:
            lines.append('<div>')
            lines.append('<h2>五、程序信息</h2>')
            lines.append('<table class="info-table"><tbody>')
            for k, v in procedure_info.items():
                lines.append(f'<tr><td>{k}</td><td>{v}</td></tr>')
            lines.append('</tbody></table>')
            lines.append('</div>')
        lines.append('</div>')

    # Summary
    if summary:
        lines.append("<h2>六、案件总结</h2>")
        lines.append(f'<div class="summary-box">{summary}</div>')

    lines.append('<div class="page-footer">第 3 页 / 共 3 页</div>')
    lines.append('</div>')
    return "\n".join(lines)


def generate_html(data, output_path):
    phases = sorted(set(e.get("phase", "其他") for e in data.get("events", [])))
    phase_css = build_phase_css(phases)

    pages = page_1(data) + "\n" + page_2(data) + "\n" + page_3(data)

    html = HTML_TEMPLATE.format(
        case_name=data.get("case_name", "案件时间轴图谱"),
        phase_css=phase_css,
        pages=pages,
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"✅ 诉讼时间轴图谱已保存: {output_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description="诉讼时间轴图谱生成器（HTML/A4打印版）")
    parser.add_argument("--input", "-i", required=True, help="输入 JSON 文件路径")
    parser.add_argument("--output", "-o", required=True, help="输出 HTML 文件路径")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists() or not input_path.is_file():
        print(f"错误：输入文件不存在 {args.input}")
        sys.exit(1)

    try:
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"错误：JSON 解析失败：{e}")
        sys.exit(1)
    except Exception as e:
        print(f"错误：读取输入文件失败：{e}")
        sys.exit(1)

    success = generate_html(data, args.output)
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
