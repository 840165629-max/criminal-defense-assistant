#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
法律服务文档生成器

基于 yang-legal-proposal-generator 规范，为刑事案件生成：
  - 诉讼服务方案（litigation-proposal）
  - 咨询报告（consultation-report）
  - 客户沟通报告（communication-report）
  - 法律服务建议书（service-proposal）
  - 非诉服务方案（non-litigation-proposal）

在生成诉讼相关文档前，默认强制调用 pre_generation_research.py 进行法规+案例检索。

用法示例:
  python3 legal_proposal_generator.py \
    --type litigation-proposal \
    --name "张三" \
    --crime "盗窃罪" \
    --case-dir "~/Desktop/张三涉嫌盗窃罪案材料" \
    --input case_info.json \
    --output ~/Desktop/张三_诉讼服务方案.docx
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def get_judge_strategy_section(judge_name, db_path=None):
    """根据法官画像生成庭审策略提示章节（Markdown）"""
    try:
        skill_path = get_skill_path()
        sys.path.insert(0, str(skill_path / 'scripts'))
        from judge_profile_builder import get_db_path, get_profile_summary, sqlite3
        db = get_db_path(db_path)
        if not db.exists():
            return ""
        conn = sqlite3.connect(str(db))
        tips = get_profile_summary(conn, judge_name)
        conn.close()
        if not tips:
            return ""
        lines = ["", "## 庭审策略提示（基于主审法官画像）", ""]
        for tip in tips:
            lines.append(f"- {tip}")
        lines.append("")
        return "\n".join(lines)
    except Exception:
        return ""


def load_json(path):
    if not path or not Path(path).exists():
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def run_pre_generation_research(name, crime, case_dir, queries=None):
    """调用前置强制检索"""
    script = get_skill_path() / 'scripts' / 'pre_generation_research.py'
    cmd = [
        sys.executable, str(script),
        '--name', name,
        '--crime', crime,
        '--case-dir', str(case_dir)
    ]
    if queries:
        cmd.extend(['--queries', queries])
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)
        if result.returncode == 0:
            # 尝试解析最后一行 JSON
            lines = [l for l in result.stdout.strip().split('\n') if l.strip()]
            if lines:
                try:
                    return json.loads(lines[-1])
                except Exception:
                    pass
        else:
            print(f"前置检索警告: {result.stderr}", file=sys.stderr)
    except Exception as e:
        print(f"前置检索异常: {e}", file=sys.stderr)
    return {}


