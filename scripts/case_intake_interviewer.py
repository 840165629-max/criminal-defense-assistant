#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
案情补全问卷生成器

根据已收集的案情信息，自动生成待收集信息的结构化问卷。

用法示例:
  python3 case_intake_interviewer.py \
    --crime 诈骗罪 \
    --stage 审查起诉 \
    --has-arrest \
    --output ~/Desktop/张三案_案情补全问卷.md
"""

import argparse
from datetime import datetime
from pathlib import Path


def get_questionnaire(crime, stage, has_arrest=False, has_indictment=False,
                     has_bail=False, has_plea=False):
    """生成案情补全问卷"""
    
    sections = []
    
    # ===== 通用基础信息 =====
    sections.append({
        'title': '一、基础信息（所有案件必填）',
        'items': [
            ('嫌疑人/被告人姓名', '确定案件主体'),
            ('出生日期及身份证号码', '确认刑事责任年龄、未成年人保护适用'),
            ('户籍地址与现住址', '确定管辖、社会调查评估'),
            ('职业及工作单位', '评估社会关系、单位犯罪可能性'),
            ('文化程度', '影响主观明知判断、笔录真实性审查'),
            ('婚姻及家庭状况', '评估社会危险性、缓刑适用条件'),
            ('是否系初犯偶犯', '重要的量刑从宽情节'),
            ('是否有前科劣迹或犯罪记录', '影响累犯认定、缓刑适用'),
        ]
    })
    
    # ===== 强制措施与时间线 =====
    time_items = [
        ('拘留日期及收到《拘留通知书》的时间', '黄金37天计算起点'),
    ]
    if has_arrest:
        time_items.append(('逮捕日期及批准逮捕机关', '侦查羁押期限计算起点'))
    if has_bail:
        time_items.append(('取保候审/监视居住决定日期及期限', '强制措施变更节点'))
    time_items.extend([
        ('移送审查起诉日期（如已知）', '审查起诉阶段工作准备'),
        ('提起公诉日期（如已知）', '审判阶段工作准备'),
        ('一审开庭日期（如已知）', '庭前准备时间规划'),
    ])
    sections.append({
        'title': '二、强制措施与程序节点',
        'items': time_items
    })
    
    # ===== 按罪名的专项信息 =====
    if crime in ['诈骗罪', '盗窃罪', '抢劫罪', '非法经营罪', '虚开增值税专用发票罪',
                 '帮助信息网络犯罪活动罪', '掩饰、隐瞒犯罪所得罪']:
        sections.append({
            'title': f'三、{crime}专项信息',
            'items': [
                ('公安机关/检察院认定的犯罪数额', '数额是定罪量刑的核心'),
                ('该数额的计算依据及计算方式', '是否存在重复计算、多头计算'),
                ('嫌疑人实际获利金额', '退赃、违法所得追缴的依据'),
                ('是否有扣押清单？扣押了哪些财物', '涉案财物处置、合法财产保护'),
                ('是否有银行流水、转账记录、微信/支付宝记录', '资金流向审查'),
                ('被害人/受害方人数、身份、损失金额', '赔偿谅解的可能性评估'),
                ('是否已退赃退赔？金额是多少', '重要的量刑从宽情节'),
                ('是否取得被害人谅解？是否有谅解书', '缓刑适用、不起诉的重要条件'),
            ]
        })
    
    elif crime in ['故意伤害罪', '强奸罪']:
        sections.append({
            'title': f'三、{crime}专项信息',
            'items': [
                ('被害人伤情等级或损害结果', '定罪量刑的核心依据'),
                ('伤情鉴定意见出具日期及鉴定机构', '鉴定程序合法性审查'),
                ('双方事发前的关系', '影响主观故意、自愿性判断'),
                ('案发具体经过（谁先动手、是否使用工具）', '正当防卫、被害人过错认定'),
                ('是否有现场监控录像', '客观事实还原的关键证据'),
                ('是否有目击证人', '言辞证据相互印证'),
                ('事发后是否报警、救治、逃离', '自首、认罪态度评估'),
                ('被害人治疗花费及是否已赔偿', '和解、谅解的基础'),
            ]
        })
    
    elif crime == '交通肇事罪':
        sections.append({
            'title': f'三、{crime}专项信息',
            'items': [
                ('交通事故认定书内容', '责任划分是定罪核心'),
                ('事故造成的具体损害结果', '死亡人数、重伤人数、财产损失'),
                ('事故发生时天气、路况、车速', '影响事故原因分析'),
                ('是否存在酒驾、毒驾、无证驾驶等情形', '从重情节及保险公司免责事由'),
                ('是否明知发生事故而离开现场', '逃逸情节认定的关键'),
                ('是否已赔偿被害人损失并取得谅解', '缓刑适用的核心条件'),
            ]
        })
    
    elif crime in ['贪污罪', '受贿罪', '挪用公款罪', '滥用职权罪', '玩忽职守罪']:
        sections.append({
            'title': f'三、{crime}专项信息',
            'items': [
                ('嫌疑人具体职务、职级、任职时间', '国家工作人员主体认定'),
                ('监察委留置起止日期', '留置期间笔录合法性审查'),
                ('涉案每一笔的金额、时间、方式', '数额累计计算及证据链审查'),
                ('钱款最终去向', '是否用于公务、是否已退还'),
                ('是否有特定关系人、代持人', '共同受贿、隐瞒犯罪所得审查'),
                ('家属是否愿意配合退赃', '量刑从宽的重要条件'),
            ]
        })
    
    elif crime in ['走私、贩卖、运输、制造毒品罪', '非法持有毒品罪', '容留他人吸毒罪']:
        sections.append({
            'title': f'三、{crime}专项信息',
            'items': [
                ('毒品的具体种类、重量、纯度', '数量是量刑的核心'),
                ('毒品鉴定意见及鉴定程序', '鉴定合法性、含量鉴定的必要性'),
                ('是否存在特情人员或诱惑侦查', '特情引诱、犯意引诱的出罪空间'),
                ('嫌疑人在犯罪链条中的角色', '主从犯认定'),
                ('是否有吸毒史或毒品犯罪前科', '再犯、累犯的认定'),
            ]
        })
    
    else:
        sections.append({
            'title': f'三、{crime}专项信息',
            'items': [
                ('犯罪构成要件相关核心事实', '定罪基础'),
                ('犯罪数额/数量/后果', '量刑基础'),
                ('是否有被害人及损害情况', '赔偿谅解可能性'),
                ('关键物证、书证、电子数据情况', '证据审查方向'),
            ]
        })
    
    # ===== 量刑情节 =====
    sections.append({
        'title': '四、量刑情节（尽可能全部收集）',
        'items': [
            ('到案经过：自己投案/被抓获/电话通知到案', '自首认定的核心'),
            ('到案后是否如实供述犯罪事实', '坦白认定的依据'),
            ('是否有检举揭发他人犯罪的行为', '立功认定的依据'),
            ('是否已赔偿被害人损失', '赔偿谅解的前提'),
            ('是否已取得被害人谅解书', '缓刑、不起诉的重要条件'),
            ('是否已签署认罪认罚具结书', '认罪认罚从宽制度的适用'),
            ('如已签认罪认罚，量刑建议是多少', '辩护策略调整依据'),
            ('是否系未成年人、在校学生、孕妇', '特殊从宽或保护政策'),
            ('是否存在被害人过错或激化矛盾的情形', '酌定从轻情节'),
        ]
    })
    
    # ===== 程序违法线索 =====
    sections.append({
        'title': '五、程序违法线索（高度重视）',
        'items': [
            ('讯问是否在法定讯问室进行', '讯问地点合法性'),
            ('单次讯问时间是否过长（超过12小时）', '疲劳审讯风险'),
            ('是否存在殴打、威胁、引诱、欺骗等情形', '非法证据排除的核心依据'),
            ('鉴定意见是否依法告知嫌疑人', '鉴定程序合法性'),
            ('搜查、扣押是否有见证人、是否开具清单', '物证收集合法性'),
            ('是否存在超期羁押或违法延长羁押期限', '程序性辩护依据'),
        ]
    })
    
    # ===== 家属资源与态度 =====
    sections.append({
        'title': '六、家属资源与配合度',
        'items': [
            ('家属的经济承受能力及律师费预算', '影响辩护资源配置'),
            ('家属是否有退赃/赔偿的能力和意愿', '量刑从宽的操作空间'),
            ('家属是否能联系到被害人或其家属', '促成和解、谅解的可能性'),
            ('家属手头已有的证据材料清单', '补充辩护证据的来源'),
            ('家属对案件结果的预期', '管理预期、制定策略的依据'),
        ]
    })
    
    return sections


def generate_md(questionnaire, case_name=""):
    """生成Markdown格式的问卷"""
    lines = []
    title = f"{case_name} 案情信息补全问卷" if case_name else "案情信息补全问卷"
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"**生成日期**：{datetime.now().strftime('%Y年%m月%d日')}")
    lines.append("")
    lines.append("> **说明**：本问卷由AI根据案件罪名和阶段自动生成，旨在帮助家属/委托人系统梳理和补充案件关键信息。信息越完整，律师的辩护策略越精准。")
    lines.append("")
    lines.append("---")
    lines.append("")
    
    for section in questionnaire:
        lines.append(f"## {section['title']}")
        lines.append("")
        for i, (question, purpose) in enumerate(section['items'], 1):
            lines.append(f"{i}. **{question}**")
            lines.append(f"   - 目的：{purpose}")
            lines.append(f"   - 回答：________________________________________________")
            lines.append("")
        lines.append("---")
        lines.append("")
    
    lines.append("## 附：需家属准备的材料清单")
    lines.append("")
    lines.append("请家属尽可能收集以下材料复印件或照片：")
    lines.append("")
    lines.append("- [ ] 《拘留通知书》")
    lines.append("- [ ] 《逮捕通知书》（如已逮捕）")
    lines.append("- [ ] 《起诉意见书》（如已到审查起诉阶段）")
    lines.append("- [ ] 《起诉书》（如已到审判阶段）")
    lines.append("- [ ] 鉴定意见书（伤情、价格、DNA、酒精含量等）")
    lines.append("- [ ] 银行流水、转账记录、微信/支付宝记录")
    lines.append("- [ ] 谅解书、赔偿协议（如有）")
    lines.append("- [ ] 现场监控录像截图或说明（如有）")
    lines.append("- [ ] 嫌疑人病历、诊断证明（如身体有伤）")
    lines.append("- [ ] 其他与案件有关的材料")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("**请将填写完整的问卷及相关材料一并提交给律师。**")
    
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description='案情补全问卷生成器')
    parser.add_argument('--crime', '-c', required=True, help='涉嫌罪名')
    parser.add_argument('--stage', '-s', required=True, help='案件阶段')
    parser.add_argument('--case-name', '-n', help='案件名称')
    parser.add_argument('--has-arrest', action='store_true', help='已逮捕')
    parser.add_argument('--has-indictment', action='store_true', help='已提起公诉')
    parser.add_argument('--has-bail', action='store_true', help='已取保候审')
    parser.add_argument('--has-plea', action='store_true', help='已签署认罪认罚具结书')
    parser.add_argument('--output', '-o', required=True, help='输出文件路径')
    
    args = parser.parse_args()
    
    questionnaire = get_questionnaire(
        crime=args.crime,
        stage=args.stage,
        has_arrest=args.has_arrest,
        has_indictment=args.has_indictment,
        has_bail=args.has_bail,
        has_plea=args.has_plea,
    )
    
    md_content = generate_md(questionnaire, args.case_name or "")
    
    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(md_content)
    
    print(f"✅ 案情补全问卷已生成: {args.output}")


if __name__ == '__main__':
    main()
