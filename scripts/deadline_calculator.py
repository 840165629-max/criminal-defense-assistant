#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刑事案件程序期限自动计算与提醒工具（增强版）

支持复杂的期间重新计算：补充侦查、改变管辖、延期审理、精神病鉴定扣除审限等。

用法示例:
  python3 deadline_calculator.py \
    --case-dir ~/Desktop/张三涉嫌诈骗案材料 \
    --detention-date 2026-04-01 \
    --arrest-date 2026-04-15 \
    --prosecution-transfer-date 2026-06-15 \
    --supplementary-investigation 2026-07-01,1

复杂配置示例:
  python3 deadline_calculator.py \
    --case-dir ~/Desktop/张三涉嫌诈骗案材料 \
    --config events.json
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path


def add_workdays(start_date, days):
    """增加自然日（刑事诉讼期限按自然日计算，非工作日）"""
    if start_date is None:
        return None
    return start_date + timedelta(days=days)


def parse_date(d):
    """解析日期字符串"""
    return datetime.strptime(d, '%Y-%m-%d').date() if d else None


class DeadlineEngine:
    """程序期限计算引擎，支持期间重新计算"""
    
    def __init__(self, events=None):
        """
        events: 事件列表，每个事件为字典
        {
            'type': 'detention|arrest|prosecution_transfer|indictment|first_trial|judgment|appeal|second_trial|supplementary_investigation|change_jurisdiction|extend_trial|mental_evaluation',
            'date': 'YYYY-MM-DD',
            'count': 1,  # 用于补充侦查次数
            'description': ''  # 可选描述
        }
        """
        self.events = events or []
        self.deadlines = []
        self.notes = []
    
    def add_deadline(self, name, date, description, stage):
        if date:
            self.deadlines.append({
                'name': name,
                'date': date,
                'description': description,
                'stage': stage
            })
    
    def add_note(self, note):
        self.notes.append(note)
    
    def calculate(self):
        """根据事件序列计算所有期限节点"""
        # 按日期排序事件
        sorted_events = sorted(self.events, key=lambda x: x.get('date', ''))
        
        # 提取关键节点日期
        detention_date = None
        arrest_date = None
        prosecution_transfer_date = None
        indictment_date = None
        first_trial_date = None
        judgment_date = None
        appeal_date = None
        second_trial_date = None
        
        # 审查起诉阶段的重新计算追踪
        prosecution_base_date = None
        prosecution_extension_used = False
        supplementary_investigations = []
        
        # 审判阶段的重新计算追踪
        trial_base_date = None
        trial_extensions = []
        mental_eval_deductions = []
        
        for event in sorted_events:
            etype = event['type']
            edate = parse_date(event.get('date'))
            
            if etype == 'detention':
                detention_date = edate
            elif etype == 'arrest':
                arrest_date = edate
            elif etype == 'prosecution_transfer':
                prosecution_transfer_date = edate
                prosecution_base_date = edate
                prosecution_extension_used = False
            elif etype == 'indictment':
                indictment_date = edate
            elif etype == 'first_trial':
                first_trial_date = edate
                trial_base_date = edate
            elif etype == 'judgment':
                judgment_date = edate
            elif etype == 'appeal':
                appeal_date = edate
            elif etype == 'second_trial':
                second_trial_date = edate
            elif etype == 'supplementary_investigation':
                count = event.get('count', 1)
                if prosecution_base_date:
                    # 补充侦查从当前审查起诉基期回溯
                    sup_start = edate
                    sup_end = add_workdays(sup_start, 30)
                    supplementary_investigations.append({
                        'start': sup_start,
                        'end': sup_end,
                        'count': count
                    })
                    # 补充侦查完毕后，审查起诉期限重新计算
                    prosecution_base_date = sup_end
                    prosecution_extension_used = False
                    self.add_note(f"第{count}次补充侦查：{sup_start} 至 {sup_end}，审查起诉期限从 {sup_end} 起重新计算")
            elif etype == 'change_jurisdiction':
                if etype == 'change_jurisdiction':
                    stage = event.get('stage', '')
                    if '审查起诉' in stage and prosecution_base_date:
                        prosecution_base_date = edate
                        prosecution_extension_used = False
                        self.add_note(f"审查起诉阶段改变管辖，期限从 {edate} 起重新计算")
                    elif '审判' in stage and trial_base_date:
                        trial_base_date = edate
                        self.add_note(f"审判阶段改变管辖，期限从 {edate} 起重新计算")
            elif etype == 'extend_trial':
                if trial_base_date:
                    trial_extensions.append(edate)
                    self.add_note(f"延期审理申请获批，日期：{edate}")
            elif etype == 'mental_evaluation':
                start = parse_date(event.get('start_date'))
                end = parse_date(event.get('end_date'))
                if start and end and trial_base_date:
                    days = (end - start).days
                    mental_eval_deductions.append(days)
                    self.add_note(f"精神病鉴定期间扣除审限：{start} 至 {end}，共{days}天")
        
        # ========== 侦查阶段 ==========
        if detention_date:
            self.add_deadline("拘留期限（一般）", add_workdays(detention_date, 3),
                "公安机关应在3日内提请检察院批准逮捕", "侦查阶段")
            self.add_deadline("拘留期限（延长）", add_workdays(detention_date, 7),
                "特殊情况可延长至7日", "侦查阶段")
            self.add_deadline("拘留期限（最长）", add_workdays(detention_date, 30),
                "流窜、多次、结伙作案可延长至30日", "侦查阶段")
            self.add_deadline("黄金37天届满", add_workdays(detention_date, 37),
                "侦查阶段最关键的时间节点", "侦查阶段")
        
        if arrest_date:
            self.add_deadline("侦查羁押期限（一般）", add_workdays(arrest_date, 60),
                "逮捕后侦查羁押期限一般为2个月", "侦查阶段")
            self.add_deadline("侦查羁押期限（延长1个月）", add_workdays(arrest_date, 90),
                "案情复杂可延长1个月", "侦查阶段")
            self.add_deadline("侦查羁押期限（延长2个月）", add_workdays(arrest_date, 150),
                "重大复杂案件可再延长2个月", "侦查阶段")
            self.add_deadline("侦查羁押期限（最长）", add_workdays(arrest_date, 210),
                "可能判处10年以上刑罚的可再延长2个月", "侦查阶段")
        
        # ========== 审查起诉阶段 ==========
        if prosecution_base_date:
            # 基础期限
            d1m = add_workdays(prosecution_base_date, 30)
            self.add_deadline("审查起诉期限（一般）", d1m,
                "检察院应在1个月内作出决定", "审查起诉阶段")
            
            # 延长15天
            d45d = add_workdays(prosecution_base_date, 45)
            self.add_deadline("审查起诉期限（延长）", d45d,
                "重大复杂案件可延长15日", "审查起诉阶段")
            
            # 补充侦查记录
            for sup in supplementary_investigations:
                self.add_deadline(
                    f"第{sup['count']}次补充侦查届满",
                    sup['end'],
                    "退回补充侦查每次1个月",
                    "审查起诉阶段"
                )
                # 重新计算后的审查起诉期限
                d_recalc_1m = add_workdays(sup['end'], 30)
                d_recalc_45d = add_workdays(sup['end'], 45)
                self.add_deadline(
                    f"第{sup['count']}次补侦后审查起诉期限（一般）",
                    d_recalc_1m,
                    f"补充侦查完毕后，审查起诉期限从{sup['end']}起重新计算",
                    "审查起诉阶段"
                )
                self.add_deadline(
                    f"第{sup['count']}次补侦后审查起诉期限（延长）",
                    d_recalc_45d,
                    "重大复杂案件可延长15日",
                    "审查起诉阶段"
                )
        
        # ========== 审判阶段 ==========
        if trial_base_date:
            base_days = 60
            # 扣除精神病鉴定期间
            for deduction in mental_eval_deductions:
                base_days += deduction
            
            # 加上延期审理天数
            for _ in trial_extensions:
                base_days += 30  # 每次延期一般1个月
            
            self.add_deadline("一审审理期限（一般）", add_workdays(trial_base_date, 60),
                "法院应在受理后2个月内宣判", "审判阶段")
            self.add_deadline("一审审理期限（最长一般案件）", add_workdays(trial_base_date, 90),
                "至迟不得超过3个月", "审判阶段")
            self.add_deadline("一审审理期限（延长后）", add_workdays(trial_base_date, base_days + 90),
                "特定案件经批准可延长3个月", "审判阶段")
        
        if judgment_date:
            self.add_deadline("上诉期限（判决）", add_workdays(judgment_date, 10),
                "不服判决的上诉期限为10日", "审判阶段")
            self.add_deadline("上诉期限（裁定）", add_workdays(judgment_date, 5),
                "不服裁定的上诉期限为5日（若当日收到裁定书）", "审判阶段")
        
        if second_trial_date:
            self.add_deadline("二审审理期限（一般）", add_workdays(second_trial_date, 60),
                "二审应在2个月内审结", "审判阶段")
            self.add_deadline("二审审理期限（延长）", add_workdays(second_trial_date, 120),
                "特定案件经批准可延长2个月", "审判阶段")
        
        return self.deadlines, self.notes