def generate_litigation_proposal(data, research_summary=None):
    """生成诉讼服务方案 Markdown"""
    name = data.get('name', '')
    crime = data.get('crime', '')
    crime_clean = crime.rstrip('罪') if crime else ''
    case_name = f"{name}涉嫌{crime_clean}罪一案" if name and crime_clean else data.get('case_name', '')

    lines = []
    lines.append(f"# {case_name}法律服务方案")
    lines.append("")
    lines.append(f"感谢您对北京天驰君泰（杭州）律师事务所的信任和委托。我们的专业律师团队具有丰富的刑事辩护案件办理经验，将基于您案件的具体情况进行深入的法律分析，制定切实可行的辩护策略，全力维护您的合法权益。在整个服务过程中，我们将与您保持密切沟通，及时反馈案件进展，为您提供专业、高效的法律服务。")
    lines.append("")

    lines.append("## 一、纠纷基本情况")
    lines.append("")
    lines.append("### （一）基本案件信息")
    lines.append(data.get('case_info', f"{case_name}，目前正在[侦查/审查起诉/审判]阶段。"))
    lines.append("")

    lines.append("### （二）案件事实概述")
    facts = data.get('facts', ['[待补充：请提供案件基本事实]'])
    for f in facts:
        lines.append(f)
    lines.append("")

    lines.append("### （三）相关当事人情况")
    parties = data.get('parties', [])
    if parties:
        for p in parties:
            lines.append(f"- **{p.get('role', '')}**：{p.get('name', '')}，{p.get('description', '')}")
    else:
        lines.append(f"- **被告人**：{name}")
        lines.append("- **侦查机关**：[待确认]")
        lines.append("- **审查起诉机关**：[待确认]")
    lines.append("")

    lines.append("### （四）特殊情况说明")
    special = data.get('special_notes', '[如有对案件处理具有重要影响的特殊情况，在此部分进行说明]')
    lines.append(special)
    lines.append("")

    lines.append("## 二、法律分析与策略")
    lines.append("")
    lines.append("### （一）核心法律问题")
    lines.append("")
    lines.append("**争议焦点**：")
    disputes = data.get('disputes', [])
    if disputes:
        for d in disputes:
            lines.append(f"- {d}")
    else:
        lines.append(f"- {crime}的构成要件认定")
        lines.append("- 量刑情节的认定与适用")
    lines.append("")

    lines.append("**法律适用**：")
    if research_summary:
        sample_laws = research_summary.get('sample_laws', [])
        if sample_laws:
            lines.append(f"根据前置检索结果，本案主要涉及以下法律法规：{', '.join(sample_laws[:3])}。")
    lines.append(f"本案应适用《中华人民共和国刑法》及相关司法解释关于{crime}的规定。")
    lines.append("")

    lines.append("**法律分析**：")
    legal_analysis = data.get('legal_analysis', ['[待补充：结合检索结果进行法律分析]'])
    for la in legal_analysis:
        lines.append(la)
    lines.append("")

    lines.append("### （二）案件难点与风险")
    lines.append("")
    lines.append("**案件难点**：")
    difficulties = data.get('difficulties', ['[待补充：分析案件中的法律难点、事实认定难点或程序障碍]'])
    for d in difficulties:
        lines.append(d)
    lines.append("")

    lines.append("**潜在风险**：")
    risks = data.get('risks', ['[待补充：识别可能面临的败诉风险、执行风险或其他法律风险]'])
    for r in risks:
        lines.append(r)
    lines.append("")

    lines.append("**风险应对**：")
    risk_responses = data.get('risk_responses', ['[待补充：针对上述风险提出应对措施和防范建议]'])
    for rr in risk_responses:
        lines.append(rr)
    lines.append("")

    lines.append("### （三）胜诉可能性评估")
    lines.append("")
    lines.append("**我方优势**：")
    advantages = data.get('advantages', [])
    if advantages:
        for a in advantages:
            lines.append(f"- {a}")
    else:
        lines.append("- [待补充：列举有利于我方的事实、证据或法律依据]")
    lines.append("")

    lines.append("**我方劣势**：")
    disadvantages = data.get('disadvantages', [])
    if disadvantages:
        for d in disadvantages:
            lines.append(f"- {d}")
    else:
        lines.append("- [待补充：分析不利因素及应对策略]")
    lines.append("")

    lines.append("**综合评估**：")
    assessment = data.get('assessment', '[基于以上分析，对案件结果进行专业评估。刑事案件中，辩护目标包括：无罪辩护、罪轻辩护、量刑辩护、程序辩护等。]')
    lines.append(assessment)
    lines.append("")

    lines.append("## 三、律师服务方案")
    lines.append("")
    lines.append("### （一）服务目标")
    goals = data.get('goals', [
        f"1. 依法维护{name}的合法权益，确保其在刑事诉讼中的各项权利得到充分保障；",
        "2. 通过专业的法律分析和辩护策略，争取最有利的案件结果；",
        "3. 及时向家属反馈案件进展，提供专业、透明的法律服务。"
    ])
    for g in goals:
        lines.append(g)
    lines.append("")

    lines.append("### （二）服务阶段及内容")
    stages = data.get('stages', {
        "侦查阶段": "会见嫌疑人、了解案情、提供法律咨询、申请变更强制措施、提出法律意见。",
        "审查起诉阶段": "阅卷、调查取证、与检察官沟通、提交辩护意见、申请羁押必要性审查。",
        "审判阶段": "庭前准备、参加庭审、发表辩护意见、提交书面辩护词、上诉（如需要）。"
    })
    for stage, content in stages.items():
        lines.append(f"**{stage}**：{content}")
    lines.append("")

    lines.append("### （三）服务保障")
    lines.append("1. **专业团队**：由具有丰富刑事辩护经验的律师主办，团队协作；")
    lines.append("2. **及时沟通**：案件每取得重要进展，将在24小时内向家属通报；")
    lines.append("3. **规范流程**：严格遵循本所刑事辩护业务标准化流程，确保服务质量；")
    lines.append("4. **检索支持**：生成任何法律文书前，均通过元典、中国法律资源库及本地双库法规库等进行法规案例检索。")
    lines.append("")

    lines.append("> **免责声明**：本方案基于当前已知案情和法律规定提出，仅供委托参考，不构成对案件结果的承诺。")
    lines.append("")

    return "\n".join(lines)


