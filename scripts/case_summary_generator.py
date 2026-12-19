#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能阅卷摘要生成脚本
读取案件目录下的Markdown/文本文件，自动提取案件核心要素并生成摘要
"""

import argparse
import re
import sys
from pathlib import Path
from datetime import datetime


def extract_case_info(text):
    """提取案件基本信息"""
    info = {}
    
    # 嫌疑人姓名
    name_patterns = [
        r'嫌疑人[：:]\s*([^\n，。 ]{2,4})',
        r'犯罪嫌疑人[：:]\s*([^\n，。 ]{2,4})',
        r'被告人[：:]\s*([^\n，。 ]{2,4})',
        r'当事人[：:]\s*([^\n，。 ]{2,4})',
    ]
    for pattern in name_patterns:
        match = re.search(pattern, text)
        if match:
            info['suspect_name'] = match.group(1)
            break
    
    # 罪名
    crime_patterns = [
        r'涉嫌([^罪]{2,10}罪)',
        r'涉嫌[犯]{0,1}([^罪]{2,10}罪)',
        r'([^罪]{2,10}罪)一案',
    ]
    for pattern in crime_patterns:
        match = re.search(pattern, text)
        if match:
            info['crime_name'] = match.group(1)
            break
    
    # 办案机关
    org_patterns = [
        r'([^\n]{2,20}(?:公安局|公安分局|派出所))',
        r'([^\n]{2,20}(?:人民检察院|检察院))',
        r'([^\n]{2,20}(?:人民法院|法院))',
    ]
    for pattern in org_patterns:
        match = re.search(pattern, text)
        if match:
            info['handling_org'] = match.group(1).strip()
            break
    
    # 案件阶段
    stage_patterns = [
        r'(侦查阶段|审查起诉阶段|审判阶段|一审|二审|再审|执行阶段)',
    ]
    for pattern in stage_patterns:
        match = re.search(pattern, text)
        if match:
            info['case_stage'] = match.group(1)
            break
    
    return info


def extract_timeline(text):
    """提取时间轴信息"""
    timeline = []
    
    # 匹配日期格式：2024年1月5日、2024.1.5、2024-01-05 等
    date_patterns = [
        r'(\d{4}年\d{1,2}月\d{1,2}日)[，,。\.\s]*([^\n]{5,200})',
        r'(\d{4}\.\d{1,2}\.\d{1,2})[，,。\.\s]*([^\n]{5,200})',
        r'(\d{4}-\d{2}-\d{2})[，,。\.\s]*([^\n]{5,200})',
    ]
    
    for pattern in date_patterns:
        for match in re.finditer(pattern, text):
            date_str = match.group(1)
            event = match.group(2).strip()
            # 过滤过短的
            if len(event) < 5:
                continue
            # 去重
            if not any(t['date'] == date_str and t['event'][:20] == event[:20] for t in timeline):
                timeline.append({'date': date_str, 'event': event})
    
    # 按日期排序
    timeline.sort(key=lambda x: x['date'])
    return timeline[:30]  # 最多30条


def extract_evidence(text):
    """提取关键证据"""
    evidence_list = []
    
    evidence_keywords = [
        '供述', '证言', '笔录', '鉴定意见', '勘验笔录', '检查笔录',
        '书证', '物证', '电子数据', '视听资料', '银行流水', '转账记录',
        '聊天记录', '通话记录', '监控录像', '接处警记录', '到案经过'
    ]
    
    lines = text.split('\n')
    for line in lines:
        line = line.strip()
        if len(line) < 5 or len(line) > 200:
            continue
        for keyword in evidence_keywords:
            if keyword in line and line not in evidence_list:
                evidence_list.append(line)
                break
    
    return evidence_list[:50]


FINANCIAL_CRIMES = {
    '诈骗罪', '盗窃罪', '抢劫罪', '贪污罪', '受贿罪', '挪用公款罪',
    '职务侵占罪', '挪用资金罪', '非法吸收公众存款罪', '集资诈骗罪',
    '合同诈骗罪', '信用卡诈骗罪', '保险诈骗罪', '涉税犯罪',
    '虚开增值税专用发票罪', '逃税罪', '非法经营罪',
    '帮助信息网络犯罪活动罪', '掩饰、隐瞒犯罪所得罪', '掩隐罪', '帮信罪',
    '开设赌场罪', '赌博罪', '走私普通货物、物品罪',
}


def is_financial_case(crime_name):
    """判断是否为资金往来密集型案件"""
    if not crime_name:
        return False
    for c in FINANCIAL_CRIMES:
        if c in crime_name:
            return True
    return False


def find_analysis_reports(case_dir):
    """查找已生成的银行流水/发票分析报告"""
    reports = {
        "bank_statements": [],
        "invoices": [],
    }
    case_path = Path(case_dir).expanduser()
    for md_file in case_path.rglob("*.md"):
        content = md_file.read_text(encoding="utf-8", errors="ignore")
        if "银行流水智能分析报告" in content:
            reports["bank_statements"].append(str(md_file.relative_to(case_path)))
        elif "发票智能分析报告" in content:
            reports["invoices"].append(str(md_file.relative_to(case_path)))
    return reports


def extract_disputes(text):
    """提取争议焦点"""
    disputes = []
    
    dispute_patterns = [
        r'(?:争议焦点|本案争议|焦点问题)[：:\s]*([^\n]{5,200})',
        r'(?:控辩双方|双方)[对就]于([^\n]{5,100})(?:存在争议|有争议|意见不一)',
        r'(?:辩护意见|辩护人认为)[：:\s]*([^\n]{5,200})',
    ]
    
    for pattern in dispute_patterns:
        for match in re.finditer(pattern, text):
            dispute = match.group(1).strip()
            if dispute and dispute not in disputes:
                disputes.append(dispute)
    
    return disputes[:20]


def extract_defense_strategy(text):
    """提取辩护策略"""
    strategies = []
    
    strategy_keywords = [
        ('无罪辩护', [r'无罪辩护', r'不构成犯罪', r'指控不能成立']),
        ('罪轻辩护', [r'罪轻辩护', r'从轻处罚', r'减轻处罚', r'从犯']),
        ('证据辩护', [r'证据不足', r'非法证据排除', r'不能排除合理怀疑']),
        ('量刑辩护', [r'自首', r'坦白', r'认罪认罚', r'退赃', r'谅解']),
        ('程序辩护', [r'管辖异议', r'回避', r'超期羁押', r'程序违法']),
    ]
    
    for strategy_name, patterns in strategy_keywords:
        for pattern in patterns:
            if re.search(pattern, text):
                if strategy_name not in strategies:
                    strategies.append(strategy_name)
                break
    
    return strategies


def generate_summary(case_dir, output_path):
    """生成案件摘要"""
    case_path = Path(case_dir).expanduser()
    output_file = Path(output_path).expanduser()
    
    if not case_path.exists():
        print(f"案件目录不存在: {case_path}")
        sys.exit(1)
    
    # 收集所有markdown和txt文件
    source_files = []
    for ext in ['*.md', '*.txt']:
        source_files.extend(case_path.rglob(ext))
    
    # 按目录优先级排序：01_分析草稿 > 03_证据材料 > 00_案件总览 > 其他
    def sort_key(f):
        if '01_分析草稿' in str(f):
            return 0
        elif '03_证据材料' in str(f):
            return 1
        elif '00_案件总览' in str(f):
            return 2
        else:
            return 3
    
    source_files.sort(key=sort_key)
    
    # 读取所有文本
    all_text = ""
    for file_path in source_files:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                all_text += f"\n\n【来源：{file_path.relative_to(case_path)}】\n\n"
                all_text += f.read()
        except Exception:
            continue
    
    if not all_text.strip():
        print("未找到可读取的文本文件")
        sys.exit(1)
    
    # 提取各项信息
    case_info = extract_case_info(all_text)
    timeline = extract_timeline(all_text)
    evidence = extract_evidence(all_text)
    disputes = extract_disputes(all_text)
    strategies = extract_defense_strategy(all_text)
    
    # 生成摘要Markdown
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("# 案件摘要\n\n")
        f.write(f"**生成时间**: {datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}\n\n")
        f.write(f"**案件目录**: `{case_path}`\n\n")
        f.write("---\n\n")
        
        # 基本信息
        f.write("## 一、案件基本信息\n\n")
        if case_info.get('suspect_name'):
            f.write(f"- **嫌疑人/被告人**: {case_info['suspect_name']}\n")
        if case_info.get('crime_name'):
            f.write(f"- **涉嫌罪名**: {case_info['crime_name']}\n")
        if case_info.get('handling_org'):
            f.write(f"- **办案机关**: {case_info['handling_org']}\n")
        if case_info.get('case_stage'):
            f.write(f"- **案件阶段**: {case_info['case_stage']}\n")
        if not any(case_info.values()):
            f.write("> 暂未能自动提取案件基本信息，请手动补充。\n")
        f.write("\n")
        
        # 时间轴
        f.write("## 二、涉案事实时间轴\n\n")
        if timeline:
            f.write("| 日期 | 事件 |\n")
            f.write("|------|------|\n")
            for item in timeline:
                # 清理事件文本中的Markdown表格分隔符
                event_clean = item['event'].replace('|', '｜').replace('\n', ' ')
                f.write(f"| {item['date']} | {event_clean} |\n")
        else:
            f.write("> 暂未能自动提取时间轴信息。\n")
        f.write("\n")
        
        # 关键证据
        f.write("## 三、关键证据清单\n\n")
        if evidence:
            for idx, item in enumerate(evidence, 1):
                f.write(f"{idx}. {item}\n")
        else:
            f.write("> 暂未能自动提取关键证据。\n")
        f.write("\n")
        
        # 资金往来分析（资金类案件）
        f.write("## 四、资金往来分析\n\n")
        if is_financial_case(case_info.get('crime_name')):
            reports = find_analysis_reports(case_path)
            has_analysis = False
            if reports["bank_statements"]:
                has_analysis = True
                f.write("### 银行流水分析报告\n\n")
                for r in reports["bank_statements"]:
                    f.write(f"- [{r}]({r})\n")
                f.write("\n")
            if reports["invoices"]:
                has_analysis = True
                f.write("### 发票分析报告\n\n")
                for r in reports["invoices"]:
                    f.write(f"- [{r}]({r})\n")
                f.write("\n")
            if not has_analysis:
                f.write("> ⚠️ 本案系资金密集型犯罪，但尚未检测到银行流水或发票的智能分析报告。\n")
                f.write("> 建议将银行流水、发票等书证扫描件放入 `03_证据材料/` 目录，运行 `ocr_evidence_extractor.py` 自动生成分析。\n")
                f.write("\n")
            else:
                f.write("> **辩护审阅提示**：请重点核对上述报告中的总金额、大额交易、异常标记是否与起诉意见书认定一致，合法收入是否应予扣除。\n\n")
        else:
            f.write("> 本案目前未被识别为资金密集型犯罪，如需分析资金往来，请补充银行流水或发票材料。\n")
            f.write("\n")

        # 争议焦点
        f.write("## 五、争议焦点\n\n")
        if disputes:
            for idx, item in enumerate(disputes, 1):
                f.write(f"{idx}. {item}\n")
        else:
            f.write("> 暂未能自动提取争议焦点。\n")
        f.write("\n")
        
        # 辩护策略
        f.write("## 六、辩护策略建议\n\n")
        if strategies:
            f.write("根据已有材料分析，本案可考虑以下辩护方向：\n\n")
            for strategy in strategies:
                f.write(f"- {strategy}\n")
        else:
            f.write("> 暂未能自动提取辩护策略，请结合具体案情分析。\n")
        f.write("\n")
        
        # 待办事项
        f.write("## 七、待补充/核实事项\n\n")
        f.write("- [ ] 核对案件基本信息的准确性\n")
        f.write("- [ ] 补充缺失的关键证据\n")
        f.write("- [ ] 核实时间轴事件的完整性和准确性\n")
        f.write("- [ ] 明确争议焦点并制定详细辩护方案\n")
        f.write("- [ ] 检索相关法律法规及类案\n")
        f.write("\n")
        
        f.write("---\n\n")
        f.write("> **说明**: 本摘要由脚本基于规则自动提取生成，仅供参考。关键信息请务必人工核实。\n")
    
    print(f"案件摘要已生成: {output_file}")
    print(f"  - 基本信息: {'✓' if any(case_info.values()) else '✗'}")
    print(f"  - 时间轴条目: {len(timeline)}")
    print(f"  - 关键证据: {len(evidence)}")
    print(f"  - 争议焦点: {len(disputes)}")
    print(f"  - 辩护策略: {len(strategies)}")


def main():
    parser = argparse.ArgumentParser(description='智能阅卷摘要生成')
    parser.add_argument('--case-dir', '-d', required=True, help='案件目录路径')
    parser.add_argument('--output', '-o', help='输出Markdown文件路径（默认: 案件目录/00_案件总览/案件摘要.md）')
    args = parser.parse_args()
    
    case_dir = Path(args.case_dir).expanduser()
    if args.output:
        output_path = Path(args.output).expanduser()
    else:
        output_path = case_dir / '00_案件总览' / '案件摘要.md'
    
    generate_summary(case_dir, output_path)


if __name__ == '__main__':
    main()
