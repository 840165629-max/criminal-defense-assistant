#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中国法律资源库开放 API 检索客户端
端点：https://open.chineselaw.com/open/law_vector_search
认证：X-API-Key Header

用法示例:
  python3 chineselaw_search.py "诈骗罪构成要件" --limit 5 --json
  python3 chineselaw_search.py "盗窃罪量刑" --type law --limit 3 --json
  python3 chineselaw_search.py "帮信罪典型案例" --type case --limit 3 --json
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

DEFAULT_ENDPOINT = "https://open.chineselaw.com/open/law_vector_search"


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


def api_search(query, top_k=10, api_key=None, endpoint=None):
    config = load_config()
    key = api_key or config.get('chineselaw_api_key') or os.environ.get('CHINESELAW_API_KEY', '')
    if not key:
        return {"error": "未配置 chineselaw_api_key，请在 config/search_config.json 中配置或设置环境变量 CHINESELAW_API_KEY"}

    url = endpoint or config.get('chineselaw_endpoint', DEFAULT_ENDPOINT)
    body = json.dumps({"query": query, "top_k": top_k}, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": key,
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='ignore')
        return {"error": f"HTTP {e.code}: {body}"}
    except Exception as e:
        return {"error": str(e)}


def parse_results(data, result_type=None, limit=5):
    """解析 API 响应，返回统一格式列表
    result_type: law -> type==1, case -> type==2
    """
    fatiao_list = data.get('extra', {}).get('fatiao', [])
    results = []
    for item in fatiao_list:
        t = item.get('type')
        if result_type == 'law' and t != 1:
            continue
        if result_type == 'case' and t != 2:
            continue

        title = item.get('fgtitle', '')
        num = str(item.get('num', '') or '').strip()
        if num:
            if not num.startswith('第'):
                num = f"第{num}"
            if not num.endswith('条'):
                num = f"{num}条"
            title = f"{title} {num}" if title else num

        content = item.get('content', '').strip()
        sxx = item.get('sxx', '')
        effect1 = item.get('effect1', '')
        effect2 = item.get('effect2', '')
        score = item.get('score', 0)

        source_parts = ["中国法律资源库（open.chineselaw.com）"]
        if effect1:
            source_parts.append(effect1)
        if effect2 and effect2 != effect1:
            source_parts.append(effect2)

        meta_parts = []
        if sxx:
            meta_parts.append(f"效力：{sxx}")
        meta_parts.append(f"相关度：{score:.4f}")

        snippet = content
        if meta_parts:
            snippet += "\n" + " | ".join(meta_parts)

        results.append({
            'title': title,
            'source': " | ".join(source_parts),
            'snippet': snippet,
            'score': score,
            'type': t,
        })

    results.sort(key=lambda x: x.get('score', 0), reverse=True)
    return results[:limit]


def main():
    parser = argparse.ArgumentParser(description='中国法律资源库向量检索')
    parser.add_argument('query', help='检索关键词')
    parser.add_argument('--top-k', '-k', type=int, default=10, help='请求API返回数量')
    parser.add_argument('--limit', '-l', type=int, default=5, help='输出结果数量')
    parser.add_argument('--type', '-t', choices=['law', 'case'], help='结果类型过滤（law=法条, case=案例/指导文件/司法解释）')
    parser.add_argument('--json', '-j', action='store_true', help='输出JSON格式')
    args = parser.parse_args()

    resp = api_search(args.query, top_k=args.top_k)
    if 'error' in resp:
        if args.json:
            print(json.dumps({"error": resp['error']}, ensure_ascii=False))
        else:
            print(f"错误：{resp['error']}", file=sys.stderr)
        sys.exit(1)

    results = parse_results(resp, result_type=args.type, limit=args.limit)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for i, r in enumerate(results, 1):
            print(f"[{i}] {r['title']}")
            print(f"    来源: {r['source']}")
            print(f"    摘要: {r['snippet'][:400]}{'...' if len(r['snippet']) > 400 else ''}")
            print()


if __name__ == '__main__':
    main()