def generate_consultation_report(data, research_summary=None):
    """生成咨询报告 Markdown"""
    name = data.get('name', '')
    crime = data.get('crime', '')
    crime_clean = crime.rstrip('罪') if crime else ''
    date_str = datetime.now().strftime('%Y年%m月%d日')

    lines = []
    lines.append("# 法律咨询报告")
    lines.append("")
    lines.append(f"**报告编号**：{data.get('report_no', 'CR-' + datetime.now().strftime('%Y%m%d') + '-001')}  **报告日期**：{date_str}")
    lines.append("")

    lines.append("## 一、客户基本情况")
    lines.append(data.get('client_info', f"客户{name}，因涉嫌{crime_clean}罪前来咨询，希望了解案件可能的法律后果及应对策略。"))
    lines.append("")

    lines.append("## 二、咨询问题梳理")
    lines.append("")
    questions = data.get('questions', {
        f"{crime_clean}罪的定罪标准与量刑范围": {
            "desc": f"客户希望了解{crime}的构成要件、立案标准以及可能面临的刑罚。",
            "answer": data.get('question_1_answer', '[待补充：基于检索结果进行专业解答]')
        },
        "辩护空间与策略": {
            "desc": "客户希望了解本案是否存在从轻、减轻或无罪辩护的空间。",
            "answer": data.get('question_2_answer', '[待补充：结合案情分析辩护策略]')
        }
    })
    for q_title, q_content in questions.items():
        lines.append(f"### （一）{q_title}")
        lines.append("")
        lines.append("**客户问题描述**：")
        lines.append(q_content.get('desc', ''))
        lines.append("")
        lines.append("**律师专业解答**：")
        lines.append(q_content.get('answer', ''))
        lines.append("")

    lines.append("## 三、证据收集清单")
    lines.append("")
    lines.append("| 证据类型 | 具体内容 | 操作提示 | 完成状态 |")
    lines.append("|---------|---------|---------|---------|")
    evidence_items = data.get('evidence_items', [
        ("主体身份证据", "身份证、户口本、工作证明", "确认被告人身份、职业、前科情况", "☐ 待完成"),
        ("到案经过证据", "抓获经过、自首/坦白材料", "核实到案方式，确认是否具有自首、坦白情节", "☐ 待完成"),
        ("犯罪事实证据", "指控证据清单、讯问笔录", "审查证据链是否完整、是否存在非法证据", "☐ 待完成"),
        ("量刑情节证据", "退赃材料、赔偿谅解协议、立功材料", "收集有利于量刑减轻的证据", "☐ 待完成"),
    ])
    for e in evidence_items:
        lines.append(f"| {e[0]} | {e[1]} | {e[2]} | {e[3]} |")
    lines.append("")

    lines.append("## 四、专业建议")
    lines.append("")
    lines.append("### （一）程序性保护策略")
    lines.append(data.get('protection_strategy', '[待补充：如申请取保候审、羁押必要性审查、非法证据排除等]'))
    lines.append("")

    lines.append("### （二）实体辩护策略")
    lines.append(data.get('defense_strategy', '[待补充：如罪轻辩护、量刑辩护、无罪辩护等具体策略]'))
    lines.append("")

    lines.append("### （三）风险提示")
    lines.append(data.get('risk_tips', '[待补充：提示客户注意的时间节点、配合事项及可能的不利后果]'))
    lines.append("")

    lines.append("## 五、后续工作建议")
    lines.append(data.get('follow_up', '[待补充：提出具体的后续工作安排和建议，如尽快委托、收集证据、会见等]'))
    lines.append("")

    return "\n".join(lines)


