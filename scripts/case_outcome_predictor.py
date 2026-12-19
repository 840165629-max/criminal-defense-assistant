#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
案件结果预测报告生成器（轻量版）
基于浙江省量刑计算标准及本地案例库，
输入罪名、金额/情节、量刑情节，
输出缓刑概率、预计刑期区间、最相似案例及《案件结果预测报告》。
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

sys.path.insert(0, str(Path(__file__).parent))
from sentencing_calculator import (
    calculate_fraud, calculate_theft, calculate_intentional_injury,
    calculate_dangerous_driving, calculate_traffic_accident,
    calculate_mastermind, calculate_concealment, calculate_false_vat,
    calculate_robbery, calculate_gambling, calculate_illegal_business,
    apply_circumstances, search_similar_cases, format_sentence_months,
)


def calculate_probation_probability(final_months, adjustments):
    """基于情节计算缓刑概率（浙江省参考）"""
    if final_months > 36:
        return 0.0

    prob = 0.6  # 刑期<=3年基础概率60%
    adj_names = {name for name, _ in adjustments}

    if "累犯" in adj_names:
        return 0.0

    if "自首" in adj_names:
        prob += 0.15
    if "从犯" in adj_names:
        prob += 0.15
    if "赔偿谅解" in adj_names:
        prob += 0.15
    if "刑事和解" in adj_names:
        prob += 0.10
    if any("认罪认罚" in n for n in adj_names):
        prob += 0.10
    if "未成年人" in adj_names:
        prob += 0.10
    if "初犯偶犯" in adj_names:
        prob += 0.05
    if "立功" in adj_names:
        prob += 0.05
    if "坦白" in adj_names:
        prob += 0.05

    # 如果从重情节较多，适当降低
    if "前科劣迹" in adj_names:
        prob -= 0.10

    return min(0.95, max(0.0, prob))


def calculate_sentence_range(final_months, adjustments):
    """计算预计刑期区间（考虑20%自由裁量波动）"""
    lower = final_months * 0.80
    upper = final_months * 1.20
    # 如果有多个有利情节，区间下限可以再低一点
    good_factors = sum(1 for _, adj in adjustments if adj < 0)
    if good_factors >= 3:
        lower = final_months * 0.65
    return lower, upper


def calculate_outcome_distribution(final_months, adjustments, probation_prob):
    """
    计算结果分布概率：缓刑 / 轻判 / 中判 / 重判
    """
    adj_names = {name for name, _ in adjustments}
    has_bad = any(adj > 0 for _, adj in adjustments)
    has_good = any(adj < 0 for _, adj in adjustments)

    if probation_prob > 0:
        p_probation = probation_prob
        remaining = 1.0 - p_probation
    else:
        p_probation = 0.0
        remaining = 1.0

    if has_bad and not has_good:
        p_heavy = remaining * 0.5
        p_medium = remaining * 0.4
        p_light = remaining * 0.1
    elif has_good and not has_bad:
        p_light = remaining * 0.6
        p_medium = remaining * 0.3
        p_heavy = remaining * 0.1
    else:
        p_light = remaining * 0.3
        p_medium = remaining * 0.4
        p_heavy = remaining * 0.3

    return {
        "缓刑": p_probation,
        "轻判": p_light,
        "中判": p_medium,
        "重判": p_heavy,
    }


