#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
案例检索报告生成器

用法示例1：按罪名+标签检索
  python3 case_report_generator.py \
    --crime 帮信罪 \
    --tags 明知认定 \
    --output ~/Desktop/案例检索报告.docx

用法示例2：基于配置文件
  python3 case_report_generator.py \
    --config case-config.json \
    --output ~/Desktop/案例检索报告.docx

用法示例3：指定具体案例文件
  python3 case_report_generator.py \
    --cases case-library/帮信罪/xxx.json case-library/掩隐罪/yyy.json \
    --output ~/Desktop/案例检索报告.docx
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from datetime import datetime
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def load_case(case_path):
    """加载单个案例JSON文件"""
    try:
        with open(case_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载案例失败 {case_path}: {e}")
        return None


def search_cases(skill_path, crime=None, tags=None):
    """按罪名和标签搜索案例库"""
    case_lib = skill_path / 'case-library'
    results = []
    
    if crime:
        target_dirs = [case_lib / crime]
    else:
        target_dirs = [d for d in case_lib.iterdir() if d.is_dir()]
    
    for target_dir in target_dirs:
        if not target_dir.exists():
            continue
        for json_file in target_dir.glob('*.json'):
            case = load_case(json_file)
            if not case:
                continue
            if tags:
                case_tags = set(case.get('tags', []))
                search_tags = set(tags.split(',')) if isinstance(tags, str) else set(tags)
                if not case_tags & search_tags:
                    continue
            results.append(case)
    
    return results


def search_yd_cases(query, limit=5):
    """调用 yd_search.py 搜索元典案例"""
    yd_path = get_skill_path() / 'scripts' / 'yd_search.py'
    config_path = get_skill_path() / 'config' / 'search_config.json'
    has_key = False
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            has_key = bool(config.get('yd_api_key'))
        except Exception:
            pass
    if not has_key and not os.environ.get('YD_API_KEY'):
        return []
    try:
        result = subprocess.run(
            [sys.executable, str(yd_path), 'case-semantic', query, '--json'],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return data[:limit] if isinstance(data, list) else []
    except Exception as e:
        print(f"元典案例检索失败: {e}")
    return []


def search_chineselaw_cases(query, limit=5):
    """调用 chineselaw_search.py 搜索中国法律资源库案例/指导文件"""
    ch_path = get_skill_path() / 'scripts' / 'chineselaw_search.py'
    config_path = get_skill_path() / 'config' / 'search_config.json'
    has_key = False
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            has_key = bool(config.get('chineselaw_api_key'))
        except Exception:
            pass
    if not has_key and not os.environ.get('CHINESELAW_API_KEY'):
        return []
    try:
        result = subprocess.run(
            [sys.executable, str(ch_path), query, '--type', 'case', '--limit', str(limit), '--json'],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            if isinstance(data, dict) and 'error' in data:
                print(f"中国法律资源库案例检索错误: {data['error']}")
                return []
            return data[:limit] if isinstance(data, list) else []
    except Exception as e:
        print(f"中国法律资源库案例检索失败: {e}")
    return []


def generate_report_md(cases, yd_cases=None, ch_cases=None, case_name=""):
    """生成案例检索报告Markdown"""
    lines = []
    lines.append("# 案例检索报告")
    lines.append("")
    if case_name:
        lines.append(f"**关联案件**：{case_name}")
        lines.append("")
    lines.append(f"**检索日期**：{datetime.now().strftime('%Y年%m月%d日')}")
    lines.append("")
    lines.append("> **说明**：本报告由本地案例库、元典法条检索及中国法律资源库开放 API 联合生成。")
    lines.append("")
    lines.append("---")
    lines.append("")

    has_content = False
    section_index = 1

    # 元典案例
    if yd_cases:
        has_content = True
        lines.append(f"## {chr(0x4e00 + section_index - 1)}、元典检索案例")
        lines.append("")
        for i, case in enumerate(yd_cases, 1):
            lines.append(f"### 案例{i}：{case.get('title', '未知案例')}")
            lines.append("")
            lines.append(case.get('snippet', ''))
            lines.append("")
            lines.append(f"**来源**：{case.get('source', '')}")
            lines.append("")
            lines.append("---")
            lines.append("")
        section_index += 1

    # 中国法律资源库案例/指导文件
    if ch_cases:
        has_content = True
        lines.append(f"## {chr(0x4e00 + section_index - 1)}、中国法律资源库检索案例/指导文件")
        lines.append("")
        for i, case in enumerate(ch_cases, 1):
            lines.append(f"### 案例{i}：{case.get('title', '未知案例')}")
            lines.append("")
            lines.append(case.get('snippet', ''))
            lines.append("")
            lines.append(f"**来源**：{case.get('source', '')}")
            lines.append("")
            lines.append("---")
            lines.append("")
        section_index += 1
    
    # 本地案例库案例
    if cases:
        has_content = True
        # 按罪名分组
        crime_groups = {}
        for case in cases:
            c = case.get('crime', '其他')
            crime_groups.setdefault(c, []).append(case)
        
        for crime, group_cases in crime_groups.items():
            lines.append(f"## {chr(0x4e00 + section_index - 1)}、{crime}（本地案例库）")
            lines.append("")
            for i, case in enumerate(group_cases, 1):
                lines.append(f"### 案例{i}：{case.get('case_no', '未知案号')}")
                lines.append("")
                lines.append(f"- **审理法院**：{case.get('court', '')}")
                lines.append(f"- **裁判日期**：{case.get('date', '')}")
                lines.append(f"- **标签**：{', '.join(case.get('tags', []))}")
                lines.append(f"- **裁判结果**：{case.get('outcome', '')}")
                lines.append("")
                lines.append("**裁判要旨**：")
                lines.append("")
                lines.append(case.get('gist', ''))
                lines.append("")
                if case.get('reference_value'):
                    lines.append("**参考价值**：")
                    lines.append(case.get('reference_value'))
                    lines.append("")
                lines.append("---")
                lines.append("")
    
    if not has_content:
        lines.append("本次检索未找到符合条件的案例。")
    else:
        lines.append("**说明**：以上案例来源于本地案例库、中国法律资源库及公开司法数据库，仅供本案辩护参考。")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description='案例检索报告生成器')
    parser.add_argument('--config', '-c', help='配置文件路径（JSON格式）')
    parser.add_argument('--crime', '-r', help='罪名')
    parser.add_argument('--tags', '-t', help='标签（多个用逗号分隔）')
    parser.add_argument('--cases', '-f', nargs='+', help='具体案例JSON文件路径')
    parser.add_argument('--output', '-o', required=True, help='输出Word文档路径')
    parser.add_argument('--case-name', '-n', help='关联案件名称')
    parser.add_argument('--no-yd', action='store_true', help='禁用元典案例检索')
    parser.add_argument('--yd-limit', type=int, default=5, help='元典案例检索数量')
    parser.add_argument('--no-chineselaw', action='store_true', help='禁用中国法律资源库案例检索')
    parser.add_argument('--chineselaw-limit', type=int, default=5, help='中国法律资源库案例检索数量')

    args = parser.parse_args()
    skill_path = get_skill_path()
    
    cases = []
    
    # 方式1：指定具体案例文件
    if args.cases:
        for case_file in args.cases:
            case = load_case(case_file)
            if case:
                cases.append(case)
    
    # 方式2：基于配置文件
    elif args.config:
        with open(args.config, 'r', encoding='utf-8') as f:
            config = json.load(f)
        for item in config.get('cases', []):
            case_file = skill_path / 'case-library' / item['crime'] / item['file']
            case = load_case(case_file)
            if case:
                cases.append(case)
    
    # 方式3：按罪名+标签搜索
    elif args.crime or args.tags:
        cases = search_cases(skill_path, crime=args.crime, tags=args.tags)
    
    else:
        print("错误：必须提供 --cases、--config 或 --crime/--tags 之一")
        sys.exit(1)
    
    # 元典案例检索（默认启用，需配置 API Key）
    yd_cases = []
    if not args.no_yd and args.crime:
        print(f"正在调用元典检索案例：{args.crime} ...")
        yd_cases = search_yd_cases(args.crime, limit=args.yd_limit)
        if yd_cases:
            print(f"元典检索到 {len(yd_cases)} 条案例")
        else:
            print("元典未检索到案例或未配置 API Key")

    # 中国法律资源库案例检索（默认启用，需配置 API Key）
    ch_cases = []
    if not args.no_chineselaw and args.crime:
        print(f"正在调用中国法律资源库检索案例：{args.crime} ...")
        ch_cases = search_chineselaw_cases(args.crime, limit=args.chineselaw_limit)
        if ch_cases:
            print(f"中国法律资源库检索到 {len(ch_cases)} 条案例")
        else:
            print("中国法律资源库未检索到案例或未配置 API Key")

    if not cases and not yd_cases and not ch_cases:
        print("未找到符合条件的案例")

    md_content = generate_report_md(cases, yd_cases=yd_cases, ch_cases=ch_cases, case_name=args.case_name or "")
    
    # 保存Markdown
    md_path = Path(args.output).with_suffix('.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md_content)
    print(f"✅ Markdown已保存: {md_path}")
    
    # 生成Word
    success = save_word_report(md_content, args.output)
    if success:
        print(f"✅ Word已保存: {args.output}")
    else:
        print("⚠️ Word生成失败，仅保存了Markdown")


if __name__ == '__main__':
    main()