def generate_communication_report(data, research_summary=None):
    """生成客户沟通报告 Markdown"""
    name = data.get('name', '')
    crime = data.get('crime', '')
    crime_clean = crime.rstrip('罪') if crime else ''
    case_name = f"{name}涉嫌{crime_clean}罪一案" if name and crime_clean else data.get('case_name', '')
    date_str = datetime.now().strftime('%Y年%m月%d日')

    lines = []
    lines.append(f"# 【客户沟通报告】{case_name}")
    lines.append("")
    lines.append(f"**报告编号**：{data.get('report_no', 'CR-' + datetime.now().strftime('%Y%m%d') + '-001')}")
    lines.append(f"**报告类型**：{data.get('report_type', '进展汇报')}")
    lines.append(f"**整理日期**：{date_str}")
    lines.append(f"**保密等级**：客户共享")
    lines.append("")

    lines.append("## 一、基础信息")
    lines.append("")
    lines.append("### 1.1 会议基本信息")
    lines.append(f"- **沟通时间**：{data.get('meeting_time', '[待确认]')}")
    lines.append(f"- **沟通地点**：{data.get('meeting_location', '[待确认]')}")
    lines.append(f"- **沟通形式**：{data.get('meeting_format', '面谈/电话/视频会议')}")
    lines.append("")

    lines.append("### 1.2 参会人员")
    lines.append(f"- **客户方**：{data.get('client_reps', '[待确认]')}")
    lines.append(f"- **我方人员**：{data.get('lawyer_reps', '[待确认]')}")
    lines.append("")

    lines.append("### 1.3 会议背景")
    lines.append(f"- **案件阶段**：{data.get('case_stage', '[侦查/审查起诉/审判阶段]')}")
    lines.append(f"- **本次会议目的**：{data.get('meeting_purpose', '沟通案件进展，明确下一步工作计划')}")
    lines.append("")

    lines.append("## 二、客户核心诉求")
    lines.append("")
    lines.append("### 2.1 主要诉求")
    demands = data.get('demands', [
        f"1. **核心问题**：{crime}的定罪量刑问题及辩护策略；",
        "2. **期望结果**：争取最有利的案件结果（缓刑/轻判/不起诉/无罪）；",
        "3. **紧急程度**：高 - 涉及人身自由，需尽快采取行动。"
    ])
    for d in demands:
        lines.append(d)
    lines.append("")

    lines.append("### 2.2 客户立场")
    lines.append(f"- **坚持底线**：{data.get('client_bottom_line', '[待确认]')}")
    lines.append(f"- **可接受范围**：{data.get('client_acceptable', '[待确认]')}")
    lines.append("")

    lines.append("## 三、案件事实梳理")
    lines.append("")
    lines.append("### 3.1 时间线")
    lines.append("")
    lines.append("| 时间节点 | 关键事件 | 证据材料 | 重要程度 |")
    lines.append("|---------|---------|---------|---------|")
    timeline = data.get('timeline', [])
    if timeline:
        for t in timeline:
            lines.append(f"| {t.get('date','')} | {t.get('event','')} | {t.get('evidence','')} | {t.get('importance','⭐⭐⭐')} |")
    else:
        lines.append("| [待补充] | [待补充] | [待补充] | ⭐⭐⭐ |")
    lines.append("")

    lines.append("### 3.2 关键事实确认")
    lines.append("")
    lines.append("- **已确认事实**：")
    confirmed_facts = data.get('confirmed_facts', [])
    if confirmed_facts:
        for f in confirmed_facts:
            lines.append(f"  - {f}")
    else:
        lines.append("  - [待补充]")
    lines.append("")

    lines.append("## 四、法律分析")
    lines.append("")
    lines.append("### 4.1 法律关系认定")
    lines.append(f"- **基础法律关系**：被告人涉嫌{crime}的刑事法律关系；")
    lines.append("- **争议焦点**：[待补充：结合检索结果分析核心法律争议点]")
    lines.append("")

    lines.append("### 4.2 责任分析")
    lines.append("")
    lines.append("| 责任方 | 可能责任 | 法律依据 | 证明难度 |")
    lines.append("|-------|---------|---------|---------|")
    liability = data.get('liability_analysis', [])
    if liability:
        for l in liability:
            lines.append(f"| {l.get('party','')} | {l.get('liability','')} | {l.get('law','')} | {l.get('difficulty','')} |")
    else:
        lines.append(f"| {name} | {crime} | 刑法相关条文 | 中 |")
    lines.append("")

    lines.append("### 4.3 辩护可能性评估")
    lines.append("- **我方优势**：[待补充]")
    lines.append("- **我方劣势**：[待补充]")
    lines.append("- **综合评估**：[待补充]")
    lines.append("")

    lines.append("## 五、风险评估")
    lines.append("")
    lines.append("### 5.1 法律风险")
    lines.append("")
    lines.append("| 风险类型 | 风险等级 | 具体表现 | 应对措施 |")
    lines.append("|---------|---------|---------|---------|")
    risks = data.get('risks', [
        {"type": "实体风险", "level": "中", "desc": f"{crime}的定罪风险", "response": "从构成要件入手进行辩护"},
        {"type": "程序风险", "level": "低", "desc": "证据收集程序合法性质疑", "response": "申请非法证据排除"}
    ])
    for r in risks:
        lines.append(f"| {r.get('type','')} | {r.get('level','')} | {r.get('desc','')} | {r.get('response','')} |")
    lines.append("")

    lines.append("## 六、解决方案")
    lines.append("")
    lines.append("### 6.1 推荐方案")
    lines.append(data.get('recommended_solution', '[待补充：首选方案及推荐理由]'))
    lines.append("")

    lines.append("### 6.2 实施步骤")
    steps = data.get('steps', [
        "1. [待补充：步骤1]",
        "2. [待补充：步骤2]",
        "3. [待补充：步骤3]"
    ])
    for s in steps:
        lines.append(s)
    lines.append("")

    lines.append("## 七、行动计划")
    lines.append("")
    lines.append("### 7.1 紧急事项（48小时内）")
    urgent = data.get('urgent_tasks', [])
    if urgent:
        for t in urgent:
            lines.append(f"- {t}")
    else:
        lines.append("- [待补充]")
    lines.append("")

    lines.append("### 7.2 客户配合事项")
    lines.append("- **需要客户提供的材料**：[待补充]")
    lines.append("- **需要客户配合的行动**：[待补充]")
    lines.append("")

    lines.append("## 八、后续安排")
    lines.append(f"- **下次沟通**：{data.get('next_meeting', '[待确认]')}")
    lines.append("- **报告更新**：根据案件进展及时更新并向客户通报。")
    lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("**报告撰写人**：[律师姓名]")
    lines.append("**联系方式**：[电话/邮箱]")
    lines.append("")

    return "\n".join(lines)


