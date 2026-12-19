#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文书生成前置检索脚本

在生成任何法律文书（阅卷笔录、辩护词、法律意见书等）之前，
强制调用元典法条检索 API 及中国法律资源库开放 API 进行法律法规和案例检索，
并将结果保存到案件工作区。

用法示例:
  python3 pre_generation_research.py \
    --name "张三" \
    --crime "帮助信息网络犯罪活动罪" \
    --queries "帮助信息网络犯罪活动罪,缓刑,明知认定" \
    --case-dir "~/Desktop/张三涉嫌帮助信息网络犯罪活动罪案材料"
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def load_config():
    """加载配置文件"""
    config_path = get_skill_path() / 'config' / 'search_config.json'
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def run_legal_search(query, source, limit=5):
    """调用 legal_search_client.py 进行检索"""
    client_path = get_skill_path() / 'scripts' / 'legal_search_client.py'
    try:
        result = subprocess.run(
            [sys.executable, str(client_path), '--query', query, '--source', source, '--limit', str(limit), '--json'],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
        else:
            print(f"  [{source}] 检索失败: {result.stderr}", file=sys.stderr)
            return []
    except Exception as e:
        print(f"  [{source}] 检索异常: {e}", file=sys.stderr)
        return []


def run_yuandian_search(mode, query, limit=5, ajlb=None):
    """调用元典 open API（prc-legal-research 封装）进行检索"""
    config = load_config()
    api_key = config.get('yuandian_api_key') or os.environ.get('YUANDIAN_API_KEY', '')
    if not api_key:
        return []

    pr_path = get_skill_path() / 'scripts' / 'prc_legal_research'
    try:
        import sys
        sys.path.insert(0, str(pr_path))
        from yuandian_api import search_fatiao, search_fagui, search_qwal, search_ptal

        if mode == 'fatiao':
            data = search_fatiao(keyword=query, sxx='现行有效', top_k=limit)
            if not data:
                return []
            return [
                {
                    'title': f"{r.get('fgmc', '')} {r.get('ft_num', '')}",
                    'source': '元典 open API',
                    'snippet': r.get('llm_content', r.get('content', ''))
                }
                for r in data
            ]
        elif mode == 'fagui':
            data = search_fagui(keyword=query, sxx='现行有效', top_k=limit)
            if not data:
                return []
            return [
                {
                    'title': r.get('fgmc', ''),
                    'source': '元典 open API',
                    'snippet': r.get('content', '')
                }
                for r in data
            ]
        elif mode == 'qwal':
            data = search_qwal(qw=query, ajlb=ajlb or '刑事案件', top_k=limit)
            if not data or not isinstance(data, dict):
                return []
            lst = data.get('lst', [])
            return [
                {
                    'title': r.get('title', r.get('ah', '')),
                    'source': '元典权威案例',
                    'snippet': r.get('content', '')[:500]
                }
                for r in lst
            ]
        elif mode == 'ptal':
            data = search_ptal(qw=query, ajlb=ajlb or '刑事案件', top_k=limit)
            if not data or not isinstance(data, dict):
                return []
            lst = data.get('lst', [])
            return [
                {
                    'title': r.get('title', r.get('ah', '')),
                    'source': '元典普通案例',
                    'snippet': r.get('content', '')[:500]
                }
                for r in lst
            ]
        return []
    except Exception as e:
        print(f"  [元典open/{mode}] 检索异常: {e}", file=sys.stderr)
        return []


def run_yd_search(mode, query, extra_args=None, limit=5):
    """调用元典检索脚本"""
    yd_path = get_skill_path() / 'scripts' / 'yd_search.py'
    config = load_config()
    if not config.get('yd_api_key') and not os.environ.get('YD_API_KEY'):
        return []  # 未配置元典 API Key，静默跳过

    cmd = [sys.executable, str(yd_path), mode, query, '--json']
    if extra_args:
        cmd.extend(extra_args)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return data[:limit] if isinstance(data, list) else []
        else:
            print(f"  [元典/{mode}] 检索失败: {result.stderr}", file=sys.stderr)
            return []
    except Exception as e:
        print(f"  [元典/{mode}] 检索异常: {e}", file=sys.stderr)
        return []


def run_chineselaw_search(mode, query, limit=5):
    """调用中国法律资源库检索脚本"""
    ch_path = get_skill_path() / 'scripts' / 'chineselaw_search.py'
    config = load_config()
    if not config.get('chineselaw_api_key') and not os.environ.get('CHINESELAW_API_KEY'):
        return []  # 未配置中国法律资源库 API Key，静默跳过

    cmd = [sys.executable, str(ch_path), query, '--type', mode, '--limit', str(limit), '--json']
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            if isinstance(data, dict) and 'error' in data:
                print(f"  [中国法律资源库/{mode}] 检索错误: {data['error']}", file=sys.stderr)
                return []
            return data[:limit] if isinstance(data, list) else []
        else:
            print(f"  [中国法律资源库/{mode}] 检索失败: {result.stderr}", file=sys.stderr)
            return []
    except Exception as e:
        print(f"  [中国法律资源库/{mode}] 检索异常: {e}", file=sys.stderr)
        return []


def dedup_results(results):
    """按 title + source 去重"""
    seen = set()
    unique = []
    for r in results:
        key = r.get('title', '') + '|' + r.get('source', '')
        if key and key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


EXPIRED_KEYWORDS = ['已废止', '已失效', '已被修订', '已被修改', '已删除', '不再适用', '废 止', '修 订']
EFFECTIVE_KEYWORDS = ['现行有效', '有效', '生效']


def validate_law_effectiveness(results):
    """校验法律法规时效性，过滤明显失效的法规，并标记待复核项"""
    valid = []
    warnings = []
    for r in results:
        title = r.get('title', '')
        snippet = r.get('snippet', '')
        combined = f"{title} {snippet}"

        # 如果明确包含失效/废止关键词，直接过滤
        if any(k in combined for k in EXPIRED_KEYWORDS):
            warnings.append(f"《{title}》疑似已失效/废止，已自动过滤，请勿在文书中引用")
            continue

        # 如果明确包含现行有效关键词，直接通过
        if any(k in combined for k in EFFECTIVE_KEYWORDS):
            valid.append(r)
            continue

        # 否则保留但标记为待复核
        valid.append(r)
        warnings.append(f"《{title}》未检测到明确的'现行有效'标识，引用前请务必人工复核时效性")

    return valid, warnings


def generate_research_word(report_md_path, suspect_name, crime_name, ref_dir):
    """调用 word_exporter 将检索报告 Markdown 转为 Word"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from word_exporter import save_word_report

    timestamp = datetime.now().strftime('%Y%m%d')
    docx_path = ref_dir / f'{timestamp}_前置法律检索报告.docx'

    try:
        md_content = report_md_path.read_text(encoding='utf-8')
        save_word_report(
            md_content, str(docx_path), doc_title='前置法律检索报告',
            suspect_name=suspect_name or '', crime_name=crime_name or '',
            skip_validation=True
        )
        return docx_path
    except Exception as e:
        print(f"  警告：Word 生成异常：{e}")
        return None


def format_case_analysis(r, index):
    """按类案检索规则格式化单个案例输出"""
    title = r.get('title', '')
    source = r.get('source', '')
    snippet = r.get('snippet', '')
    lines = [
        f"### {index}. {title}",
        f"**来源**：{source}",
        "",
        "#### （一）案情摘要",
    ]
    if snippet:
        lines.append(snippet)
    else:
        lines.append("本案基础信息未返回，请访问来源链接查看详情。")
    lines.extend([
        "",
        "#### （二）判决结果及裁判要旨",
        "（基于检索平台返回的摘要信息，完整判决文书请访问上述来源链接）",
        "",
        "#### （三）与本案的相似点",
        "- 罪名是否相同",
        "- 犯罪情节是否类似（如数额、手段、次数等）",
        "- 量刑情节是否类似（如自首、立功、退赃、认罪认罚等）",
        "- 地区是否相同或相近",
        "",
        "> 请律师结合本案具体案情，逐项对照分析相似点。",
        "",
        "#### （四）与本案的差异点",
        "- 犯罪数额、情节轻重差异",
        "- 被告人主观恶性差异",
        "- 量刑情节差异（如是否自首、是否退赃等）",
        "- 地区量刑标准差异",
        "",
        "> 请律师结合本案具体案情，逐项对照分析差异点。",
        "",
        "#### （五）对本案的参考价值",
        "- **定罪参考**：是否支持某种构成要件解释",
        "- **量刑参考**：类似情节下的量刑幅度",
        "- **辩护策略参考**：成功辩护要点或法院采纳的辩点",
        "",
        "> 请律师根据本案具体案情，评估上述参考价值。",
        "",
    ])
    return "\n".join(lines)


def save_research_report(case_dir, crime, law_results, case_results, citation_results, fatiao_results, yuandian_fatiao_results, yuandian_case_results, yd_law_results, yd_case_results, ch_law_results, ch_case_results, suspect_name='', crime_name=''):
    """保存检索报告到案件工作区（Markdown + Word 双输出）"""
    case_dir = Path(case_dir).expanduser()
    ref_dir = case_dir / '04_references'
    ref_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d')
    report_path = ref_dir / f'{timestamp}_前置法律检索报告.md'

    # 时效性校验
    all_law_results = (fatiao_results or []) + (citation_results or []) + (ch_law_results or []) + (yuandian_fatiao_results or []) + (yd_law_results or []) + (law_results or [])
    valid_laws, effectiveness_warnings = validate_law_effectiveness(dedup_results(all_law_results))

    # 将校验后的结果重新分类（简单按原始来源大致拆分，主要保证整体有效）
    # 实际输出时统一在"法律法规"章节展示有效法条，避免重复

    lines = []
    case_display_name = f"{suspect_name}涉嫌{crime_name}案" if suspect_name and crime_name else ""
    if case_display_name:
        lines.append(f"# {case_display_name}的前置法律检索报告")
    else:
        lines.append(f"# 前置法律检索报告")
    lines.append("")
    lines.append(f"**检索日期**：{datetime.now().strftime('%Y年%m月%d日 %H:%M')}")
    lines.append(f"**涉嫌罪名**：{crime}")
    lines.append("")
    lines.append("> **说明**：本报告由 `pre_generation_research.py` 在生成法律文书前自动调用元典法条检索 API 及中国法律资源库开放 API 生成，作为文书起草的法规与案例依据。")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 时效性校验结果
    lines.append("## 一、法律法规时效性校验")
    lines.append("")
    if effectiveness_warnings:
        for w in effectiveness_warnings:
            lines.append(f"- ⚠️ {w}")
    else:
        lines.append("- ✅ 所有检索到的法律法规均标注为现行有效，暂未发现明显失效或废止项。")
    lines.append("")
    lines.append("> **强制要求**：凡被列入上述警告列表的法律法规，严禁在正式文书中直接引用，必须先通过元典或中国法律资源库核实其最新效力状态。")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 法条精确查询结果
    if fatiao_results:
        fatiao_valid, _ = validate_law_effectiveness(fatiao_results)
        if fatiao_valid:
            lines.append("## 二、核心法条（精确查询）")
            lines.append("")
            for i, r in enumerate(fatiao_valid, 1):
                lines.append(f"### {i}. {r.get('title', '')}")
                lines.append(f"**来源**：{r.get('source', '')}")
                lines.append("")
                lines.append(r.get('snippet', ''))
                lines.append("")
            lines.append("---")
            lines.append("")

    # 法条引用校验结果
    if citation_results:
        citation_valid, _ = validate_law_effectiveness(citation_results)
        if citation_valid:
            lines.append("## 三、关联法条（智能定位）")
            lines.append("")
            for i, r in enumerate(citation_valid, 1):
                lines.append(f"### {i}. {r.get('title', '')}")
                lines.append(f"**来源**：{r.get('source', '')}")
                lines.append("")
                lines.append(r.get('snippet', ''))
                lines.append("")
            lines.append("---")
            lines.append("")

    # 中国法律资源库法条结果
    if ch_law_results:
        ch_valid, _ = validate_law_effectiveness(ch_law_results)
        if ch_valid:
            lines.append("## 四、补充法条（中国法律资源库）")
            lines.append("")
            for i, r in enumerate(ch_valid, 1):
                lines.append(f"### {i}. {r.get('title', '')}")
                lines.append(f"**来源**：{r.get('source', '')}")
                lines.append("")
                lines.append(r.get('snippet', ''))
                lines.append("")
            lines.append("---")
            lines.append("")

    # 元典 open 法条补充结果
    if yuandian_fatiao_results:
        yd_valid, _ = validate_law_effectiveness(yuandian_fatiao_results)
        if yd_valid:
            lines.append("## 五、补充法条（元典 open API）")
            lines.append("")
            for i, r in enumerate(yd_valid, 1):
                lines.append(f"### {i}. {r.get('title', '')}")
                lines.append(f"**来源**：{r.get('source', '')}")
                lines.append("")
                lines.append(r.get('snippet', ''))
                lines.append("")
            lines.append("---")
            lines.append("")

    # 元典旧版法条补充结果
    if yd_law_results:
        yd_valid, _ = validate_law_effectiveness(yd_law_results)
        if yd_valid:
            lines.append("## 六、补充法条（元典旧版检索）")
            lines.append("")
            for i, r in enumerate(yd_valid, 1):
                lines.append(f"### {i}. {r.get('title', '')}")
                lines.append(f"**来源**：{r.get('source', '')}")
                lines.append("")
                lines.append(r.get('snippet', ''))
                lines.append("")
            lines.append("---")
            lines.append("")

    # AI 综合检索结果
    if law_results:
        ai_valid, _ = validate_law_effectiveness(law_results)
        if ai_valid:
            lines.append("## 七、法规与司法解释（AI 综合检索）")
            lines.append("")
            for i, r in enumerate(ai_valid, 1):
                lines.append(f"### {i}. {r.get('title', '')}")
                lines.append(f"**来源**：{r.get('source', '')}")
                lines.append("")
                lines.append(r.get('snippet', ''))
                lines.append("")
            lines.append("---")
            lines.append("")

    # 案例检索结果（按类案检索规则格式化）
    all_cases = dedup_results((case_results or []) + (yuandian_case_results or []) + (yd_case_results or []) + (ch_case_results or []))
    if all_cases:
        lines.append("## 八、参考案例（类案检索分析）")
        lines.append("")
        lines.append("> 本部分按类案检索规则整理，每项案例包含：案情摘要、判决结果、相似点、差异点、参考价值。")
        lines.append("")
        for i, r in enumerate(all_cases, 1):
            lines.append(format_case_analysis(r, i))
        lines.append("---")
        lines.append("")

    lines.append("**本报告仅供律师工作参考，正式引用请以元典或中国法律资源库官方文本为准。**")

    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))

    # 同时生成 Word 版本
    docx_path = generate_research_word(report_path, suspect_name, crime_name, ref_dir)
    if docx_path:
        print(f"  Word 版本已生成：{docx_path}")

    return report_path


def main():
    parser = argparse.ArgumentParser(description='文书生成前置检索脚本')
    parser.add_argument('--name', '-n', required=True, help='嫌疑人姓名')
    parser.add_argument('--crime', '-c', required=True, help='涉嫌罪名')
    parser.add_argument('--queries', '-q', help='额外检索关键词（逗号分隔）')
    parser.add_argument('--case-dir', '-d', required=True, help='案件工作区路径')
    parser.add_argument('--limit', '-l', type=int, default=3, help='每种检索源返回结果数量')
    parser.add_argument('--no-yd', dest='no_yd', action='store_true', default=True, help='跳过元典旧版接口（默认跳过，旧端点已下线）')
    parser.add_argument('--with-yd', dest='no_yd', action='store_false', help='仍尝试调用元典旧版接口补充')
    args = parser.parse_args()

    case_dir = Path(args.case_dir).expanduser()
    if not case_dir.exists():
        print(f"错误：案件目录不存在 {case_dir}")
        sys.exit(1)

    queries = [args.crime]
    if args.queries:
        queries.extend([q.strip() for q in args.queries.split(',') if q.strip()])

    print(f"【前置检索开始】罪名：{args.crime} | 关键词：{queries}")

    # 3. 中国法律资源库法条检索
    print("\n[1/6] 法条语义检索（中国法律资源库）...")
    ch_law_results = []
    for q in queries[:2]:
        results = run_chineselaw_search('law', q, limit=args.limit)
        ch_law_results.extend(results)
    ch_law_results = dedup_results(ch_law_results)[:args.limit]
    print(f"  中国法律资源库法条检索完成，命中 {len(ch_law_results)} 条")

    # 4. 元典 open 法条检索（prc-legal-research）
    yuandian_fatiao_results = []
    print("\n[2/6] 法条语义检索（元典 open API）...")
    for q in queries[:2]:
        results = run_yuandian_search('fatiao', q, limit=args.limit)
        yuandian_fatiao_results.extend(results)
    yuandian_fatiao_results = dedup_results(yuandian_fatiao_results)[:args.limit]
    print(f"  元典 open 法条检索完成，命中 {len(yuandian_fatiao_results)} 条")

    # 5. 元典旧版法条补充检索
    yd_law_results = []
    if not args.no_yd:
        print("\n[3/6] 法条语义检索（元典旧版补充）...")
        for q in queries[:2]:
            results = run_yd_search('search', q, ['--sxx', '现行有效'], limit=args.limit)
            yd_law_results.extend(results)
        yd_law_results = dedup_results(yd_law_results)[:args.limit]
        print(f"  元典旧版法条检索完成，命中 {len(yd_law_results)} 条")
    else:
        print("\n[3/6] 元典旧版法条检索已跳过（--no-yd）")

    # 7. 元典 open 案例检索（prc-legal-research）
    yuandian_case_results = []
    print("\n[4/6] 案例检索（元典 open API）...")
    for q in queries[:2]:
        results_qwal = run_yuandian_search('qwal', q, limit=args.limit)
        results_ptal = run_yuandian_search('ptal', q, limit=args.limit)
        yuandian_case_results.extend(results_qwal)
        yuandian_case_results.extend(results_ptal)
    yuandian_case_results = dedup_results(yuandian_case_results)[:args.limit]
    print(f"  元典 open 案例检索完成，命中 {len(yuandian_case_results)} 条")

    # 8. 元典旧版案例补充检索
    yd_case_results = []
    if not args.no_yd:
        print("\n[5/6] 案例语义检索（元典旧版补充）...")
        for q in queries[:2]:
            results = run_yd_search('case-semantic', q, limit=args.limit)
            yd_case_results.extend(results)
        yd_case_results = dedup_results(yd_case_results)[:args.limit]
        print(f"  元典旧版案例检索完成，命中 {len(yd_case_results)} 条")
    else:
        print("\n[5/6] 元典旧版案例检索已跳过（--no-yd）")

    # 9. 中国法律资源库案例/指导文件检索
    print("\n[6/6] 案例/指导文件检索（中国法律资源库）...")
    ch_case_results = []
    for q in queries[:2]:
        results = run_chineselaw_search('case', q, limit=args.limit)
        ch_case_results.extend(results)
    ch_case_results = dedup_results(ch_case_results)[:args.limit]
    print(f"  中国法律资源库案例检索完成，命中 {len(ch_case_results)} 条")

    # 北大法宝模块已移除，以下结果恒为空
    fatiao_results, citation_results, case_results, law_results = [], [], [], []

    # 保存报告
    report_path = save_research_report(
        case_dir, args.crime, law_results, case_results, citation_results, fatiao_results, yuandian_fatiao_results, yuandian_case_results, yd_law_results, yd_case_results, ch_law_results, ch_case_results,
        suspect_name=args.name, crime_name=args.crime
    )

    print(f"\n✅ 前置检索报告已保存：{report_path}")

    summary = {
        "report_path": str(report_path),
        "fatiao_count": len(fatiao_results),
        "citation_count": len(citation_results),
        "case_count": len(case_results),
        "law_count": len(law_results),
        "yuandian_fatiao_count": len(yuandian_fatiao_results),
        "yuandian_case_count": len(yuandian_case_results),
        "yd_law_count": len(yd_law_results),
        "yd_case_count": len(yd_case_results),
        "ch_law_count": len(ch_law_results),
        "ch_case_count": len(ch_case_results),
        "sample_cases": [r.get('title', '') for r in (case_results or yd_case_results or ch_case_results)[:2]],
        "sample_laws": [r.get('title', '') for r in (fatiao_results or citation_results or ch_law_results or yd_law_results)[:2]],
    }
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n操作已取消")
        sys.exit(130)
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)