def generate_md_report(case_name, deadlines, notes, detention_date=None, arrest_date=None,
                       prosecution_transfer_date=None):
    """生成Markdown格式的期限报告"""
    today = datetime.now().date()
    
    lines = []
    lines.append(f"# {case_name} 程序期限节点表")
    lines.append("")
    lines.append(f"**生成日期**：{today.strftime('%Y年%m月%d日')}")
    lines.append("")
    
    if notes:
        lines.append("## 期间重新计算记录")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
        lines.append("---")
        lines.append("")
    
    # 按阶段分组
    stages_order = ["侦查阶段", "审查起诉阶段", "审判阶段"]
    stage_groups = {s: [] for s in stages_order}
    
    for d in deadlines:
        stage = d['stage']
        if stage in stage_groups:
            stage_groups[stage].append(d)
    
    for stage_name in stages_order:
        items = stage_groups[stage_name]
        if not items:
            continue
        lines.append(f"## {stage_name}")
        lines.append("")
        lines.append("| 节点名称 | 截止日期 | 剩余天数 | 说明 |")
        lines.append("|----------|----------|----------|------|")
        for item in items:
            date = item['date']
            remaining = (date - today).days
            remaining_str = f"{remaining}天" if remaining >= 0 else f"已超期{-remaining}天"
            lines.append(f"| {item['name']} | {date.strftime('%Y-%m-%d')} | {remaining_str} | {item['description']} |")
        lines.append("")
    
    # 行动建议
    lines.append("## 近期行动建议")
    lines.append("")
    
    all_dates = [(d['name'], d['date'], d['description']) for d in deadlines]
    urgent_items = [(n, d, desc) for n, d, desc in all_dates if (d - today).days <= 7 and (d - today).days >= 0]
    if urgent_items:
        lines.append("### ⚠️ 紧急提醒（7日内到期）")
        lines.append("")
        for name, date, desc in urgent_items:
            lines.append(f"- **{name}**（{date.strftime('%Y-%m-%d')}，还剩{(date-today).days}天）：{desc}")
        lines.append("")
    
    if detention_date and not arrest_date:
        d37 = add_workdays(detention_date, 37)
        remaining_37 = (d37 - today).days
        if remaining_37 >= 0:
            lines.append(f"- 距黄金37天届满还有 **{remaining_37}天**，应抓紧提交不予批捕意见书、取保候审申请书。")
    
    if prosecution_transfer_date:
        # 找到最近一次补充侦查后的审查起诉期限，或原始期限
        d45 = add_workdays(prosecution_transfer_date, 45)
        remaining_45 = (d45 - today).days
        if 0 <= remaining_45 <= 15:
            lines.append(f"- 审查起诉期限即将届满（还剩{remaining_45}天），应尽快提交法律意见书、阅卷笔录。")
    
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("**备注**：本表期限为自然日计算。补充侦查、改变管辖、延期审理、精神病鉴定等特殊情形已根据输入事件重新计算。具体案件请以办案机关实际通知为准。")
    
    return "\n".join(lines)