def generate_service_proposal(data, research_summary=None):
    """生成法律服务建议书 Markdown"""
    name = data.get('name', '')
    crime = data.get('crime', '')
    client = data.get('client_name', name or '[客户名称]')

    lines = []
    lines.append("# 法律服务建议书")
    lines.append("")
    lines.append(f"感谢{client}给予的宝贵交流机会。通过与您的深入沟通，并结合对案件基础信息的初步分析，我们对本案的法律关系、争议焦点及未来走向有了更清晰的认识。")
    lines.append("")
    lines.append(f"本建议书旨在系统性梳理沟通的核心要点，并基于我们的专业判断，为您量身打造一套维护合法权益的综合性法律服务方案，以期助力您在刑事诉讼中取得最有利的结果。")
    lines.append("")

    lines.append("## 一、案件情况及需求分析")
    lines.append("")
    lines.append("### 1. 案件情况介绍")
    lines.append(f"- **当事人**：{client}")
    lines.append(f"- **涉嫌罪名**：{crime if crime else '[待确认]'}")
    lines.append(f"- **案件阶段**：{data.get('case_stage', '[侦查/审查起诉/审判阶段]')}")
    lines.append(f"- **法律现状**：{data.get('legal_status', '[待补充]')}")
    lines.append("")

    lines.append("### 2. 法律需求梳理")
    lines.append("")
    needs = data.get('needs', [
        "（1）程序权利保障：确保当事人在侦查、审查起诉、审判各阶段的合法权利得到充分保障；",
        "（2）实体辩护：从事实认定、证据审查、法律适用等角度争取最有利结果；",
        "（3）家属沟通：及时向家属通报案件进展，提供专业法律咨询。"
    ])
    for n in needs:
        lines.append(n)
    lines.append("")

    lines.append("## 二、法律服务方案建议")
    lines.append("")
    lines.append("基于以上分析，我们建议采取分阶段、专业化的方式，为您提供以下法律服务：")
    lines.append("")

    stages = data.get('stages', {
        "第一阶段：侦查阶段介入": [
            "及时会见当事人，了解案件第一手信息；",
            "提供法律咨询，指导当事人依法行使权利；",
            "申请变更强制措施（取保候审、监视居住等）。"
        ],
        "第二阶段：审查起诉阶段辩护": [
            "全面阅卷，梳理证据链，发现有利辩点；",
            "调查取证，收集有利于当事人的证据材料；",
            "提交辩护意见，与检察官充分沟通。"
        ],
        "第三阶段：审判阶段出庭辩护": [
            "制定庭审策略，准备发问提纲和质证意见；",
            "参加庭审，发表辩护意见；",
            "提交书面辩护词，争取最有利判决。"
        ]
    })
    for stage_title, stage_items in stages.items():
        lines.append(f"### {stage_title}")
        lines.append("")
        for item in stage_items:
            lines.append(f"- {item}")
        lines.append("")

    lines.append("## 三、结语")
    lines.append(data.get('conclusion', '刑事案件关乎人身自由与家庭幸福，选择专业、负责的律师团队至关重要。我们期待能与您携手，为您的合法权益保驾护航。'))
    lines.append("")

    return "\n".join(lines)


