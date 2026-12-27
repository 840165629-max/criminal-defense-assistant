#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
家属版案件进程看板
读取案件目录，自动调用时间轴分析器和人物关系图谱分析器，
生成一份非专业人士可理解的《案件进展可视化报告》。
自动脱敏，可直接发给家属。
"""

import argparse
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

# 引入现有分析器
sys.path.insert(0, str(Path(__file__).parent))
from case_timeline_analyzer import process_case_directory as process_timeline
from case_relationship_graph import process_directory as process_network
from security_utils import mask_sensitive_info


def _extract_case_info_from_directory(input_dir):
    """从案件目录中的文本文件提取基本信息"""
    info = {
        "suspect_name": "",
        "crime_name": "",
        "handling_org": "",
        "case_stage": "",
    }
    for f in sorted(Path(input_dir).rglob("*.txt")) + sorted(Path(input_dir).rglob("*.md")):
        text = f.read_text(encoding="utf-8")
        if not info["suspect_name"]:
            for pattern in [
                r"(?:被讯问人|被询问人|犯罪嫌疑人|被告人|嫌疑人)[:：\s]*([^\n，。 \s]{2,4})(?:[，,。]|\s|男|女)",
                r"(?:嫌疑人|犯罪嫌疑人|被告人)[:：]\s*([^\n，。 ]{2,4})",
            ]:
                m = re.search(pattern, text)
                if m:
                    info["suspect_name"] = m.group(1).strip()
                    break
        if not info["crime_name"]:
            for pattern in [
                r"涉嫌([^罪]{2,10}罪)",
                r"涉嫌[犯]{0,1}([^罪]{2,10}罪)",
                r"([^罪]{2,10}罪)一案",
            ]:
                m = re.search(pattern, text)
                if m:
                    info["crime_name"] = m.group(1).strip()
                    break
        if not info["case_stage"]:
            m = re.search(r"(侦查阶段|审查起诉阶段|审判阶段|一审|二审|再审|执行阶段)", text)
            if m:
                info["case_stage"] = m.group(1)
        if all(info.values()):
            break
    return info


def _lookup_case_memory(suspect_name, crime_name):
    """从 case_memory 数据库查询案件记录"""
    try:
        from case_memory import get_case
        result = get_case(suspect_name, crime_name)
        if result:
            case, docs, milestones = result
            return case, milestones
    except Exception:
        pass
    return None, []


def _translate_event_type(event):
    """将专业时间轴事件翻译为家属能懂的语言"""
    subtype = event.get("subtype", "")
    etype = event.get("type", "")
    desc = event.get("description", "")
    date_str = event["datetime"].strftime("%Y年%m月%d日") if event.get("datetime") else "日期未知"

    if subtype == "拘留":
        return f"{date_str}：当事人被公安机关刑事拘留"
    elif subtype == "逮捕":
        return f"{date_str}：经检察机关批准，当事人被正式逮捕"
    elif subtype == "取保候审":
        return f"{date_str}：当事人被变更强制措施为取保候审（暂时回家等候）"
    elif subtype == "传唤":
        return f"{date_str}：公安机关传唤当事人到案接受调查"
    elif etype == "讯问笔录":
        return f"{date_str}：侦查人员对当事人进行讯问/询问"
    elif subtype == "鉴定意见出具":
        return f"{date_str}：相关鉴定意见/检验报告出具"
    elif subtype == "检材提取":
        return f"{date_str}：鉴定检材/生物样本被提取"
    elif subtype == "送检":
        return f"{date_str}：检材送交鉴定机构"
    elif etype == "银行流水":
        return f"{date_str}：银行账户发生大额交易"
    elif etype == "视听资料":
        return f"{date_str}：监控视频/录音等视听资料录制"
    else:
        return f"{date_str}：{desc}"


def _build_client_timeline(events):
    """构建家属版时间轴"""
    # 按时间排序并去重
    sorted_events = sorted(
        [e for e in events if e.get("datetime")],
        key=lambda x: x["datetime"]
    )
    seen = set()
    timeline = []
    for e in sorted_events:
        text = _translate_event_type(e)
        if text in seen:
            continue
        seen.add(text)
        timeline.append(text)
    return timeline


def _build_network_summary(network):
    """构建简化的人物关系统计"""
    nodes = network.get("nodes", {})
    if not nodes:
        return {}
    stats = {}
    for name, data in nodes.items():
        role = data.get("role", "未知")
        stats[role] = stats.get(role, 0) + 1
    return stats


_COMMON_COMPOUND_SURNAMES = {"欧阳", "司马", "上官", "诸葛", "东方", "皇甫", "令狐", "公孙", "慕容", "司徒", "南宫", "夏侯", "尉迟", "宇文", "长孙", "轩辕", "东郭", "西门", "百里", "独孤"}


def _mask_name(name):
    """对姓名进行脱敏，支持常见复姓"""
    if not name:
        return name
    name = name.strip()
    if len(name) <= 1:
        return name
    for surname in _COMMON_COMPOUND_SURNAMES:
        if name.startswith(surname):
            return surname + "*" * (len(name) - len(surname))
    return name[0] + "*" * (len(name) - 1)


def _generate_strategy_summary(stage, events_count, issues_count):
    """生成一句话辩护策略说明"""
    if stage == "侦查阶段":
        base = "当前处于侦查阶段，辩护重点是核实证据合法性、申请变更强制措施（如取保候审），并为后续审查起诉阶段做好准备。"
    elif stage == "审查起诉阶段":
        base = "当前处于审查起诉阶段，辩护重点是全面阅卷、提出不起诉或降格指控的法律意见，并与检察官充分沟通。"
    elif stage == "审判阶段":
        base = "当前处于审判阶段，辩护重点是无罪辩护或罪轻辩护，通过质证、发问和法庭辩论争取最优判决结果。"
    else:
        base = "我们正在积极跟进案件进展，根据现有证据制定最有利的辩护方案。"

    if issues_count > 0:
        base += f" 经初步审查，已发现 {issues_count} 处程序或证据问题，可能成为辩护突破口。"
    if events_count > 20:
        base += " 案件时间跨度较长、材料较多，我们将持续梳理关键节点。"
    return base


def _generate_next_steps(stage):
    """生成下一步计划"""
    steps = []
    if stage == "侦查阶段":
        steps = [
            "继续与公安机关沟通，了解案件侦查方向",
            "适时提交取保候审或羁押必要性审查申请",
            "收集对当事人有利的证据材料",
        ]
    elif stage == "审查起诉阶段":
        steps = [
            "申请查阅全部案卷材料，完成详细阅卷",
            "向检察院提交法律意见书，争取不起诉或变更指控",
            "与承办检察官保持沟通，反馈辩护观点",
        ]
    elif stage == "审判阶段":
        steps = [
            "准备开庭材料（发问提纲、质证意见、辩护词）",
            "与当事人进行庭审辅导和模拟演练",
            "出庭辩护，庭后视情况提交补充辩护意见",
        ]
    else:
        steps = [
            "确认案件当前所处阶段",
            "全面收集和分析案件材料",
            "制定初步辩护策略并与家属沟通",
        ]
    return steps


def generate_markdown_report(
    case_info,
    timeline,
    network_stats,
    strategy,
    next_steps,
    issues_count,
    output_path,
):
    """生成 Markdown 家属版报告"""
    suspect = _mask_name(case_info.get("suspect_name", "当事人"))
    crime = case_info.get("crime_name", "未知罪名")
    stage = case_info.get("case_stage", "待确认")

    lines = [
        "# 案件进展报告（家属版）",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y年%m月%d日')}",
        "",
        "---",
        "",
        "## 一、案件基本情况",
        "",
        f"- **当事人**：{suspect}",
        f"- **涉嫌罪名**：{crime}",
        f"- **当前阶段**：{stage}",
        f"- **案件状态**：进行中",
        "",
        "> 说明：本报告仅向家属通报案件整体进展，不涉及具体的证据细节和辩护战术。",
        "",
        "## 二、案件时间轴",
        "",
    ]

    if timeline:
        for item in timeline[:30]:
            lines.append(f"- {item}")
    else:
        lines.append("> 暂无明确的时间节点信息。")

    lines.extend(["", "## 三、涉案人员概览", ""])
    if network_stats:
        for role, count in sorted(network_stats.items(), key=lambda x: -x[1]):
            lines.append(f"- {role}：{count} 人")
    else:
        lines.append("> 暂未提取到涉案人员信息。")

    lines.extend([
        "",
        "## 四、辩护策略说明",
        "",
        strategy,
        "",
        "## 五、下一步工作计划",
        "",
    ])
    for idx, step in enumerate(next_steps, 1):
        lines.append(f"{idx}. {step}")

    lines.extend([
        "",
        "## 六、温馨提示",
        "",
        "1. **请保持联系方式畅通**，如有重要节点我们会第一时间通知您。",
        "2. **请勿随意对外传播案情**，以免影响辩护工作的开展。",
        "3. **如对我们的工作有任何疑问**，可随时与承办律师联系。",
        "4. 本报告基于现有卷宗材料自动生成，关键信息请务必以律师口头沟通为准。",
        "",
        "---",
        "**北京天驰君泰（杭州）律师事务所**",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 家属版案件进展报告已保存: {output_path}")
    return content


def process_directory(input_dir, output_path=None, suspect_name="", crime_name=""):
    """处理案件目录，生成家属版报告"""
    input_dir = Path(input_dir).expanduser()
    if output_path is None:
        output_path = input_dir / "案件进展报告_家属版.docx"
    else:
        output_path = Path(output_path)

    # 1. 提取基本信息
    if suspect_name and crime_name:
        case_record, milestones = _lookup_case_memory(suspect_name, crime_name)
        if case_record:
            case_info = {
                "suspect_name": case_record.get("suspect_name", suspect_name),
                "crime_name": case_record.get("crime_name", crime_name),
                "case_stage": case_record.get("stage", "待确认"),
            }
        else:
            case_info = {
                "suspect_name": suspect_name,
                "crime_name": crime_name,
                "case_stage": "待确认",
            }
    else:
        case_info = _extract_case_info_from_directory(input_dir)
        case_record, milestones = None, []
        if case_info["suspect_name"] and case_info["crime_name"]:
            case_record, milestones = _lookup_case_memory(
                case_info["suspect_name"], case_info["crime_name"]
            )
            if case_record and case_record.get("stage"):
                case_info["case_stage"] = case_record["stage"]

    # 2. 调用时间轴分析器（输出到临时目录）
    with tempfile.TemporaryDirectory() as tmpdir:
        timeline_md = Path(tmpdir) / "timeline.md"
        try:
            _, events, issues = process_timeline(input_dir, timeline_md)
        except Exception as e:
            print(f"警告：时间轴分析失败 ({e})")
            events, issues = [], []

        # 3. 调用人物关系分析器（输出到临时目录）
        network_md = Path(tmpdir) / "network.md"
        try:
            _, network = process_network(input_dir, network_md)
        except Exception as e:
            print(f"警告：人物关系分析失败 ({e})")
            network = {"nodes": {}, "edges": []}

    # 4. 如果没有提取到当事人姓名，从网络节点中找
    if not case_info.get("suspect_name"):
        for name, data in network.get("nodes", {}).items():
            if data.get("role") == "当事人":
                case_info["suspect_name"] = name
                break

    # 5. 构建报告内容
    timeline = _build_client_timeline(events)
    network_stats = _build_network_summary(network)
    strategy = _generate_strategy_summary(
        case_info.get("case_stage", ""), len(events), len(issues)
    )
    next_steps = _generate_next_steps(case_info.get("case_stage", ""))

    # 6. 生成报告
    md_output = output_path.with_suffix(".md")
    md_content = generate_markdown_report(
        case_info, timeline, network_stats, strategy, next_steps, len(issues), str(md_output)
    )

    # 7. 全文脱敏
    md_content = mask_sensitive_info(md_content)
    # 重新写入脱敏后的内容
    md_output.write_text(md_content, encoding="utf-8")

    word_output = save_word_report(md_content, output_path)
    return str(md_output), word_output, case_info, timeline, issues


def main():
    parser = argparse.ArgumentParser(description="家属版案件进程看板")
    parser.add_argument("input", help="输入案件材料目录")
    parser.add_argument("-o", "--output", help="输出 Word 报告路径")
    parser.add_argument("--name", help="当事人姓名（用于关联 case_memory）")
    parser.add_argument("--crime", help="涉嫌罪名（用于关联 case_memory）")
    args = parser.parse_args()

    md_path, word_path, case_info, timeline, issues = process_directory(
        args.input, args.output, args.name or "", args.crime or ""
    )

    print(f"\n报告生成完成：")
    print(f"  Markdown：{md_path}")
    print(f"  Word：{word_path}")
    print(f"  当事人：{_mask_name(case_info.get('suspect_name', '未知'))}")
    print(f"  罪名：{case_info.get('crime_name', '未知')}")
    print(f"  阶段：{case_info.get('case_stage', '待确认')}")
    print(f"  时间轴节点：{len(timeline)} 个")
    print(f"  发现矛盾/风险：{len(issues)} 处")


if __name__ == "__main__":
    main()
