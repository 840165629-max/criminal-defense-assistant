#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
结构化路由查询脚本
将 SKILL.md 中"罪名→辩点/知识文件/类案库""阶段→模块/脚本/模板""案件特征→跨专业知识库"
"任务关键词→处理路径"四级路由表结构化为 config/routing_table.json，供接案与办案时查询。

设计目的：SKILL.md 中的路由规则依赖 LLM 阅读理解，本脚本将其变为可查询的结构化数据，
agent 接到案件后先查路由卡，再按卡加载知识文件，避免该读的文件漏读。

用法:
  python3 scripts/route.py case <罪名> [--stage <阶段>]   案件路由卡（接案第一步）
  python3 scripts/route.py crime <罪名>                   罪名路由（辩点/类案/审查清单）
  python3 scripts/route.py stage <阶段>                   阶段路由（模块/脚本/模板）
  python3 scripts/route.py evidence <案件特征描述>         跨专业知识库与分析器路由
  python3 scripts/route.py task <任务描述>                 任务关键词路由
  python3 scripts/route.py list crimes|stages|tasks       列出支持的查询键

示例:
  python3 scripts/route.py case 诈骗罪 --stage 审查起诉
  python3 scripts/route.py evidence 卷里有审计报告和资金流向图
  python3 scripts/route.py task 需要生成取保候审申请书
"""
import argparse
import difflib
import json
import sys
from pathlib import Path


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def load_table():
    path = get_skill_path() / "config" / "routing_table.json"
    if not path.exists():
        print(f"错误: 路由表不存在: {path}")
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fuzzy_key(name, keys, label):
    match = difflib.get_close_matches(name, keys, n=1, cutoff=0.6)
    if match:
        print(f"提示: 未找到「{label}」“{name}”，您是不是要找“{match[0]}”？")
    else:
        print(f"支持查询: {'、'.join(keys)}")
    sys.exit(1)


def print_route(title, pairs):
    print(f"{'=' * 14} {title} {'=' * 14}")
    for k, v in pairs:
        if v is None or v == [] or v == "":
            continue
        if isinstance(v, list):
            v = "\n  ".join([""] + [f"· {item}" for item in v])
            print(f"{k}:{v}")
        else:
            print(f"{k}: {v}")
    print()


def cmd_crime(table, name):
    crimes = table["crimes"]
    if name not in crimes:
        fuzzy_key(name, list(crimes.keys()), "罪名")
    c = crimes[name]
    pairs = [("内置辩护要点", c["defense_points"])]
    if not c["defense_points"]:
        pairs = [("内置辩护要点", "（本罪名未内置速查辩点，直接读取深度参考文件提取）")]
    pairs += [
        ("深度论证文件", c["deep_references"]),
        ("类案库", c["case_library"]),
        ("刑事审判参考", f"{c['case_reference']}（{c['case_reference_category']}类）"),
        ("证据审查清单", c["evidence_checklist"]),
    ]
    print_route(f"罪名路由 · {name}", pairs)


def cmd_stage(table, name):
    stages = table["stages"]
    if name not in stages:
        fuzzy_key(name, list(stages.keys()), "阶段")
    st = stages[name]
    print_route(f"阶段路由 · {name}", [
        ("对应模块", st["modules"]),
        ("调用脚本", st["scripts"]),
        ("文书模板", st["templates"]),
        ("注意", st["notes"]),
    ])


def cmd_evidence(table, desc):
    hits = [r for r in table["evidence_routes"]
            if any(k in desc for k in r["keywords"])]
    if not hits:
        print(f"未匹配到跨专业路由: {desc}")
        print("已覆盖特征: 审计/资金流向/流水、伤情/死因/法医学、精神病/供述自愿性/心理学")
        print("通用加载: references/34_高发罪名证据审查清单.md；其余专业问题标注「需咨询专业人士/申请专家辅助人」")
        return
    for r in hits:
        print_route("跨专业证据路由", [
            ("强制加载知识文件", r["load"]),
            ("专项分析器", r["analyzers"] or "（无）"),
            ("证据审查清单", r["checklist"]),
            ("边界", r["note"]),
        ])


def cmd_task(table, desc):
    hits = [r for r in table["task_routes"]
            if any(k.lower() in desc.lower() for k in r["keywords"])]
    if not hits:
        print(f"未匹配到任务路由: {desc}")
        print("常用入口: 文书生成走 word_generator 流水线；法条检索走 query_laws；"
              "OCR 按清晰度选 ocr_evidence_extractor / paddleocr_vl")
        return
    for r in hits:
        print_route(f"任务路由 · {r['modules']}", [
            ("处理路径", r["route"]),
        ])


def cmd_case(table, crime_name, stage=None):
    print("【案件路由卡】接案第一步：按本卡加载资源后再开始分析\n")
    cmd_crime(table, crime_name)
    if stage:
        cmd_stage(table, stage)
    print("通用强制规则:")
    print("  · 所有文书生成前必须前置双源检索（pre_generation_research.py）")
    print("  · 文书抬头必须按用户提供的办案单位填写，禁止推断")
    print("  · 涉专业证据先跑: route.py evidence <特征描述>")


def cmd_list(table, which):
    if which in ("crimes", "罪名"):
        print("支持罪名: " + "、".join(table["crimes"].keys()))
    elif which in ("stages", "阶段"):
        print("支持阶段: " + "、".join(table["stages"].keys()))
    elif which in ("tasks", "任务"):
        for r in table["task_routes"]:
            print(f"  {r['modules']}: {'/'.join(r['keywords'][:4])}")
    else:
        print("用法: route.py list crimes|stages|tasks")


def main():
    parser = argparse.ArgumentParser(description="刑事辩护助手结构化路由查询")
    sub = parser.add_subparsers(dest="cmd")

    p_case = sub.add_parser("case", help="案件路由卡（接案第一步）")
    p_case.add_argument("crime", help="罪名，如 诈骗罪")
    p_case.add_argument("--stage", default=None, help="案件阶段，如 侦查/审查起诉/审判")

    p_crime = sub.add_parser("crime", help="罪名路由")
    p_crime.add_argument("crime")

    p_stage = sub.add_parser("stage", help="阶段路由")
    p_stage.add_argument("stage")

    p_evi = sub.add_parser("evidence", help="跨专业证据路由")
    p_evi.add_argument("desc", help="案件特征描述")

    p_task = sub.add_parser("task", help="任务关键词路由")
    p_task.add_argument("desc", help="任务描述")

    p_list = sub.add_parser("list", help="列出支持的查询键")
    p_list.add_argument("which")

    args = parser.parse_args()
    table = load_table()

    if args.cmd == "case":
        cmd_case(table, args.crime, args.stage)
    elif args.cmd == "crime":
        cmd_crime(table, args.crime)
    elif args.cmd == "stage":
        cmd_stage(table, args.stage)
    elif args.cmd == "evidence":
        cmd_evidence(table, args.desc)
    elif args.cmd == "task":
        cmd_task(table, args.desc)
    elif args.cmd == "list":
        cmd_list(table, args.which)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