def generate_non_litigation_proposal(data, research_summary=None):
    """生成非诉服务方案 Markdown"""
    client = data.get('client_name', '[客户名称]')
    project = data.get('project_name', '[项目名称]')

    lines = []
    lines.append(f"# {project}非诉法律服务方案")
    lines.append("")
    lines.append("感谢您对北京天驰君泰（杭州）律师事务所的信任。我们的专业律师团队在非诉法律服务领域拥有丰富的实践经验。我们将基于您的业务发展需求，提供体系化、前瞻性的法律支持，为您的业务发展保驾护航。")
    lines.append("")

    lines.append("## 一、项目背景与核心需求")
    lines.append("")
    lines.append("### （一）项目背景")
    lines.append(data.get('project_background', '[描述客户的业务情况、发展阶段、行业特点以及启动本次法律服务项目的具体背景]'))
    lines.append("")

    lines.append("### （二）核心法律需求")
    lines.append(data.get('core_needs', '[明确客户希望通过本次法律服务解决的核心问题和达成的具体目标]'))
    lines.append("")

    lines.append("## 二、重点与难点分析")
    lines.append("")
    difficulties = data.get('difficulties', ['[待补充：详细分析其复杂性和重要性]'])
    for i, d in enumerate(difficulties, 1):
        lines.append(f"### （{chr(0x4e00 + i - 1)}）{d}")
        lines.append("")

    lines.append("## 三、法律服务与管理方案")
    lines.append("")
    lines.append("### （一）服务目标")
    lines.append(data.get('service_goals', '[明确本次非诉法律服务的具体目标]'))
    lines.append("")

    lines.append("### （二）服务内容与工作步骤")
    stages = data.get('stages', {
        "第一阶段：尽职调查与风险评估": "全面了解项目背景，识别潜在法律风险，出具风险评估报告。",
        "第二阶段：方案设计与文件起草": "根据尽职调查结果，设计合规方案，起草、修订相关法律文件。",
        "第三阶段：实施落地与持续跟进": "协助客户实施方案，提供培训支持，建立长期合规管理机制。"
    })
    for stage_title, stage_content in stages.items():
        lines.append(f"**{stage_title}**")
        lines.append(stage_content)
        lines.append("")

    lines.append("### （三）风险提示与应对策略")
    lines.append(data.get('risk_strategy', '[提示客户可能面临的内外部法律风险，并提供应对策略和防范建议]'))
    lines.append("")

    lines.append("## 四、服务团队与保障")
    lines.append("")
    lines.append("### （一）服务团队介绍")
    lines.append(data.get('team_intro', '[介绍负责本项目的律师团队成员及其专业背景和相关经验]'))
    lines.append("")

    lines.append("### （二）服务保障")
    lines.append("1. **专业团队**：由具有丰富非诉法律服务经验的律师主办；")
    lines.append("2. **质量控制**：建立项目质量复核机制，确保交付成果的专业水准；")
    lines.append("3. **及时响应**：对客户的紧急需求在24小时内作出响应；")
    lines.append("4. **保密承诺**：严格遵守律师执业保密义务，妥善保管客户资料。")
    lines.append("")

    return "\n".join(lines)