def build_events_from_args(args):
    """从命令行参数构建事件列表"""
    events = []
    
    if args.detention_date:
        events.append({'type': 'detention', 'date': args.detention_date})
    if args.arrest_date:
        events.append({'type': 'arrest', 'date': args.arrest_date})
    if args.prosecution_transfer_date:
        events.append({'type': 'prosecution_transfer', 'date': args.prosecution_transfer_date})
    if args.indictment_date:
        events.append({'type': 'indictment', 'date': args.indictment_date})
    if args.first_trial_date:
        events.append({'type': 'first_trial', 'date': args.first_trial_date})
    if args.judgment_date:
        events.append({'type': 'judgment', 'date': args.judgment_date})
    if args.appeal_date:
        events.append({'type': 'appeal', 'date': args.appeal_date})
    if args.second_trial_date:
        events.append({'type': 'second_trial', 'date': args.second_trial_date})
    
    # 补充侦查事件：格式为 "日期,次数"
    if args.supplementary_investigation:
        for si in args.supplementary_investigation:
            parts = si.split(',')
            if len(parts) >= 1:
                date_str = parts[0]
                count = int(parts[1]) if len(parts) > 1 else 1
                events.append({
                    'type': 'supplementary_investigation',
                    'date': date_str,
                    'count': count
                })
    
    # 改变管辖
    if args.change_jurisdiction:
        for cj in args.change_jurisdiction:
            parts = cj.split(',', 1)
            date_str = parts[0]
            stage = parts[1] if len(parts) > 1 else ''
            events.append({
                'type': 'change_jurisdiction',
                'date': date_str,
                'stage': stage
            })
    
    # 延期审理
    if args.extend_trial:
        for et in args.extend_trial:
            events.append({
                'type': 'extend_trial',
                'date': et
            })
    
    # 精神病鉴定
    if args.mental_evaluation:
        for me in args.mental_evaluation:
            parts = me.split(',')
            if len(parts) == 2:
                events.append({
                    'type': 'mental_evaluation',
                    'start_date': parts[0],
                    'end_date': parts[1]
                })
    
    return events


