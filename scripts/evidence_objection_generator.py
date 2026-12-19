#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
阅卷异议点→质证意见自动生成器
根据证据审查中发现的程序违法、事实矛盾、关联性缺失等问题，
自动生成可直接写入质证意见书的标准化质证段落。
"""

import argparse
import json
import re
import sys
from pathlib import Path
from collections import defaultdict


# =============================================================================
# 质证意见模板库
# =============================================================================

def get_judge_strategy_section(judge_name, db_path=None):
    """根据法官画像生成庭审策略提示章节（Markdown）"""
    try:
        skill_path = Path(__file__).parent.parent / 'scripts'
        sys.path.insert(0, str(skill_path))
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


OBJECTION_TEMPLATES = {
    # 讯问笔录类
    "侦查人员时间冲突": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "笔录记载{detail}，但同一侦查人员在同一时段出现在其他笔录中，"
            "存在明显的时空冲突，无法排除伪造、代签或同一时间制作多份笔录的可能，"
            "严重违反《公安机关办理刑事案件程序规定》关于讯问程序的基本要求，"
            "该份笔录的制作过程存在重大程序瑕疵，真实性、合法性均无法保障。"
        )
    },
    "被讯问人时间冲突": {
        "category": "真实性",
        "template": (
            "对该份{evidence_type}的**真实性**持有异议。"
            "{detail}，而被讯问人在同一时段还存在另一份讯问/询问笔录，"
            "同一人在同一时段接受两次讯问在物理上不可能实现，"
            "足以说明该份笔录存在事后补做、提前打印或时间倒签的问题，"
            "不能作为认定案件事实的依据。"
        )
    },
    "讯问地点非法": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "讯问地点为{detail}，不属于《刑事诉讼法》第118条及《公安机关办理刑事案件程序规定》"
            "规定的法定讯问场所（看守所、公安机关执法办案区等）。"
            "在非羁押场所且无合法说明的情况下进行讯问，极易发生刑讯逼供、诱供等非法取证情形，"
            "该供述的收集程序严重违法，应当依法予以排除。"
        )
    },
    "疲劳审讯": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "单次讯问时长约为{detail}，已明显超出合理限度，属于疲劳审讯。"
            "根据《刑事诉讼法》及相关司法解释，采用疲劳审讯等变相肉刑手段收集的犯罪嫌疑人供述，"
            "应当认定为非法证据，依法予以排除。"
        )
    },
    "连续讯问超24小时": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "单次讯问时长约为{detail}，严重超出法定合理时限，涉嫌连续讯问、变相拘禁。"
            "该供述系在严重侵犯犯罪嫌疑人人身权利的情况下取得，"
            "属于《刑事诉讼法》第56条规定的非法证据，应当予以排除。"
        )
    },
    # 时空/程序类通用
    "同一主体空间冲突": {
        "category": "真实性",
        "template": (
            "对涉及{subject}的相关证据的**真实性**持有异议。"
            "{detail}，同一人在同一时段出现在两个不同地点，"
            "明显与客观事实不符，相关证据存在伪造、虚假或时间记载错误的可能，"
            "不能作为定案依据。"
        )
    },
    "时序倒置": {
        "category": "合法性",
        "template": (
            "对案件程序文书的**合法性**持有异议。"
            "{detail}，严重违反刑事诉讼程序的正常时序，"
            "说明相关程序文书存在事后补做、时间倒签或程序造假的可能，"
            "基于此形成的后续证据均存在合法性瑕疵。"
        )
    },
    "首次讯问程序存疑": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "{detail}，违反《刑事诉讼法》第85条、第119条关于拘留后及时讯问及传唤时限的规定，"
            "存在先讯后拘、先讯后传或以拘代侦的嫌疑，该供述的取得程序严重违法，"
            "不能排除系非法取证所得，建议依法予以排除。"
        )
    },
    # 鉴定意见类
    "鉴定机构无资质": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "鉴定机构{detail}不具备相关鉴定资质，"
            "根据《刑事诉讼法》第146条及《最高人民法院关于适用〈刑事诉讼法〉的解释》第97条，"
            "鉴定机构不具备法定资质的，其出具的鉴定意见不得作为定案根据。"
        )
    },
    "鉴定方法已废止": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**科学性/合法性**持有异议。"
            "鉴定所采用的{detail}方法已经废止或被新标准替代，"
            "鉴定依据不合法、不科学，所得结论缺乏可靠性，不能作为定案依据。"
        )
    },
    "检材保管链断裂": {
        "category": "真实性",
        "template": (
            "对该份{evidence_type}的**真实性**持有异议。"
            "{detail}，检材的提取、保管、送检过程存在时间空白期，"
            "无法保证检材在流转过程中未被污染、调换或变质，"
            "鉴定意见所依据的检材来源不明，鉴定结论的真实性和可靠性均存在重大疑问。"
        )
    },
    "鉴定逻辑跳跃": {
        "category": "真实性",
        "template": (
            "对该份{evidence_type}的**真实性/科学性**持有异议。"
            "鉴定过程描述与最终结论之间存在逻辑跳跃，{detail}，"
            "缺乏必要的分析论证和推导过程，鉴定意见缺乏科学依据，"
            "不能排除其他合理可能，不能作为定案根据。"
        )
    },
    # 通用质证
    "孤证": {
        "category": "证明力",
        "template": (
            "对该份{evidence_type}的**证明力**提出异议。"
            "该证据系孤证，无其他证据相互印证，"
            "根据《刑事诉讼法》第55条，只有被告人供述，没有其他证据的，不能认定被告人有罪和处以刑罚，"
            "该证据不足以证明指控事实。"
        )
    },
    "与客观证据矛盾": {
        "category": "真实性",
        "template": (
            "对该份{evidence_type}的**真实性**持有异议。"
            "该证据内容与在案客观证据（{detail}）存在明显矛盾，"
            "在矛盾未能得到合理解释或排除之前，该证据的真实性存疑，不能作为定案依据。"
        )
    },
    "关联性不足": {
        "category": "关联性",
        "template": (
            "对该份{evidence_type}的**关联性**持有异议。"
            "该证据内容与本案待证事实之间缺乏直接关联，"
            "不能证明指控的犯罪事实，亦不能作为量刑情节的依据，建议不予采信。"
        )
    },
    "取证程序违法": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "{detail}，取证程序存在明显违法，"
            "根据《刑事诉讼法》第56条及相关司法解释，通过非法方法收集的证据应当依法排除或补正，"
            "在未能作出合理解释或补正之前，该证据不应作为定案根据。"
        )
    },
    "证据形式瑕疵": {
        "category": "合法性",
        "template": (
            "对该份{evidence_type}的**合法性**持有异议。"
            "该证据在形式上存在{detail}等瑕疵，"
            "不符合法定证据形式要求，真实性无法核实，不能作为定案依据。"
        )
    },
}


# =============================================================================
# 生成器核心
# =============================================================================

class EvidenceObjectionGenerator:
    """质证意见生成器"""
    
    def __init__(self):
        self.templates = OBJECTION_TEMPLATES
    
    def generate_objection(self, evidence_type, evidence_name, issue_type, detail="", subject=""):
        """针对单个异议点生成质证段落"""
        tmpl = self.templates.get(issue_type)
        if not tmpl:
            return f"对{evidence_name}（{evidence_type}）持有异议：{detail}"
        
        paragraph = tmpl["template"].format(
            evidence_type=evidence_type,
            detail=detail,
            subject=subject or "当事人"
        )
        return {
            "category": tmpl["category"],
            "issue_type": issue_type,
            "evidence_name": evidence_name,
            "paragraph": paragraph
        }
    
    def generate_objections(self, evidence_item):
        """根据证据项中的多个异议标签批量生成"""
        results = []
        evidence_type = evidence_item.get("evidence_type", "证据")
        evidence_name = evidence_item.get("evidence_name", "未命名证据")
        subject = evidence_item.get("subject", "")
        issues = evidence_item.get("issues", [])
        
        for issue in issues:
            issue_type = issue.get("type", "")
            detail = issue.get("detail", "")
            obj = self.generate_objection(evidence_type, evidence_name, issue_type, detail, subject)
            results.append(obj)
        return results
    
    def generate_full_document(self, evidence_items, doc_title="质证意见"):
        """生成完整质证意见书Markdown"""
        lines = [f"# {doc_title}\n"]
        
        # 按证据分组
        all_objections = []
        for item in evidence_items:
            objs = self.generate_objections(item)
            all_objections.extend(objs)
        
        # 按异议类别分组输出（合法性→真实性→关联性→证明力）
        category_order = ["合法性", "真实性", "关联性", "证明力", "科学性/合法性"]
        grouped = defaultdict(list)
        for obj in all_objections:
            grouped[obj["category"]].append(obj)
        
        for cat in category_order:
            if cat not in grouped:
                continue
            lines.append(f"## 一、对证据{cat}的异议\n")
            for obj in grouped[cat]:
                lines.append(f"### {obj['evidence_name']}")
                lines.append(f"**异议类型**：{obj['issue_type']}  ")
                lines.append(f"{obj['paragraph']}\n")
        
        return "\n".join(lines)


# =============================================================================
# 自动映射：从其他分析器结果转换
# =============================================================================

def convert_from_interrogation_issues(records, issues):
    """将interrogation_analyzer的分析结果转换为证据异议项"""
    evidence_items = []
    
    # 按笔录来源分组问题
    source_issues = defaultdict(list)
    for issue in issues:
        src = issue.get("record") or issue.get("type", "未知")
        source_issues[src].append(issue)
    
    # 冲突类问题（不绑定单一笔录）单独处理
    conflict_items = []
    for src, src_is in source_issues.items():
        record_info = next((r for r in records if r["source"] == src), {})
        ev_name = f"{record_info.get('type','笔录')}（{src}）"
        issues_list = []
        for i in src_is:
            if "type" in i:
                # 冲突类问题，单独生成
                if i["type"] in ("侦查人员时间冲突", "被讯问人时间冲突"):
                    conflict_items.append({
                        "evidence_type": record_info.get("type", "笔录"),
                        "evidence_name": ev_name,
                        "subject": record_info.get("subject", ""),
                        "issues": [{"type": i["type"], "detail": i["message"]}]
                    })
                else:
                    issues_list.append({"type": map_issue_type(i), "detail": i["message"]})
            else:
                issues_list.append({"type": map_issue_type(i), "detail": i["message"]})
        
        if issues_list:
            evidence_items.append({
                "evidence_type": record_info.get("type", "笔录"),
                "evidence_name": ev_name,
                "subject": record_info.get("subject", ""),
                "issues": issues_list
            })
    
    evidence_items.extend(conflict_items)
    return evidence_items


def map_issue_type(issue):
    """将分析器的问题映射到模板类型"""
    msg = issue.get("message", "")
    itype = issue.get("type", "")
    
    if itype in ("侦查人员时间冲突", "被讯问人时间冲突"):
        return itype
    if "宾馆" in msg or "车里" in msg or "不属于法定讯问场所" in msg:
        return "讯问地点非法"
    m_hours = re.search(r"时长约([\d\.]+)\s*小时", msg)
    hour_val = float(m_hours.group(1)) if m_hours else 0
    if "严重超出合理范围" in msg or "连续讯问/非法拘禁" in msg or hour_val >= 24:
        return "连续讯问超24小时"
    if "疲劳审讯" in msg or (hour_val >= 12 and hour_val < 24):
        return "疲劳审讯"
    if "时序倒置" in itype:
        return "时序倒置"
    if "首次讯问程序存疑" in itype:
        return "首次讯问程序存疑"
    if "同一主体空间冲突" in itype:
        return "同一主体空间冲突"
    if "鉴定机构" in msg and "资质" in msg:
        return "鉴定机构无资质"
    if "鉴定方法" in msg and "废止" in msg:
        return "鉴定方法已废止"
    if "检材" in msg and ("保管" in msg or "空白期" in msg):
        return "检材保管链断裂"
    if "逻辑跳跃" in msg:
        return "鉴定逻辑跳跃"
    return "取证程序违法"


def convert_from_timeline_issues(events, issues):
    """将case_timeline_analyzer的分析结果转换为证据异议项"""
    evidence_items = []
    for issue in issues:
        itype = issue.get("type", "")
        if itype == "同一主体空间冲突":
            evidence_items.append({
                "evidence_type": "多份证据",
                "evidence_name": "时空一致性审查",
                "subject": "",
                "issues": [{"type": "同一主体空间冲突", "detail": issue["message"]}]
            })
        elif itype == "时序倒置":
            evidence_items.append({
                "evidence_type": "程序文书",
                "evidence_name": "强制措施文书",
                "subject": "",
                "issues": [{"type": "时序倒置", "detail": issue["message"]}]
            })
        elif itype == "首次讯问程序存疑":
            # 尝试从message中提取主体
            msg = issue["message"]
            subject = ""
            m = re.search(r"'([^']+)'", msg)
            if m:
                subject = m.group(1)
            evidence_items.append({
                "evidence_type": "讯问笔录",
                "evidence_name": f"{subject}首次讯问笔录" if subject else "首次讯问笔录",
                "subject": subject,
                "issues": [{"type": "首次讯问程序存疑", "detail": issue["message"]}]
            })
    return evidence_items


# =============================================================================
# CLI / 批量处理
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="阅卷异议点→质证意见自动生成器")
    parser.add_argument("--interrogation-report", help="讯问笔录审查报告Markdown路径（供自动映射）")
    parser.add_argument("--timeline-report", help="时间轴审查报告Markdown路径（供自动映射）")
    parser.add_argument("--input-json", help="手动输入的证据异议JSON文件路径")
    parser.add_argument("-o", "--output", required=True, help="输出质证意见书Markdown路径")
    parser.add_argument("--judge", help="主审法官姓名（自动在文末插入庭审策略提示）")
    parser.add_argument("--judge-db", help="法官画像数据库路径")
    args = parser.parse_args()
    
    generator = EvidenceObjectionGenerator()
    all_items = []
    
    if args.input_json:
        data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
        all_items.extend(data if isinstance(data, list) else [data])
    
    # 如果提供了其他分析器报告，需要解析（简化版：此处仅支持直接传入JSON，
    # 实际使用时可通过 import 直接调用 convert_from_interrogation_issues）
    
    markdown = generator.generate_full_document(all_items, doc_title="质证意见")

    if args.judge:
        strategy_md = get_judge_strategy_section(args.judge, args.judge_db)
        if strategy_md:
            markdown += strategy_md
            print(f"已自动插入 {args.judge} 法官的庭审策略提示")

    Path(args.output).write_text(markdown, encoding="utf-8")
    print(f"质证意见书已生成：{args.output}")


if __name__ == "__main__":
    main()
