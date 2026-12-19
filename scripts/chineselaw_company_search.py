#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中国法律资源库 - 企业信息/涉诉检索客户端
端点：
  - https://open.chineselaw.com/open/rh_company_info  (按企业名称检索)
  - https://open.chineselaw.com/open/rh_company_detail (按企业ID查详情)
认证：X-API-Key Header

用法示例:
  python3 chineselaw_company_search.py info "某律师事务所" --limit 5 --json
  python3 chineselaw_company_search.py detail <企业ID> --json
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

INFO_ENDPOINT = "https://open.chineselaw.com/open/rh_company_info"
DETAIL_ENDPOINT = "https://open.chineselaw.com/open/rh_company_detail"


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def load_config():
    config_path = get_skill_path() / 'config' / 'search_config.json'
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def api_get(url, api_key=None):
    config = load_config()
    key = api_key or config.get('chineselaw_api_key') or os.environ.get('CHINESELAW_API_KEY', '')
    if not key:
        return {"error": "未配置 chineselaw_api_key，请在 config/search_config.json 中配置或设置环境变量 CHINESELAW_API_KEY"}

    req = urllib.request.Request(
        url,
        headers={"X-API-Key": key}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='ignore')
        return {"error": f"HTTP {e.code}: {body}"}
    except Exception as e:
        return {"error": str(e)}


def search_company_info(name, limit=5):
    """按企业名称检索"""
    url = f"{INFO_ENDPOINT}?name={urllib.parse.quote(name)}"
    data = api_get(url)
    if 'error' in data:
        return data

    items = data.get('data', [])
    results = []
    for item in items[:limit]:
        cases = item.get('涉诉', [])
        case_summary = []
        for c in cases[:3]:
            case_nos = c.get('案号', '')
            case_types = '、'.join(c.get('案由', []))
            case_summary.append(f"{case_nos}({case_types})")

        results.append({
            'company_id': item.get('企业ID', ''),
            'company_name': item.get('企业名称', ''),
            'credit_code': item.get('统一社会信用代码', ''),
            'reg_status': item.get('经营状态', ''),
            'reg_capital': item.get('注册资本', ''),
            'establish_date': item.get('成立日期', ''),
            'address': item.get('注册地址', ''),
            'case_count': len(cases),
            'case_summary': ' | '.join(case_summary) if case_summary else '无',
            'raw': item,
        })
    return results


def search_company_detail(company_id):
    """按企业ID查详情"""
    url = f"{DETAIL_ENDPOINT}?id={urllib.parse.quote(company_id)}"
    data = api_get(url)
    if 'error' in data:
        return data

    item = data.get('data', {})
    cases = item.get('涉诉', [])
    case_list = []
    for c in cases:
        case_list.append({
            'case_no': c.get('案号', ''),
            'crimes': c.get('案由', []),
            'case_id': c.get('id', ''),
        })

    return {
        'company_id': item.get('企业ID', ''),
        'company_name': item.get('企业名称', ''),
        'credit_code': item.get('统一社会信用代码', ''),
        'reg_status': item.get('经营状态', ''),
        'reg_capital': item.get('注册资本', ''),
        'establish_date': item.get('成立日期', ''),
        'address': item.get('注册地址', ''),
        'company_type': item.get('企业类型', ''),
        'industry': item.get('行业', ''),
        'reg_org': item.get('登记机关', ''),
        'business_scope': item.get('经营范围', ''),
        'case_count': len(cases),
        'cases': case_list,
        'raw': item,
    }


def main():
    parser = argparse.ArgumentParser(description='中国法律资源库企业信息/涉诉检索')
    subparsers = parser.add_subparsers(dest='cmd', required=True)

    info_parser = subparsers.add_parser('info', help='按企业名称检索')
    info_parser.add_argument('name', help='企业名称')
    info_parser.add_argument('--limit', '-l', type=int, default=5, help='返回结果数量')
    info_parser.add_argument('--json', '-j', action='store_true', help='输出JSON格式')

    detail_parser = subparsers.add_parser('detail', help='按企业ID查详情')
    detail_parser.add_argument('company_id', help='企业ID')
    detail_parser.add_argument('--json', '-j', action='store_true', help='输出JSON格式')

    args = parser.parse_args()

    if args.cmd == 'info':
        results = search_company_info(args.name, limit=args.limit)
        if isinstance(results, dict) and 'error' in results:
            if args.json:
                print(json.dumps({"error": results['error']}, ensure_ascii=False))
            else:
                print(f"错误：{results['error']}", file=sys.stderr)
            sys.exit(1)

        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            for i, r in enumerate(results, 1):
                print(f"[{i}] {r['company_name']}")
                print(f"    企业ID: {r['company_id']}")
                print(f"    统一社会信用代码: {r['credit_code']}")
                print(f"    经营状态: {r['reg_status']} | 注册资本: {r['reg_capital']}")
                print(f"    成立日期: {r['establish_date']}")
                print(f"    注册地址: {r['address']}")
                print(f"    涉诉案件数: {r['case_count']}")
                if r['case_summary'] != '无':
                    print(f"    涉诉摘要: {r['case_summary']}")
                print()

    elif args.cmd == 'detail':
        result = search_company_detail(args.company_id)
        if isinstance(result, dict) and 'error' in result:
            if args.json:
                print(json.dumps({"error": result['error']}, ensure_ascii=False))
            else:
                print(f"错误：{result['error']}", file=sys.stderr)
            sys.exit(1)

        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"企业名称: {result['company_name']}")
            print(f"企业ID: {result['company_id']}")
            print(f"统一社会信用代码: {result['credit_code']}")
            print(f"经营状态: {result['reg_status']} | 注册资本: {result['reg_capital']}")
            print(f"企业类型: {result['company_type']} | 行业: {result['industry']}")
            print(f"登记机关: {result['reg_org']}")
            print(f"成立日期: {result['establish_date']}")
            print(f"注册地址: {result['address']}")
            print(f"经营范围: {result['business_scope']}")
            print(f"\n涉诉案件数: {result['case_count']}")
            for i, c in enumerate(result['cases'], 1):
                crimes = '、'.join(c['crimes'])
                print(f"  {i}. {c['case_no']} - {crimes}")


if __name__ == '__main__':
    main()
