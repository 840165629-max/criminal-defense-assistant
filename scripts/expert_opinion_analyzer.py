#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
鉴定意见专项审查分析器
对司法鉴定意见进行结构化提取与自动审查，包括：
- 鉴定机构/鉴定人资质核查
- 鉴定方法有效性核查
- 检材保管链完整性核查
- 鉴定过程与结论的逻辑跳跃检测
输出：Markdown审查报告
"""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


# 内置：已废止或高风险鉴定方法关键词
REVOKED_METHODS = [
    "已废止", "已淘汰", "旧标准", "原标准", "GB/T 18566-2001",
    "GA/T 1147-2014",  # 示例：旧版酒精检测标准
]

# 内置：常见无资质机构关键词（黑名单示例）
BLACKLIST_INSTITUTIONS = [
    "咨询公司", "信息公司", "科技公司", "贸易公司", "中介公司",
    "检测中心（无资质）", "民间鉴定", "私刻印章"
]

# 检材保管链高风险空白期阈值（小时）
CUSTODY_GAP_THRESHOLD = 72


def _normalize_datetime(text):
    """通用日期时间解析"""
    text = str(text).strip()
    patterns = [
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2})时\s*(\d{1,2})分", 5),
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*(\d{1,2}):(\d{2})", 5),
        (r"(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})", 5),
        (r"(\d{4})/(\d{2})/(\d{2})\s+(\d{2}):(\d{2})", 5),
        (r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日", 3),
        (r"(\d{4})-(\d{2})-(\d{2})", 3),
        (r"(\d{4})/(\d{2})/(\d{2})", 3),
    ]
    for pattern, groups in patterns:
        m = re.search(pattern, text)
        if m:
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if groups >= 5:
                hour, minute = int(m.group(4)), int(m.group(5))
            else:
                hour, minute = 0, 0
            try:
                return datetime(year, month, day, hour, minute)
            except ValueError:
                continue
    return None


# =============================================================================
# 信息提取
# =============================================================================

def extract_expert_info(text):
    """从鉴定意见OCR文本中提取关键信息"""
    info = {
        "institution": "",
        "experts": [],
        "license_numbers": [],
        "methods": [],
        "material_extraction_date": None,
        "material_submission_date": None,
        "opinion_date": None,
        "conclusion": "",
        "process_text": "",
    }
    
    # 鉴定机构（通常在标题或抬头）
    inst_patterns = [
        r"(?:鉴定机构|机构名称)[:：\s]*([^\n]{3,40})",
        r"([^\n]{2,30}(?:司法鉴定中心|司法鉴定所|检验中心|检测中心|鉴定中心))",
    ]
    for pat in inst_patterns:
        m = re.search(pat, text[:500])
        if m:
            info["institution"] = m.group(1).strip()
            break
    # 兜底：扫描前10行，找包含机构后缀的最长匹配
    if not info["institution"]:
        for line in text[:500].split("\n"):
            line = line.strip()
            m = re.search(r"([^\s]{2,30}(?:司法鉴定中心|司法鉴定所|检验中心|检测中心|鉴定中心))", line)
            if m:
                info["institution"] = m.group(1).strip()
                break
    
    # 鉴定人
    expert_match = re.search(r"(?:鉴定人|鉴定工程师|主检法医师)[:：\s]*([^\n]{2,30})", text)
    if expert_match:
        names_str = expert_match.group(1)
        names = re.split(r"[,，、/\\\s]+", names_str)
        info["experts"] = list(dict.fromkeys([n.strip() for n in names if 2 <= len(n.strip()) <= 4]))
    
    # 执业证号
    license_matches = re.findall(r"(?:执业证号|资格证书号|证号)[:：\s]*([A-Za-z0-9\-]{5,30})", text)
    info["license_numbers"] = license_matches
    
    # 鉴定方法/标准
    method_patterns = [
        r"(?:鉴定方法|检验方法|检测方法|依据标准|参照标准)[:：\s]*([^\n。]{3,100})",
        r"(?:GB/T?\s*\d+[\-\.\d]*)",
        r"(?:GA/T?\s*\d+[\-\.\d]*)",
        r"(?:SF/Z?\s*JD\d+[\-\.\d]*)",
    ]
    for pat in method_patterns:
        for m in re.finditer(pat, text):
            method = m.group(1).strip() if m.lastindex else m.group(0)
            if method and method not in info["methods"]:
                info["methods"].append(method)
    
    # 检材提取时间
    m = re.search(r"(?:检材|样本|材料)(?:提取|采集|收取)时间?[:：\s]*(\d{4}年\d{1,2}月\d{1,2}日)", text)
    if not m:
        m = re.search(r"(?:检材|样本|材料).*?(?:提取|采集|收取)[:：\s]*(\d{4}年\d{1,2}月\d{1,2}日)", text)
    if m:
        info["material_extraction_date"] = _normalize_datetime(m.group(1))
    
    # 送检时间
    m = re.search(r"(?:送检|提交鉴定|受理)日期?[:：\s]*(\d{4}年\d{1,2}月\d{1,2}日)", text)
    if not m:
        m = re.search(r"(?:送检|提交鉴定)时间?[:：\s]*(\d{4}年\d{1,2}月\d{1,2}日)", text)
    if m:
        info["material_submission_date"] = _normalize_datetime(m.group(1))
    
    # 鉴定意见出具日期
    m = re.search(r"(?:鉴定日期|出具日期|完成日期|鉴定意见出具)[:：\s]*(\d{4}年\d{1,2}月\d{1,2}日)", text)
    if m:
        info["opinion_date"] = _normalize_datetime(m.group(1))
    
    # 鉴定结论（通常出现在"鉴定意见"之后）
    conc_patterns = [
        r"(?:鉴定意见|检验意见|检测结论|分析意见)[:：\s]*([^\n]{2,300})",
        r"(?:综上所述|综上分析).*?([一-龥]{2,300})。",
    ]
    for pat in conc_patterns:
        m = re.search(pat, text)
        if m:
            info["conclusion"] = m.group(1).strip()
            break
    
    # 鉴定过程文本（中间部分）
    process_start = text.find("鉴定过程")
    if process_start == -1:
        process_start = text.find("检验过程")
    if process_start == -1:
        process_start = text.find("分析说明")
    
    if process_start != -1:
        process_end = text.find("鉴定意见", process_start)
        if process_end == -1:
            process_end = len(text)
        info["process_text"] = text[process_start:process_end].strip()
    
    return info


# =============================================================================
# 审查规则
# =============================================================================

def check_qualification(info, custom_blacklist=None):
    """资质审查"""
    issues = []
    blacklist = set(BLACKLIST_INSTITUTIONS + (custom_blacklist or []))
    
    inst = info.get("institution", "")
    if inst:
        for bad in blacklist:
            if bad in inst:
                issues.append({
                    "level": "error",
                    "type": "鉴定机构无资质",
                    "message": f"鉴定机构名称'{inst}'包含高风险关键词'{bad}'，可能存在无资质或超范围鉴定问题"
                })
                break
        # 如果没有鉴定人
        if not info.get("experts"):
            issues.append({
                "level": "warning",
                "type": "鉴定人信息缺失",
                "message": f"未能从鉴定意见中提取到鉴定人姓名，建议核查是否存在代签或签名遗漏"
            })
        # 如果没有证号
        if not info.get("license_numbers"):
            issues.append({
                "level": "warning",
                "type": "鉴定资质信息缺失",
                "message": "未能提取到鉴定人执业证号或资质证书号，建议核查鉴定人是否具备合法资质"
            })
    
    return issues


def check_method_validity(info):
    """鉴定方法有效性审查"""
    issues = []
    methods_text = " ".join(info.get("methods", []))
    
    for revoked in REVOKED_METHODS:
        if revoked in methods_text or revoked in REVOKED_METHODS:
            # 精确匹配关键词
            if revoked in methods_text:
                issues.append({
                    "level": "error",
                    "type": "鉴定方法已废止",
                    "message": f"鉴定方法中提及'{revoked}'，属于已废止或高风险方法"
                })
    
    # 通用标准更新检查（示例）
    deprecated_keywords = ["旧标准", "原方法", "已淘汰技术", "非现行标准"]
    for kw in deprecated_keywords:
        if kw in methods_text:
            issues.append({
                "level": "warning",
                "type": "鉴定方法存疑",
                "message": f"鉴定方法描述中出现'{kw}'，建议核查是否为现行有效标准"
            })
    
    return issues


def check_chain_of_custody(info):
    """检材保管链审查"""
    issues = []
    extract_dt = info.get("material_extraction_date")
    submit_dt = info.get("material_submission_date")
    opinion_dt = info.get("opinion_date")
    
    if extract_dt and submit_dt:
        gap = (submit_dt - extract_dt).total_seconds() / 3600
        if gap > CUSTODY_GAP_THRESHOLD:
            issues.append({
                "level": "warning",
                "type": "检材保管链断裂",
                "message": f"检材提取时间（{extract_dt.strftime('%Y-%m-%d')}）与送检时间（{submit_dt.strftime('%Y-%m-%d')}）间隔约{gap/24:.1f}天，存在保管空白期，无法排除污染、变质可能"
            })
        elif gap < 0:
            issues.append({
                "level": "error",
                "type": "检材保管链时序倒置",
                "message": f"送检时间（{submit_dt.strftime('%Y-%m-%d')}）早于提取时间（{extract_dt.strftime('%Y-%m-%d')}），明显不符合逻辑"
            })
    
    if submit_dt and opinion_dt:
        gap2 = (opinion_dt - submit_dt).total_seconds() / 3600
        if gap2 < 0:
            issues.append({
                "level": "error",
                "type": "鉴定日期时序倒置",
                "message": f"鉴定意见出具日期（{opinion_dt.strftime('%Y-%m-%d')}）早于送检日期（{submit_dt.strftime('%Y-%m-%d')}），存在时间倒签可能"
            })
    
    return issues


def check_logical_gap(info):
    """鉴定逻辑跳跃检测"""
    issues = []
    process = info.get("process_text", "")
    conclusion = info.get("conclusion", "")
    
    if not process:
        issues.append({
            "level": "warning",
            "type": "鉴定逻辑跳跃",
            "message": "鉴定意见中缺少鉴定过程或分析说明的描述，鉴定结论缺乏推导依据"
        })
        return issues
    
    if not conclusion:
        return issues
    
    # 简单规则：如果结论中包含强烈的定性词汇，但过程中缺少对应的关键数据描述
    strong_conclusions = ["构成", "属于", "系", "即为", "应认定为"]
    has_strong_conclusion = any(sc in conclusion for sc in strong_conclusions)
    
    # 过程中是否包含数据分析、计算、比较等推导性描述
    derivation_keywords = ["计算", "检测值为", "含量为", "比例为", "图谱显示", "数据为", "测定结果为", "测量值为"]
    has_derivation = any(dk in process for dk in derivation_keywords)
    
    if has_strong_conclusion and not has_derivation:
        issues.append({
            "level": "warning",
            "type": "鉴定逻辑跳跃",
            "message": "鉴定结论使用了强烈的定性表述，但鉴定过程中缺乏具体数据、计算或分析推导的描述，结论与过程之间存在逻辑断层"
        })
    
    # 另一个规则：结论中出现了具体数值，但过程中没有
    numbers_in_conclusion = set(re.findall(r"\d+\.?\d*%?", conclusion))
    numbers_in_process = set(re.findall(r"\d+\.?\d*%?", process))
    # 如果结论有百分比/具体数值而过程完全没有数字，也是跳跃
    if numbers_in_conclusion and not numbers_in_process:
        issues.append({
            "level": "warning",
            "type": "鉴定逻辑跳跃",
            "message": "鉴定结论包含具体数值或比例，但鉴定过程描述中未出现任何检测数据或计算依据，缺乏推导基础"
        })
    
    return issues


def analyze_expert_opinion(text, filename="", custom_blacklist=None):
    """综合分析单份鉴定意见"""
    info = extract_expert_info(text)
    issues = []
    issues.extend(check_qualification(info, custom_blacklist))
    issues.extend(check_method_validity(info))
    issues.extend(check_chain_of_custody(info))
    issues.extend(check_logical_gap(info))
    return {"filename": filename, "info": info, "issues": issues}


# =============================================================================
# 报告生成
# =============================================================================

def generate_markdown_report(analyses, output_path):
    """生成Markdown审查报告"""
    lines = []
    lines.append("# 鉴定意见专项审查报告\n")
    lines.append(f"**审查份数**：{len(analyses)}\n")
    
    total_errors = sum(1 for a in analyses for i in a["issues"] if i["level"] == "error")
    total_warnings = sum(1 for a in analyses for i in a["issues"] if i["level"] == "warning")
    lines.append(f"**发现问题**：🔴 {total_errors} 条，🟡 {total_warnings} 条\n")
    
    for idx, analysis in enumerate(analyses, 1):
        info = analysis["info"]
        issues = analysis["issues"]
        lines.append(f"## {idx}. {analysis['filename'] or '未命名鉴定意见'}\n")
        
        lines.append("**基础信息**")
        lines.append(f"- 鉴定机构：{info['institution'] or '未提取'}")
        lines.append(f"- 鉴定人：{'、'.join(info['experts']) if info['experts'] else '未提取'}")
        lines.append(f"- 资质证号：{'、'.join(info['license_numbers']) if info['license_numbers'] else '未提取'}")
        lines.append(f"- 鉴定方法/标准：{'；'.join(info['methods']) if info['methods'] else '未提取'}")
        ext = info['material_extraction_date']
        sub = info['material_submission_date']
        op = info['opinion_date']
        lines.append(f"- 检材提取：{ext.strftime('%Y-%m-%d') if ext else '未提取'}")
        lines.append(f"- 送检/受理：{sub.strftime('%Y-%m-%d') if sub else '未提取'}")
        lines.append(f"- 鉴定出具：{op.strftime('%Y-%m-%d') if op else '未提取'}")
        lines.append("")
        
        if issues:
            lines.append("**审查意见**")
            for issue in issues:
                icon = "🔴" if issue["level"] == "error" else "🟡"
                lines.append(f"- {icon} **{issue['type']}**：{issue['message']}")
            lines.append("")
        else:
            lines.append("✅ 未发现明显问题\n")
    
    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return output_path


def process_directory(input_dir, output_path=None):
    """批量处理目录中的鉴定意见文本"""
    input_dir = Path(input_dir)
    if output_path is None:
        output_path = input_dir / "鉴定意见审查报告.md"
    
    analyses = []
    for f in sorted(input_dir.rglob("*.txt")) + sorted(input_dir.rglob("*.md")):
        text = f.read_text(encoding="utf-8")
        # 筛选鉴定意见文件
        if not any(k in text[:1500] for k in ["鉴定", "司法鉴定", "鉴定意见", "检验报告", "检测结论"]):
            continue
        analysis = analyze_expert_opinion(text, filename=str(f.relative_to(input_dir)))
        analyses.append(analysis)
    
    md_output = Path(output_path).with_suffix(".md")
    md_content = generate_markdown_report(analyses, str(md_output))
    save_word_report(md_content, output_path)
    return str(md_output), analyses


def main():
    parser = argparse.ArgumentParser(description="鉴定意见专项审查分析器")
    parser.add_argument("input", help="输入目录或单个鉴定意见文本文件")
    parser.add_argument("-o", "--output", help="输出Markdown报告路径")
    parser.add_argument("--blacklist", help="自定义机构黑名单JSON文件路径（字符串列表）")
    args = parser.parse_args()
    
    custom_blacklist = None
    if args.blacklist:
        custom_blacklist = json.loads(Path(args.blacklist).read_text(encoding="utf-8"))
    
    input_path = Path(args.input)
    if input_path.is_dir():
        output_path, analyses = process_directory(input_path, args.output)
    else:
        text = input_path.read_text(encoding="utf-8")
        analysis = analyze_expert_opinion(text, filename=input_path.name, custom_blacklist=custom_blacklist)
        output_path = args.output or (input_path.parent / f"{input_path.stem}_审查报告.docx")
        md_output = Path(output_path).with_suffix(".md")
        md_content = generate_markdown_report([analysis], str(md_output))
        save_word_report(md_content, output_path)
    
    print(f"鉴定意见审查报告已生成：{output_path}")


if __name__ == "__main__":
    main()
