#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
法律法规检索客户端

设计目标：
1. 提供统一的法律法规检索接口
2. 本地资料库检索（references/、references/）
3. 外部API：中国法律资源库（chineselaw）、Alpha 等

用法示例:
  python3 legal_search_client.py \
    --query "帮助信息网络犯罪活动罪" \
    --type 司法解释

  python3 legal_search_client.py \
    --query "醉酒危险驾驶" \
    --source chineselaw \
    --limit 5
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path


def get_skill_path():
    return Path(__file__).resolve().parent.parent


class SearchProvider(ABC):
    """检索提供者基类"""

    @abstractmethod
    def search(self, query, doc_type=None, limit=5):
        """
        返回检索结果列表
        每个结果: {'title': '', 'content': '', 'source': '', 'date': ''}
        """
        pass


class LocalProvider(SearchProvider):
    """本地资料库检索提供者"""

    def __init__(self, skill_path=None):
        self.skill_path = skill_path or get_skill_path()
        self.search_dirs = [
            self.skill_path / '参考资料',
            self.skill_path / 'references',
        ]

    def search(self, query, doc_type=None, limit=5):
        results = []
        query_lower = query.lower()

        for search_dir in self.search_dirs:
            if not search_dir.exists():
                continue
            for md_file in search_dir.rglob('*.md'):
                try:
                    with open(md_file, 'r', encoding='utf-8') as f:
                        content = f.read()

                    # 简单相关性评分：标题命中 > 正文命中
                    score = 0
                    title = md_file.stem
                    if query in title or query_lower in title.lower():
                        score += 10

                    # 检查内容中是否包含查询词
                    content_lower = content.lower()
                    if query_lower in content_lower:
                        score += content_lower.count(query_lower)

                    if score > 0:
                        # 提取匹配上下文
                        match_pos = content_lower.find(query_lower)
                        if match_pos >= 0:
                            start = max(0, match_pos - 100)
                            end = min(len(content), match_pos + 300)
                            snippet = content[start:end].replace('\n', ' ')
                        else:
                            snippet = content[:300].replace('\n', ' ')

                        results.append({
                            'title': title,
                            'source': str(md_file.relative_to(self.skill_path)),
                            'snippet': snippet,
                            'score': score,
                        })
                except Exception:
                    continue

        # 按相关性排序并截取前limit个
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:limit]


class NpcProvider(SearchProvider):
    """
    国家法律法规数据库检索提供者（预留接口）
    flk.npc.gov.cn 有公开搜索页面，当前返回提示信息。
    """

    def search(self, query, doc_type=None, limit=5):
        return [{
            'title': '【提示】国家法律法规数据库在线检索',
            'source': 'flk.npc.gov.cn',
            'snippet': f'请访问 https://flk.npc.gov.cn/ 搜索 "{query}"。当前版本尚未实现自动抓取。',
            'score': 0,
        }]


class AlphaProvider(SearchProvider):
    """Alpha法律智能检索（预留接口）"""

    def __init__(self, api_key=None):
        self.api_key = api_key

    def search(self, query, doc_type=None, limit=5):
        if not self.api_key:
            return [{
                'title': '【提示】Alpha检索未配置API Key',
                'source': 'Alpha',
                'snippet': '请在配置文件中设置 Alpha API Key 后使用。',
                'score': 0,
            }]
        return []