def generate_markdown_report(
    crime, amount, base_months, final_months, adjustments,
    probation_prob, sentence_range, distribution, similar_cases, output_path,
):
    """生成案件结果预测报告（Markdown）"""
    lower, upper = sentence_range
    total_adj = sum(adj for _, adj in adjustments)
    if total_adj > 0.60:
        total_adj = 0.60
    elif total_adj < -0.60:
        total_adj = -0.60

    lines = [
        "# 案件结果预测报告",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**预测依据**：浙江省量刑指导意见、本地类案库、现有量刑情节",
        "",
        "---",
        "",
        "## 一、案件基本情况",
        "",
        f"- **罪名**：{crime}",
    ]
    if amount > 0:
        lines.append(f"- **涉案金额/数额**：{amount:,.0f} 元")
    lines.extend([
        f"- **基准刑**：{base_months:.1f} 个月（约 {format_sentence_months(base_months)}）",
        f"- **预测刑期**：{final_months:.1f} 个月（约 {format_sentence_months(final_months)}）",
        f"- **预计刑期区间**：{lower:.1f} 个月 ~ {upper:.1f} 个月",
        f"  （约 {format_sentence_months(lower)} ~ {format_sentence_months(upper)}）",
        "",
        "## 二、缓刑概率评估",
        "",
        f"**缓刑概率：{probation_prob*100:.0f}%**",
        "",
    ])

    if probation_prob == 0:
        lines.append("> 当前案件不具备缓刑条件。主要原因：刑期超过3年或存在累犯等法定不适用缓刑情节。")
    elif probation_prob >= 0.7:
        lines.append("> 缓刑可能性较高。建议在辩护中重点论证适用缓刑的社会危害性和再犯风险评估。")
    elif probation_prob >= 0.4:
        lines.append("> 存在争取缓刑的空间。建议积极补充有利情节（如赔偿谅解、社区表现证明等），提高缓刑成功率。")
    else:
        lines.append("> 缓刑难度较大。若刑期接近3年上限，建议优先考虑降低刑期至3年以下，再同步争取缓刑。")

    lines.extend([
        "",
        "## 三、结果分布预测",
        "",
        "| 结果类型 | 预估概率 | 说明 |",
        "|----------|----------|------|",
        f"| 缓刑 | {distribution['缓刑']*100:.0f}% | 判处缓刑，暂缓执行实刑 |",
        f"| 轻判 | {distribution['轻判']*100:.0f}% | 刑期低于预测中值，或降格指控 |",
        f"| 中判 | {distribution['中判']*100:.0f}% | 刑期接近预测中值 |",
        f"| 重判 | {distribution['重判']*100:.0f}% | 刑期高于预测中值，或顶格处罚 |",
        "",
        "## 四、相似案例参考（Top 3）",
        "",
    ])

    if similar_cases:
        for idx, case in enumerate(similar_cases[:3], 1):
            lines.append(f"### 案例 {idx}：{case['outcome']}")
            lines.append(f"- **审理法院**：{case['court']}（{case['date']}）")
            lines.append(f"- **匹配标签**：{', '.join(case['tags'])}")
            lines.append(f"- **参考价值**：{case['reference_value'][:150]}...")
            lines.append("")
    else:
        lines.append("> 本地案例库中暂未检索到高度相似的案例。")
        lines.append("")

    lines.extend([
        "## 五、量刑情节分析",
        "",
        "| 情节 | 调节比例 | 对结果的影响 |",
        "|------|----------|--------------|",
    ])
    for name, adj in adjustments:
        effect = "减轻刑期/增加缓刑概率" if adj < 0 else "加重刑期/降低缓刑概率"
        lines.append(f"| {name} | {adj:+.0%} | {effect} |")
    lines.append(f"| **合计** | {total_adj:+.1%} | - |")
    lines.append("")

    lines.extend([
        "## 六、辩护策略建议",
        "",
        "1. **争取缓刑的路径**：若当前缓刑概率低于预期，优先考虑补充赔偿谅解、认罪认罚、社区矫正评估报告等有利材料。",
        "2. **降低刑期的路径**：审查涉案金额/数额认定是否准确，是否存在合法收入、重复计算、证据不足等问题。",
        "3. **案例引用**：在辩护词中引用本地区同类情节的轻判/缓刑案例，增强量刑辩护的说服力。",
        "4. **结果不确定性**：司法实践中法官自由裁量权较大，本预测仅供参考，实际结果可能因个案差异而有所不同。",
        "",
        "---",
        "> **免责声明**：本报告由AI基于浙江省量刑指导意见及本地案例库自动生成，预测结果仅供参考，不构成任何法律承诺。实际判决由人民法院依法独立作出。",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 案件结果预测报告已保存: {output_path}")
    return content


def predict_outcome(
    crime, amount, bac, injury_level, victims, times,
    deaths, serious_injuries, profit, bet_amount, players,
    tax_amount, responsibility, has_aggravating,
    accomplice, surrender, confess, plead_guilty_in_court,
    meritorious, return_proceeds, compensation, reconciliation,
    recidivist, criminal_record, minor, first_offense,
    plea_guilty, plea_stage,
    case_library_dir=None,
):
    """核心预测逻辑入口"""
    # 1. 计算基准刑
    if crime == '诈骗罪':
        base, msg = calculate_fraud(amount, {})
    elif crime == '盗窃罪':
        base, msg = calculate_theft(amount, {})
    elif crime == '故意伤害罪':
        base, msg = calculate_intentional_injury(injury_level, victims)
    elif crime == '抢劫罪':
        base, msg = calculate_robbery(times, amount)
    elif crime == '交通肇事罪':
        base, msg = calculate_traffic_accident(deaths, serious_injuries, responsibility)
    elif crime == '开设赌场罪':
        base, msg = calculate_gambling(profit, bet_amount, players)
    elif crime == '非法经营罪':
        base, msg = calculate_illegal_business(amount)
    elif crime == '危险驾驶罪':
        base, msg = calculate_dangerous_driving(bac, has_aggravating)
    elif crime == '帮信罪':
        base, msg = calculate_mastermind(amount)
    elif crime == '掩隐罪':
        base, msg = calculate_concealment(amount)
    elif crime == '虚开增值税专用发票罪':
        base, msg = calculate_false_vat(tax_amount)
    else:
        return None, f"不支持的罪名: {crime}"

    if base is None:
        return None, msg

    # 2. 应用情节
    circumstances = {
        'accomplice': accomplice,
        'surrender': surrender,
        'confess': confess,
        'plead_guilty_in_court': plead_guilty_in_court,
        'meritorious': meritorious,
        'return_proceeds': return_proceeds,
        'compensation': compensation,
        'reconciliation': reconciliation,
        'recidivist': recidivist,
        'criminal_record': criminal_record,
        'minor': minor,
        'first_offense': first_offense,
        'plea_guilty': plea_guilty,
        'plea_stage': plea_stage,
    }
    final, adjustments, limited = apply_circumstances(base, circumstances)

    # 3. 计算预测指标
    probation_prob = calculate_probation_probability(final, adjustments)
    sentence_range = calculate_sentence_range(final, adjustments)
    distribution = calculate_outcome_distribution(final, adjustments, probation_prob)

    # 4. 检索相似案例
    search_tags = []
    if accomplice:
        search_tags.append("从犯")
    if surrender:
        search_tags.append("自首")
    if confess:
        search_tags.append("坦白")
    if meritorious:
        search_tags.append("立功")
    if return_proceeds:
        search_tags.append("退赃")
    if compensation:
        search_tags.append("谅解")
    if minor:
        search_tags.append("未成年人")
    if plea_guilty:
        search_tags.append("认罪认罚")
    similar_cases = search_similar_cases(crime, search_tags, case_library_dir)

    return {
        "crime": crime,
        "amount": amount or profit or bet_amount or tax_amount or 0,
        "base_months": base,
        "final_months": final,
        "adjustments": adjustments,
        "limited": limited,
        "probation_prob": probation_prob,
        "sentence_range": sentence_range,
        "distribution": distribution,
        "similar_cases": similar_cases,
    }, ""


def main():
    parser = argparse.ArgumentParser(description='案件结果预测报告生成器')
    parser.add_argument('--crime', '-c', required=True,
                        choices=['诈骗罪', '盗窃罪', '故意伤害罪', '抢劫罪', '交通肇事罪',
                                 '开设赌场罪', '非法经营罪', '危险驾驶罪', '帮信罪',
                                 '掩隐罪', '虚开增值税专用发票罪'],
                        help='罪名')
    parser.add_argument('--amount', '-a', type=float, default=0, help='涉案金额/数额（元）')
    parser.add_argument('--bac', type=float, default=0, help='血液酒精含量（mg/100ml）')
    parser.add_argument('--injury-level', default='轻伤二级', help='伤情等级（故意伤害罪）')
    parser.add_argument('--victims', type=int, default=1, help='被害人数')
    parser.add_argument('--times', type=int, default=1, help='犯罪次数')
    parser.add_argument('--deaths', type=int, default=0, help='死亡人数')
    parser.add_argument('--serious-injuries', type=int, default=0, help='重伤人数')
    parser.add_argument('--profit', type=float, default=0, help='违法所得（元）')
    parser.add_argument('--bet-amount', type=float, default=0, help='赌资数额（元）')
    parser.add_argument('--players', type=int, default=0, help='参赌人数')
    parser.add_argument('--tax-amount', type=float, default=0, help='虚开税额（元）')
    parser.add_argument('--responsibility', default='main', choices=['main', 'all', 'equal', 'minor'],
                        help='事故责任（交通肇事罪）')
    parser.add_argument('--has-aggravating', action='store_true', help='具有从重情节（醉驾）')
    
    parser.add_argument('--accomplice', action='store_true', help='从犯')
    parser.add_argument('--surrender', action='store_true', help='自首')
    parser.add_argument('--confess', action='store_true', help='坦白')
    parser.add_argument('--plead-guilty-in-court', action='store_true', help='当庭自愿认罪')
    parser.add_argument('--meritorious', action='store_true', help='立功')
    parser.add_argument('--return-proceeds', action='store_true', help='退赃退赔')
    parser.add_argument('--compensation', action='store_true', help='赔偿谅解')
    parser.add_argument('--reconciliation', action='store_true', help='刑事和解')
    parser.add_argument('--recidivist', action='store_true', help='累犯')
    parser.add_argument('--criminal-record', action='store_true', help='前科劣迹')
    parser.add_argument('--minor', action='store_true', help='未成年人')
    parser.add_argument('--first-offense', action='store_true', help='初犯偶犯')
    parser.add_argument('--plea-guilty', action='store_true', help='认罪认罚')
    parser.add_argument('--plea-stage', default='trial',
                        choices=['investigation', 'prosecution', 'trial'],
                        help='认罪认罚阶段')
    
    parser.add_argument('-o', '--output', help='输出 Word 报告路径')
    parser.add_argument('--case-library', help='本地案例库路径')
    
    args = parser.parse_args()
    
    result, err = predict_outcome(
        crime=args.crime, amount=args.amount, bac=args.bac,
        injury_level=args.injury_level, victims=args.victims, times=args.times,
        deaths=args.deaths, serious_injuries=args.serious_injuries,
        profit=args.profit, bet_amount=args.bet_amount, players=args.players,
        tax_amount=args.tax_amount, responsibility=args.responsibility,
        has_aggravating=args.has_aggravating,
        accomplice=args.accomplice, surrender=args.surrender,
        confess=args.confess, plead_guilty_in_court=args.plead_guilty_in_court,
        meritorious=args.meritorious, return_proceeds=args.return_proceeds,
        compensation=args.compensation, reconciliation=args.reconciliation,
        recidivist=args.recidivist, criminal_record=args.criminal_record,
        minor=args.minor, first_offense=args.first_offense,
        plea_guilty=args.plea_guilty, plea_stage=args.plea_stage,
        case_library_dir=args.case_library,
    )
    
    if result is None:
        print(f"预测失败: {err}")
        sys.exit(1)
    
    print(f"\n{'='*50}")
    print(f"罪名: {result['crime']}")
    print(f"基准刑: {result['base_months']:.1f} 个月")
    print(f"预测刑期: {result['final_months']:.1f} 个月")
    lower, upper = result['sentence_range']
    print(f"预计区间: {lower:.1f} ~ {upper:.1f} 个月")
    print(f"缓刑概率: {result['probation_prob']*100:.0f}%")
    print(f"{'='*50}")
    print("结果分布预测:")
    for k, v in result['distribution'].items():
        print(f"  {k}: {v*100:.0f}%")
    print(f"相似案例: {len(result['similar_cases'])} 例")
    
    if args.output:
        md_output = Path(args.output).with_suffix(".md")
        md_content = generate_markdown_report(
            crime=result['crime'],
            amount=result['amount'],
            base_months=result['base_months'],
            final_months=result['final_months'],
            adjustments=result['adjustments'],
            probation_prob=result['probation_prob'],
            sentence_range=result['sentence_range'],
            distribution=result['distribution'],
            similar_cases=result['similar_cases'],
            output_path=str(md_output),
        )
        save_word_report(md_content, args.output)
        print(f"\nWord报告已保存: {args.output}")


if __name__ == '__main__':
    main()