GENERATORS = {
    'litigation-proposal': generate_litigation_proposal,
    'consultation-report': generate_consultation_report,
    'communication-report': generate_communication_report,
    'service-proposal': generate_service_proposal,
    'non-litigation-proposal': generate_non_litigation_proposal,
}


def main():
    parser = argparse.ArgumentParser(description='法律服务文档生成器')
    parser.add_argument('--type', '-t', required=True,
                        choices=['litigation-proposal', 'consultation-report', 'communication-report',
                                 'service-proposal', 'non-litigation-proposal'],
                        help='文档类型')
    parser.add_argument('--name', '-n', help='嫌疑人/当事人姓名')
    parser.add_argument('--crime', '-c', help='涉嫌罪名')
    parser.add_argument('--case-dir', '-d', help='案件工作区路径')
    parser.add_argument('--input', '-i', help='输入数据文件路径（JSON格式）')
    parser.add_argument('--output', '-o', required=True, help='输出文档路径（支持 .md 或 .docx）')
    parser.add_argument('--no-research', action='store_true',
                        help='跳过前置法律检索（仅限非诉讼文档）')
    parser.add_argument('--queries', '-q', help='额外检索关键词（逗号分隔）')
    parser.add_argument('--judge', help='主审法官姓名（自动在文末插入庭审策略提示）')
    parser.add_argument('--judge-db', help='法官画像数据库路径')
    args = parser.parse_args()

    skill_path = get_skill_path()

    # 加载输入数据
    data = load_json(args.input) if args.input else {}
    if args.name:
        data['name'] = args.name
    if args.crime:
        data['crime'] = args.crime

    # 前置检索（诉讼相关文档默认执行）
    research_summary = None
    if not args.no_research and args.type in ('litigation-proposal', 'consultation-report', 'communication-report'):
        if args.name and args.crime and args.case_dir:
            print(f"正在执行前置法律检索（{args.crime}）...")
            research_summary = run_pre_generation_research(
                args.name, args.crime, args.case_dir, args.queries
            )
            if research_summary:
                report_path = research_summary.get('report_path', '')
                if report_path:
                    print(f"前置检索报告已保存: {report_path}")
        else:
            print("警告：未提供 name/crime/case-dir，跳过前置检索")

    # 生成 Markdown
    generator = GENERATORS[args.type]
    md_content = generator(data, research_summary)

    # 主审法官策略提示
    if args.judge:
        strategy_md = get_judge_strategy_section(args.judge, args.judge_db)
        if strategy_md:
            md_content += strategy_md
            print(f"已自动插入 {args.judge} 法官的庭审策略提示")

    output_path = Path(args.output).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 同时保存 Markdown
    md_path = output_path.with_suffix('.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md_content)
    print(f"✅ Markdown 已保存: {md_path}")

    # 如果输出路径是 .docx，则生成 Word
    if output_path.suffix.lower() == '.docx':
        doc_title_map = {
            'litigation-proposal': '审查起诉阶段法律意见书',
            'consultation-report': '法律咨询报告',
            'communication-report': '客户沟通报告',
            'service-proposal': '法律服务建议书',
            'non-litigation-proposal': '非诉法律服务方案',
        }
        success = save_word_report(md_content, output_path,
            doc_title=doc_title_map[args.type],
            suspect_name=data.get('name', ''),
            crime_name=data.get('crime', '')
        )
        if success:
            print(f"✅ Word 已保存: {output_path}")
        else:
            print("⚠️ Word 生成失败，仅保存了 Markdown")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n操作已取消")
        sys.exit(130)
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)