def main():
    parser = argparse.ArgumentParser(description='刑事案件程序期限自动计算与提醒工具（增强版）')
    parser.add_argument('--case-dir', '-d', required=True, help='案件文件夹路径')
    parser.add_argument('--case-name', '-n', help='案件名称（默认使用文件夹名称）')
    parser.add_argument('--config', '-c', help='事件配置文件路径（JSON格式）')
    
    # 基础日期
    parser.add_argument('--detention-date', help='拘留日期（YYYY-MM-DD）')
    parser.add_argument('--arrest-date', help='逮捕日期（YYYY-MM-DD）')
    parser.add_argument('--prosecution-transfer-date', help='移送审查起诉日期（YYYY-MM-DD）')
    parser.add_argument('--indictment-date', help='提起公诉日期（YYYY-MM-DD）')
    parser.add_argument('--first-trial-date', help='一审受理日期（YYYY-MM-DD）')
    parser.add_argument('--judgment-date', help='收到判决书日期（YYYY-MM-DD）')
    parser.add_argument('--appeal-date', help='提起上诉日期（YYYY-MM-DD）')
    parser.add_argument('--second-trial-date', help='二审受理日期（YYYY-MM-DD）')
    
    # 期间重新计算事件
    parser.add_argument('--supplementary-investigation', '-s', action='append',
                        help='补充侦查：格式 "日期,次数"，如 "2026-07-01,1"')
    parser.add_argument('--change-jurisdiction', action='append',
                        help='改变管辖：格式 "日期,阶段"，如 "2026-08-01,审查起诉"')
    parser.add_argument('--extend-trial', action='append',
                        help='延期审理日期（YYYY-MM-DD），每次默认增加30天')
    parser.add_argument('--mental-evaluation', action='append',
                        help='精神病鉴定期间：格式 "开始日期,结束日期"')
    
    args = parser.parse_args()
    
    case_dir = Path(args.case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)
    case_name = args.case_name or case_dir.name
    
    # 构建事件列表
    if args.config:
        with open(args.config, 'r', encoding='utf-8') as f:
            config = json.load(f)
        events = config.get('events', [])
    else:
        events = build_events_from_args(args)
    
    # 计算期限
    engine = DeadlineEngine(events)
    deadlines, notes = engine.calculate()
    
    # 提取原始关键日期用于行动建议
    def get_event_date(etype):
        for e in events:
            if e['type'] == etype:
                return parse_date(e.get('date'))
        return None
    
    detention_date = get_event_date('detention')
    arrest_date = get_event_date('arrest')
    prosecution_transfer_date = get_event_date('prosecution_transfer')
    
    md_content = generate_md_report(
        case_name, deadlines, notes,
        detention_date=detention_date,
        arrest_date=arrest_date,
        prosecution_transfer_date=prosecution_transfer_date,
    )
    
    # 保存Markdown
    md_path = case_dir / "00_案件总览" / "程序期限节点表.md"
    md_path.parent.mkdir(parents=True, exist_ok=True)
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md_content)
    print(f"✅ Markdown已保存: {md_path}")
    
    # 尝试生成Word文档
    skill_path = Path(__file__).resolve().parent.parent
    wg_path = skill_path / 'word_generator.py'
    
    if wg_path.exists():
        docx_path = case_dir / "00_案件总览" / f"{datetime.now().strftime('%Y%m%d')}_{case_name}_程序期限节点表.docx"
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            from word_exporter import save_word_report
            save_word_report(md_content, str(docx_path), doc_title='审查起诉阶段法律意见书')
            print(f"✅ Word已保存: {docx_path}")
        except Exception as e:
            print(f"⚠️ Word生成失败: {e}")
    
    # 打印到控制台
    print(md_content)


if __name__ == '__main__':
    main()
