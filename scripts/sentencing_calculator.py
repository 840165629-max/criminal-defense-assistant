#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量刑计算辅助工具 v2.0
根据浙江省量刑指导意见及司法实践，快速估算量刑区间。
新增：同情节案例检索、量刑情节瀑布图、Word版量刑辩护意见书附件。

用法示例:
  python3 sentencing_calculator.py \
    --crime 盗窃罪 \
    --amount 50000 \
    --plea-guilty --return-proceeds --first-offense \
    --generate-report -o ~/报告/量刑辩护意见书附件.docx
"""

import argparse
import glob
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def _set_chinese_font():
    if not HAS_MATPLOTLIB:
        return
    candidates = ['Arial Unicode MS', 'Heiti TC', 'STHeiti', 'PingFang SC', 'SimHei']
    for font_name in candidates:
        try:
            path = font_manager.findfont(font_name)
            if 'DejaVu' not in path:
                prop = font_manager.FontProperties(fname=path)
                plt.rcParams['font.family'] = prop.get_name()
                break
        except Exception:
            continue
    plt.rcParams['axes.unicode_minus'] = False


def calculate_fraud(amount, circumstances):
    """诈骗罪量刑计算"""
    if amount < 6000:
        return None, "数额未达追诉标准（浙江省6000元）"
    elif amount < 100000:
        base_start = 0.25
        increase = (amount - 6000) / 2000
        base = base_start + increase
    elif amount < 500000:
        base_start = 42
        increase = (amount - 100000) / 5000
        base = base_start + increase
    else:
        base_start = 132
        increase = (amount - 500000) / 30000
        base = base_start + increase
    return base, "诈骗罪"


def calculate_theft(amount, circumstances):
    """盗窃罪量刑计算"""
    if amount < 3000:
        return None, "数额未达追诉标准（浙江省3000元）"
    elif amount < 80000:
        base_start = 0.25
        increase = (amount - 3000) / 1000
        base = base_start + increase
    elif amount < 400000:
        base_start = 42
        increase = (amount - 80000) / 4000
        base = base_start + increase
    else:
        base_start = 132
        increase = (amount - 400000) / 20000
        base = base_start + increase
    return base, "盗窃罪"


def calculate_intentional_injury(level, victims=1):
    """故意伤害罪量刑计算"""
    levels = {
        '轻伤二级': 12,
        '轻伤一级': 18,
        '重伤二级': 48,
        '重伤一级': 66,
        '死亡': 150,
    }
    base = levels.get(level, 12)
    if victims > 1:
        base += (victims - 1) * 12
    return base, "故意伤害罪"


def calculate_dangerous_driving(bac, has_aggravating=False):
    """危险驾驶罪（醉驾）量刑计算"""
    if bac < 80:
        return None, "未达到醉驾标准（80mg/100ml）"
    elif bac < 150 and not has_aggravating:
        base = 1.5
    elif bac < 200:
        base = 2.5
    elif bac < 250:
        base = 3.5
    else:
        base = 5.0
    extra = ((bac - 80) // 10) * 0.5
    base = max(base, 1.5 + extra)
    return base, "危险驾驶罪"


def calculate_traffic_accident(deaths=0, serious_injuries=0, responsibility='main', compensation=False):
    """交通肇事罪量刑计算"""
    if deaths >= 1 and responsibility in ['main', 'all']:
        base = 18
    elif serious_injuries >= 3 and responsibility in ['main', 'all']:
        base = 18
    elif deaths >= 3 and responsibility == 'equal':
        base = 18
    else:
        base = 9
    return base, "交通肇事罪"


def calculate_mastermind(amount):
    """帮信罪量刑计算"""
    if amount < 200000:
        base_start = 0.25
        increase = (amount - 200000) / 50000
        base = max(0.25, base_start + increase)
    else:
        base_start = 0.25
        increase = (amount - 200000) / 50000
        base = base_start + increase
    if amount >= 1000000:
        base = max(base, 9.0)
    return base, "帮助信息网络犯罪活动罪"


def calculate_concealment(amount):
    """掩隐罪量刑计算"""
    if amount < 100000:
        base_start = 0.25
        increase = max(0, (amount - 100000) / 30000)
        base = base_start + increase
    elif amount < 500000:
        base_start = 42
        increase = (amount - 100000) / 150000 * 12
        base = base_start + increase
    else:
        base_start = 42
        increase = (amount - 500000) / 150000 * 12
        base = base_start + increase + 12
    return base, "掩饰、隐瞒犯罪所得罪"


def calculate_false_vat(tax_amount):
    """虚开增值税专用发票罪量刑计算"""
    if tax_amount < 100000:
        return None, "税额未达追诉标准（10万元）"
    elif tax_amount < 500000:
        base_start = 0.25
        increase = (tax_amount - 100000) / 30000
        base = base_start + increase
    elif tax_amount < 5000000:
        base_start = 42
        increase = (tax_amount - 500000) / 150000
        base = base_start + increase
    else:
        base_start = 132
        increase = (tax_amount - 5000000) / 1500000
        base = base_start + increase
    return base, "虚开增值税专用发票罪"


def calculate_robbery(times=1, amount=0):
    """抢劫罪量刑计算"""
    if times == 1:
        base = 54
    elif times == 2:
        base = 90
    else:
        base = 90 + (times - 2) * 30
    if amount > 0:
        base += amount / 4000
    return base, "抢劫罪"


def calculate_gambling(profit=0, bet_amount=0, players=0):
    """开设赌场罪量刑计算"""
    is_severe = profit >= 30000 or bet_amount >= 300000 or players >= 120
    if is_severe:
        base = 66
        if profit > 30000:
            base += (profit - 30000) / 10000
        if bet_amount > 300000:
            base += (bet_amount - 300000) / 100000
        if players > 120:
            base += (players - 120) / 40
    else:
        base = 9
        if profit > 5000:
            base += (profit - 5000) / 1500
        if bet_amount > 50000:
            base += (bet_amount - 50000) / 15000
        if players > 20:
            base += (players - 20) / 6
    return base, "开设赌场罪"


def calculate_illegal_business(amount):
    """非法经营罪量刑计算"""
    if amount < 50000:
        return None, "数额未达一般追诉标准（参考烟草5万元）"
    elif amount < 250000:
        base_start = 0.25
        increase = (amount - 50000) / 15000
        base = base_start + increase
    else:
        base_start = 42
        increase = (amount - 250000) / 75000
        base = base_start + increase
    return base, "非法经营罪"


def apply_circumstances(base_months, circumstances):
    """应用量刑情节调节"""
    adjustments = []
    total_adjustment = 0.0
    
    if circumstances.get('accomplice'):
        adj = -0.35
        adjustments.append(('从犯', adj))
        total_adjustment += adj
    
    if circumstances.get('surrender'):
        adj = -0.30
        adjustments.append(('自首', adj))
        total_adjustment += adj
    
    if circumstances.get('confess'):
        adj = -0.15
        adjustments.append(('坦白', adj))
        total_adjustment += adj
    
    if circumstances.get('plead_guilty_in_court'):
        adj = -0.08
        adjustments.append(('当庭自愿认罪', adj))
        total_adjustment += adj
    
    if circumstances.get('meritorious'):
        adj = -0.15
        adjustments.append(('立功', adj))
        total_adjustment += adj
    
    if circumstances.get('return_proceeds'):
        adj = -0.20
        adjustments.append(('退赃退赔', adj))
        total_adjustment += adj
    
    if circumstances.get('compensation'):
        adj = -0.30
        adjustments.append(('赔偿谅解', adj))
        total_adjustment += adj
    
    if circumstances.get('reconciliation'):
        adj = -0.40
        adjustments.append(('刑事和解', adj))
        total_adjustment += adj
    
    if circumstances.get('recidivist'):
        adj = 0.25
        adjustments.append(('累犯', adj))
        total_adjustment += adj
    
    if circumstances.get('criminal_record'):
        adj = 0.08
        adjustments.append(('前科劣迹', adj))
        total_adjustment += adj
    
    if circumstances.get('minor'):
        adj = -0.35
        adjustments.append(('未成年人', adj))
        total_adjustment += adj
    
    if circumstances.get('first_offense'):
        adj = -0.10
        adjustments.append(('初犯偶犯', adj))
        total_adjustment += adj
    
    if circumstances.get('plea_guilty'):
        stage = circumstances.get('plea_stage', 'trial')
        if stage == 'investigation':
            adj = -0.25
        elif stage == 'prosecution':
            adj = -0.18
        else:
            adj = -0.10
        adjustments.append((f'认罪认罚（{stage}）', adj))
        total_adjustment += adj
    
    limited = False
    exempt_tags = {'未成年人', '从犯'}
    has_exempt = any(tag in [a[0] for a in adjustments] for tag in exempt_tags)
    if total_adjustment < -0.60 and not has_exempt:
        total_adjustment = -0.60
        limited = True
    
    final = base_months * (1 + total_adjustment)
    final = max(0, final)
    
    return final, adjustments, limited


# =============================================================================
# v2.0 新增：相似案例检索、图表生成、Word报告
# =============================================================================


def search_similar_cases(crime, tags, case_library_dir=None):
    """
    根据罪名和情节标签，从 case-library 中检索相似案例。
    返回匹配度最高的案例列表。
    """
    if case_library_dir is None:
        case_library_dir = Path(__file__).parent.parent / "case-library"
    else:
        case_library_dir = Path(case_library_dir)

    cases = []
    for f in sorted(case_library_dir.rglob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("crime") != crime:
            continue
        case_tags = set(data.get("tags", []))
        query_tags = set(tags)
        match_count = len(case_tags & query_tags)
        if match_count > 0 or not tags:
            cases.append({
                "file": f.name,
                "match_count": match_count,
                "tags": list(case_tags),
                "outcome": data.get("outcome", ""),
                "court": data.get("court", ""),
                "date": data.get("date", ""),
                "gist": data.get("gist", ""),
                "reference_value": data.get("reference_value", ""),
            })

    cases.sort(key=lambda x: -x["match_count"])
    return cases[:5]


def generate_adjustment_chart(base_months, final_months, adjustments, output_path):
    """
    生成量刑情节影响瀑布图。
    """
    if not HAS_MATPLOTLIB:
        return None
    _set_chinese_font()

    labels = ["基准刑"]
    values = [base_months]
    colors = ["#3498db"]

    cumulative = base_months
    for name, adj in adjustments:
        delta = cumulative * adj
        labels.append(name)
        values.append(delta)
        colors.append("#2ecc71" if delta < 0 else "#e74c3c")
        cumulative += delta

    # 如果最终刑期与累加结果有差异（由于限制60%等），添加一个"限制调整"项
    if abs(cumulative - final_months) > 0.01:
        labels.append("调节限制/其他")
        values.append(final_months - cumulative)
        colors.append("#9b59b6")
        cumulative = final_months

    labels.append("预测刑期")
    values.append(cumulative)
    colors.append("#1abc9c")

    fig, ax = plt.subplots(figsize=(10, 6))
    x = range(len(labels))
    bars = ax.bar(x, values, color=colors, edgecolor="white", linewidth=1.2)

    # 在柱子上方/下方标注数值
    for bar, val in zip(bars, values):
        height = bar.get_height()
        if height >= 0:
            ax.annotate(f'{height:.1f}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points",
                        ha='center', va='bottom', fontsize=9)
        else:
            ax.annotate(f'{height:.1f}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, -10), textcoords="offset points",
                        ha='center', va='top', fontsize=9)

    ax.axhline(0, color='black', linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha='right')
    ax.set_ylabel('刑期（月）')
    ax.set_title('量刑情节调节效果图')
    ax.grid(axis='y', linestyle='--', alpha=0.4)
    plt.tight_layout()
    plt.savefig(str(output_path), dpi=200, bbox_inches='tight', facecolor='white')
    plt.close()
    return str(output_path)


def format_sentence_months(months):
    """将月数格式化为 X年Y个月 """
    if months < 1:
        return "免予刑事处罚或拘役/管制"
    years = int(months) // 12
    remaining = int(months) % 12
    if years == 0:
        return f"{remaining}个月"
    elif remaining == 0:
        return f"{years}年"
    else:
        return f"{years}年{remaining}个月"


def generate_markdown_report(
    crime, amount, base_months, final_months, adjustments, limited,
    similar_cases, chart_path, output_path, region="浙江省",
):
    """生成量刑辩护意见书附件（Markdown）"""
    total_adj = sum(adj for _, adj in adjustments)
    if total_adj > 0.60:
        total_adj = 0.60
    elif total_adj < -0.60:
        total_adj = -0.60

    lines = [
        "# 量刑计算与类案分析报告",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**参考标准**：{region}量刑指导意见及司法实践",
        "",
        "## 一、案件基本信息",
        "",
        f"- **罪名**：{crime}",
    ]
    if amount > 0:
        lines.append(f"- **涉案金额/数额**：{amount:,.0f} 元")
    lines.extend([
        "",
        "## 二、基准刑与预测刑期",
        "",
        f"- **基准刑**：{base_months:.1f} 个月（约 {format_sentence_months(base_months)}）",
        f"- **合计调节幅度**：{total_adj:+.1%}",
        f"- **预测刑期**：{final_months:.1f} 个月（约 {format_sentence_months(final_months)}）",
    ])
    if limited:
        lines.append("> 注：同向调节幅度已按指导意见限制在60%以内（未成年人、从犯除外）。")
    lines.append("")

    lines.extend([
        "## 三、量刑情节分析",
        "",
        "| 情节 | 调节比例 | 影响方向 |",
        "|------|----------|----------|",
    ])
    for name, adj in adjustments:
        direction = "减轻" if adj < 0 else "加重"
        lines.append(f"| {name} | {adj:+.0%} | {direction} |")
    lines.append("")

    lines.extend([
        "## 四、相似案例检索",
        "",
        f"从本地案例库中检索到 {len(similar_cases)} 例相似案例，供量刑辩护参考：",
        "",
    ])
    if similar_cases:
        for idx, case in enumerate(similar_cases, 1):
            lines.append(f"### 案例 {idx}：{case['outcome']}")
            lines.append(f"- **审理法院**：{case['court']}（{case['date']}）")
            lines.append(f"- **匹配标签**：{', '.join(case['tags'])}")
            lines.append(f"- **案件摘要**：{case['gist'][:120]}...")
            lines.append(f"- **参考价值**：{case['reference_value'][:120]}...")
            lines.append("")
    else:
        lines.append("> 本地案例库中暂未检索到高度相似的案例。")
        lines.append("")

    if chart_path and Path(chart_path).exists():
        lines.extend([
            "## 五、量刑情节调节效果图",
            "",
            f"![量刑情节调节效果图]({Path(chart_path).name})",
            "",
        ])

    lines.extend([
        "## 六、缓刑评估与策略建议",
        "",
    ])
    can_probation = True
    probation_reasons = []
    if any(name == "累犯" for name, _ in adjustments):
        can_probation = False
        probation_reasons.append("累犯一般不适用缓刑")
    if final_months > 36:
        can_probation = False
        probation_reasons.append("预估刑期超过3年，不符合缓刑刑期条件")

    if can_probation:
        lines.append("**缓刑评估**：在当前情节组合下，存在争取缓刑的空间。")
    else:
        lines.append("**缓刑评估**：一般不适用缓刑。")
        for r in probation_reasons:
            lines.append(f"- {r}")

    lines.extend([
        "",
        "**策略建议**：",
        "1. 重点关注基准刑计算的准确性，核实涉案金额/数额认定是否有误。",
        "2. 对于已具备的量刑情节，应在辩护词中充分论证，并引用本地同类案例。",
        "3. 对于尚不具备但可能争取的情节（如退赃退赔、赔偿谅解），建议尽快落实。",
        "4. 认罪认罚越早，从宽幅度越大；如案件存在重大程序或实体问题，应谨慎权衡是否认罪认罚。",
        "",
        "---",
        "> **免责声明**：本报告由AI基于浙江省量刑指导意见及本地案例库自动生成，估算结果仅供参考，实际量刑由人民法院根据案件具体情况综合判定。",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 量刑分析报告已保存: {output_path}")
    return content


def main():
    parser = argparse.ArgumentParser(description='量刑计算辅助工具 v2.0')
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
    
    # 量刑情节开关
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
    
    # v2.0 新增
    parser.add_argument('--generate-report', action='store_true', help='生成Word版量刑分析报告')
    parser.add_argument('--output', '-o', help='输出报告路径（.docx）')
    parser.add_argument('--case-library', help='本地案例库路径（默认使用项目自带的case-library）')
    
    args = parser.parse_args()
    
    # 计算基准刑
    crime = args.crime
    if crime == '诈骗罪':
        base, msg = calculate_fraud(args.amount, {})
    elif crime == '盗窃罪':
        base, msg = calculate_theft(args.amount, {})
    elif crime == '故意伤害罪':
        base, msg = calculate_intentional_injury(args.injury_level, args.victims)
    elif crime == '抢劫罪':
        base, msg = calculate_robbery(args.times, args.amount)
    elif crime == '交通肇事罪':
        base, msg = calculate_traffic_accident(args.deaths, args.serious_injuries, args.responsibility)
    elif crime == '开设赌场罪':
        base, msg = calculate_gambling(args.profit, args.bet_amount, args.players)
    elif crime == '非法经营罪':
        base, msg = calculate_illegal_business(args.amount)
    elif crime == '危险驾驶罪':
        base, msg = calculate_dangerous_driving(args.bac, args.has_aggravating)
    elif crime == '帮信罪':
        base, msg = calculate_mastermind(args.amount)
    elif crime == '掩隐罪':
        base, msg = calculate_concealment(args.amount)
    elif crime == '虚开增值税专用发票罪':
        base, msg = calculate_false_vat(args.tax_amount)
    else:
        print(f"不支持的罪名: {crime}")
        sys.exit(1)
    
    if base is None:
        print(f"计算结果: {msg}")
        sys.exit(0)
    
    # 应用量刑情节
    circumstances = {
        'accomplice': args.accomplice,
        'surrender': args.surrender,
        'confess': args.confess,
        'plead_guilty_in_court': args.plead_guilty_in_court,
        'meritorious': args.meritorious,
        'return_proceeds': args.return_proceeds,
        'compensation': args.compensation,
        'reconciliation': args.reconciliation,
        'recidivist': args.recidivist,
        'criminal_record': args.criminal_record,
        'minor': args.minor,
        'first_offense': args.first_offense,
        'plea_guilty': args.plea_guilty,
        'plea_stage': args.plea_stage,
    }
    
    final, adjustments, limited = apply_circumstances(base, circumstances)
    total_adj = sum(adj for _, adj in adjustments)
    if total_adj > 0.60:
        total_adj = 0.60
    elif total_adj < -0.60:
        total_adj = -0.60
    
    # 输出结果
    print(f"\n{'='*50}")
    print(f"罪名: {crime}")
    print(f"基准刑: {base:.1f} 个月")
    print(f"{'='*50}")
    print("量刑情节调节:")
    for name, adj in adjustments:
        print(f"  {name}: {adj:+.0%}")
    if limited:
        print("  (注: 同向调节幅度已限制在60%以内)")
    print(f"  合计调节: {total_adj:+.1%}")
    print(f"{'='*50}")
    print(f"预测刑期: {final:.1f} 个月")
    if final >= 120:
        print(f"          ≈ {final/12:.1f} 年")
    elif final < 1:
        print(f"          ≈ {final*30:.0f} 天")
    else:
        years = int(final // 12)
        months = int(final % 12)
        if years > 0:
            print(f"          ≈ {years} 年 {months} 个月")
        else:
            print(f"          ≈ {months} 个月")
    print(f"{'='*50}")
    
    # 策略建议
    print("\n量刑辩护策略建议:")
    if final <= 6 and crime not in ['危险驾驶罪']:
        print("  - 刑期较短，重点争取缓刑或相对不起诉")
    if args.compensation and args.surrender and final <= 36:
        print("  - 赔偿谅解+自首，缓刑概率较高")
    if crime == '危险驾驶罪' and args.bac < 170 and not args.has_aggravating:
        print("  - 酒精含量<170mg且无从重情节，可争取不起诉或缓刑")
    if args.plea_guilty and args.plea_stage == 'investigation':
        print("  - 侦查阶段认罪认罚，从宽幅度最大")
    if not args.return_proceeds and not args.compensation and base > 0:
        print("  - 建议尽快退赃退赔，可再减少10%-30%基准刑")
    if not args.surrender and not args.confess:
        print("  - 如具备自首或坦白条件，建议尽早争取")

    # v2.0：生成报告
    if args.generate_report and args.output:
        # 构造检索标签
        search_tags = []
        if args.accomplice:
            search_tags.append("从犯")
        if args.surrender:
            search_tags.append("自首")
        if args.confess:
            search_tags.append("坦白")
        if args.meritorious:
            search_tags.append("立功")
        if args.return_proceeds:
            search_tags.append("退赃")
        if args.compensation:
            search_tags.append("谅解")
        if args.minor:
            search_tags.append("未成年人")
        if args.plea_guilty:
            search_tags.append("认罪认罚")

        similar_cases = search_similar_cases(crime, search_tags, args.case_library)

        output_path = Path(args.output)
        chart_path = None
        if HAS_MATPLOTLIB:
            chart_path = output_path.with_suffix(".png")
            generate_adjustment_chart(base, final, adjustments, chart_path)

        md_output = output_path.with_suffix(".md")
        md_content = generate_markdown_report(
            crime=crime,
            amount=args.amount or args.profit or args.bet_amount or args.tax_amount or 0,
            base_months=base,
            final_months=final,
            adjustments=adjustments,
            limited=limited,
            similar_cases=similar_cases,
            chart_path=chart_path,
            output_path=str(md_output),
        )
        save_word_report(md_content, str(output_path))
        if chart_path:
            print(f"\n图表已保存: {chart_path}")
        print(f"Word报告已保存: {output_path}")


if __name__ == '__main__':
    main()