class ChineseLawProvider(SearchProvider):
    """
    中国法律资源库开放 API 检索提供者
    端点：https://open.chineselaw.com/open/law_vector_search
    认证：X-API-Key Header
    """

    DEFAULT_ENDPOINT = "https://open.chineselaw.com/open/law_vector_search"

    def __init__(self, api_key=None, endpoint=None):
        self.api_key = api_key
        self.endpoint = endpoint or self.DEFAULT_ENDPOINT

    def search(self, query, doc_type=None, limit=5):
        if not self.api_key:
            return [{
                'title': '【提示】中国法律资源库未配置 API Key',
                'source': 'ChineseLaw',
                'snippet': (
                    f'请在 {get_skill_path() / "config/search_config.json"} 中配置 chineselaw_api_key 后使用。'
                ),
                'score': 0,
            }]

        body = json.dumps({"query": query, "top_k": limit * 3}, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-API-Key": self.api_key,
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
        except Exception as e:
            return [{
                'title': '【提示】中国法律资源库请求失败',
                'source': 'ChineseLaw',
                'snippet': str(e),
                'score': 0,
            }]

        fatiao_list = data.get('extra', {}).get('fatiao', [])
        results = []
        for item in fatiao_list[:limit]:
            title = item.get('fgtitle', '')
            num = str(item.get('num', '') or '').strip()
            if num:
                if not num.startswith('第'):
                    num = f"第{num}"
                if not num.endswith('条'):
                    num = f"{num}条"
                title = f"{title} {num}" if title else num

            content = item.get('content', '').strip()
            effect1 = item.get('effect1', '')
            effect2 = item.get('effect2', '')
            score = item.get('score', 0)

            source_parts = ["中国法律资源库（open.chineselaw.com）"]
            if effect1:
                source_parts.append(effect1)
            if effect2 and effect2 != effect1:
                source_parts.append(effect2)

            results.append({
                'title': title,
                'source': " | ".join(source_parts),
                'snippet': content,
                'score': score,
            })

        if not results:
            return [{
                'title': '中国法律资源库未检索到结果',
                'source': 'ChineseLaw',
                'snippet': f'查询：{query}',
                'score': 0,
            }]
        return results


class ChineseLawCompanyProvider(SearchProvider):
    """
    中国法律资源库 - 企业信息检索提供者
    端点：https://open.chineselaw.com/open/rh_company_info
    认证：X-API-Key Header
    """

    DEFAULT_ENDPOINT = "https://open.chineselaw.com/open/rh_company_info"

    def __init__(self, api_key=None, endpoint=None):
        self.api_key = api_key
        self.endpoint = endpoint or self.DEFAULT_ENDPOINT

    def search(self, query, doc_type=None, limit=5):
        if not self.api_key:
            return [{
                'title': '【提示】中国法律资源库未配置 API Key',
                'source': 'ChineseLaw Company',
                'snippet': (
                    f'请在 {get_skill_path() / "config/search_config.json"} 中配置 chineselaw_api_key 后使用。'
                ),
                'score': 0,
            }]

        import urllib.parse
        url = f"{self.endpoint}?name={urllib.parse.quote(query)}"
        req = urllib.request.Request(url, headers={"X-API-Key": self.api_key})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
        except Exception as e:
            return [{
                'title': '【提示】中国法律资源库企业信息请求失败',
                'source': 'ChineseLaw Company',
                'snippet': str(e),
                'score': 0,
            }]

        items = data.get('data', [])
        results = []
        for item in items[:limit]:
            company_name = item.get('企业名称', '')
            cases = item.get('涉诉', [])
            case_summary = []
            for c in cases[:2]:
                case_types = '、'.join(c.get('案由', []))
                case_summary.append(f"{c.get('案号', '')}({case_types})")

            snippet_parts = [
                f"统一社会信用代码：{item.get('统一社会信用代码', '')}",
                f"经营状态：{item.get('经营状态', '')}",
                f"注册资本：{item.get('注册资本', '')}",
                f"成立日期：{item.get('成立日期', '')}",
                f"注册地址：{item.get('注册地址', '')}",
                f"涉诉案件数：{len(cases)}",
            ]
            if case_summary:
                snippet_parts.append(f"涉诉摘要：{' | '.join(case_summary)}")

            results.append({
                'title': company_name,
                'source': 'ChineseLaw Company (open.chineselaw.com)',
                'snippet': '\n'.join(snippet_parts),
                'score': 100,
                'company_id': item.get('企业ID', ''),
            })

        if not results:
            return [{
                'title': '中国法律资源库未检索到相关企业',
                'source': 'ChineseLaw Company',
                'snippet': f'查询：{query}',
                'score': 0,
            }]
        return results


class ChineseLawCompanyDetailProvider(SearchProvider):
    """
    中国法律资源库 - 企业详情/涉诉检索提供者
    端点：https://open.chineselaw.com/open/rh_company_detail
    认证：X-API-Key Header
    """

    DEFAULT_ENDPOINT = "https://open.chineselaw.com/open/rh_company_detail"

    def __init__(self, api_key=None, endpoint=None):
        self.api_key = api_key
        self.endpoint = endpoint or self.DEFAULT_ENDPOINT

    def search(self, query, doc_type=None, limit=5):
        if not self.api_key:
            return [{
                'title': '【提示】中国法律资源库未配置 API Key',
                'source': 'ChineseLaw Company Detail',
                'snippet': (
                    f'请在 {get_skill_path() / "config/search_config.json"} 中配置 chineselaw_api_key 后使用。'
                ),
                'score': 0,
            }]

        import urllib.parse
        url = f"{self.endpoint}?id={urllib.parse.quote(query)}"
        req = urllib.request.Request(url, headers={"X-API-Key": self.api_key})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
        except Exception as e:
            return [{
                'title': '【提示】中国法律资源库企业详情请求失败',
                'source': 'ChineseLaw Company Detail',
                'snippet': str(e),
                'score': 0,
            }]

        item = data.get('data', {})
        if not item:
            return [{
                'title': '中国法律资源库未查询到该企业详情',
                'source': 'ChineseLaw Company Detail',
                'snippet': f'企业ID：{query}',
                'score': 0,
            }]

        cases = item.get('涉诉', [])
        case_lines = []
        for c in cases[:limit]:
            crimes = '、'.join(c.get('案由', []))
            case_lines.append(f"{c.get('案号', '')} - {crimes}")

        snippet_parts = [
            f"统一社会信用代码：{item.get('统一社会信用代码', '')}",
            f"经营状态：{item.get('经营状态', '')}",
            f"注册资本：{item.get('注册资本', '')}",
            f"企业类型：{item.get('企业类型', '')}",
            f"行业：{item.get('行业', '')}",
            f"登记机关：{item.get('登记机关', '')}",
            f"成立日期：{item.get('成立日期', '')}",
            f"注册地址：{item.get('注册地址', '')}",
            f"经营范围：{item.get('经营范围', '')}",
            f"涉诉案件数：{len(cases)}",
        ]
        if case_lines:
            snippet_parts.append("涉诉案件：")
            snippet_parts.extend(case_lines)

        return [{
            'title': item.get('企业名称', '未知企业'),
            'source': 'ChineseLaw Company Detail (open.chineselaw.com)',
            'snippet': '\n'.join(snippet_parts),
            'score': 100,
            'company_id': item.get('企业ID', ''),
        }]


class LegalSearchClient:
    """法律法规检索客户端"""

    PROVIDERS = {
        'local': LocalProvider,
        'npc': NpcProvider,
        'alpha': AlphaProvider,
        'chineselaw': ChineseLawProvider,
        'chineselaw_company': ChineseLawCompanyProvider,
        'chineselaw_company_detail': ChineseLawCompanyDetailProvider,
    }

    def __init__(self, skill_path=None):
        self.skill_path = skill_path or get_skill_path()
        self.config = self._load_config()

    def _load_config(self):
        """加载配置文件（如有）"""
        config_path = self.skill_path / 'config' / 'search_config.json'
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def search(self, query, source='local', doc_type=None, limit=5):
        provider_cls = self.PROVIDERS.get(source, LocalProvider)

        if source == 'alpha':
            api_key = self.config.get('alpha_api_key') or os.environ.get('ALPHA_API_KEY')
            provider = provider_cls(api_key=api_key)
        elif source == 'chineselaw':
            api_key = self.config.get('chineselaw_api_key') or os.environ.get('CHINESELAW_API_KEY')
            endpoint = self.config.get('chineselaw_endpoint', ChineseLawProvider.DEFAULT_ENDPOINT)
            provider = provider_cls(api_key=api_key, endpoint=endpoint)
        elif source == 'chineselaw_company':
            api_key = self.config.get('chineselaw_api_key') or os.environ.get('CHINESELAW_API_KEY')
            endpoint = self.config.get('chineselaw_company_info_endpoint', ChineseLawCompanyProvider.DEFAULT_ENDPOINT)
            provider = provider_cls(api_key=api_key, endpoint=endpoint)
        elif source == 'chineselaw_company_detail':
            api_key = self.config.get('chineselaw_api_key') or os.environ.get('CHINESELAW_API_KEY')
            endpoint = self.config.get('chineselaw_company_detail_endpoint', ChineseLawCompanyDetailProvider.DEFAULT_ENDPOINT)
            provider = provider_cls(api_key=api_key, endpoint=endpoint)
        else:
            provider = provider_cls(skill_path=self.skill_path)

        return provider.search(query, doc_type=doc_type, limit=limit)

    def multi_search(self, query, sources=None, doc_type=None, limit=5):
        """多源联合检索"""
        sources = sources or ['local']
        all_results = []
        for source in sources:
            results = self.search(query, source=source, doc_type=doc_type, limit=limit)
            for r in results:
                r['provider'] = source
            all_results.extend(results)

        # 按分数排序
        all_results.sort(key=lambda x: x.get('score', 0), reverse=True)
        return all_results[:limit]


def main():
    parser = argparse.ArgumentParser(description='法律法规检索客户端')
    parser.add_argument('--query', '-q', required=True, help='检索关键词')
    parser.add_argument('--source', '-s', default='local',
                        choices=['local', 'npc', 'alpha', 'chineselaw', 'chineselaw_company', 'chineselaw_company_detail', 'all'],
                        help='检索源')
    parser.add_argument('--type', '-t', help='文档类型筛选（如：法律、司法解释、行政法规）')
    parser.add_argument('--limit', '-l', type=int, default=5, help='返回结果数量')
    parser.add_argument('--json', '-j', action='store_true', help='以JSON格式输出')

    args = parser.parse_args()

    client = LegalSearchClient()

    if args.source == 'all':
        results = client.multi_search(args.query, sources=['local', 'chineselaw', 'chineselaw_company', 'chineselaw_company_detail'], limit=args.limit)
    else:
        results = client.search(args.query, source=args.source, doc_type=args.type, limit=args.limit)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    print(f"\n{'='*60}")
    print(f"检索关键词: {args.query}")
    print(f"检索源: {args.source}")
    print(f"结果数量: {len(results)}")
    print(f"{'='*60}\n")

    for i, r in enumerate(results, 1):
        print(f"[{i}] {r['title']}")
        print(f"    来源: {r['source']}")
        if 'provider' in r:
            print(f"    提供者: {r['provider']}")
        print(f"    摘要: {r['snippet']}")
        print()


if __name__ == '__main__':
    main()
