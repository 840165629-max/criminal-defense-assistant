#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
法律法规检索工具 - 查询刑事辩护律师助手laws
支持 Laws-main 和 lawtext 两个数据库
支持按关键词、类别、发布时间检索
"""

import sqlite3
import sys
import os
import re
from pathlib import Path

# Laws-main 库（带 SQLite 索引）
DB_PATH = Path(__file__).parent / "laws" / "db.sqlite3"
LAWS_DIR = Path(__file__).parent / "laws"

# lawtext 库（Hugo front matter 格式）
LAWS_LAWTEXT_DIR = Path(__file__).parent / "laws-lawtext" / "content"

def parse_front_matter(content):
    """解析 Hugo YAML front matter"""
    if not content.startswith('---'):
        return {}, content
    
    parts = content.split('---', 2)
    if len(parts) < 3:
        return {}, content
    
    fm_text = parts[1].strip()
    body = parts[2].strip()
    
    fm = {}
    current_key = None
    current_list = None
    
    for line in fm_text.split('\n'):
        stripped = line.rstrip()
        if not stripped:
            continue
        
        # 顶层键值对
        m = re.match(r'^([a-zA-Z0-9_]+):\s*(.*)', stripped)
        if m and not line.startswith(' '):
            current_key = m.group(1)
            val = m.group(2).strip()
            if val.startswith('[') and val.endswith(']'):
                # 单行列表 [a, b]
                fm[current_key] = [v.strip().strip('"\'') for v in val[1:-1].split(',')]
            elif val == '':
                current_list = []
                fm[current_key] = current_list
            else:
                fm[current_key] = val.strip('"\'')
            continue
        
        # 列表项
        m2 = re.match(r'^  -\s+(.*)', stripped)
        if m2 and current_key:
            item = m2.group(1).strip().strip('"\'')
            if isinstance(fm.get(current_key), list):
                fm[current_key].append(item)
    
    return fm, body

# ==================== Laws-main 库查询 ====================

def get_category_folder(category_id):
    """获取类别的文件夹名称"""
    if not DB_PATH.exists():
        return None
    with sqlite3.connect(str(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT folder FROM category WHERE id = ?", (category_id,))
        row = cursor.fetchone()
    return row[0] if row else None

def find_law_file(name, category_id):
    """根据法规名称和类别ID查找对应的Markdown文件"""
    folder = get_category_folder(category_id)
    if not folder:
        return None
    
    dir_path = LAWS_DIR / folder
    if not dir_path.exists():
        return None
    
    # 优先精确匹配
    for f in dir_path.glob('*.md'):
        if f.stem.startswith(name + '(') or f.stem == name:
            return f
    
    # 模糊匹配
    for f in dir_path.glob('*.md'):
        if name in f.stem:
            return f
    
    return None

def search_laws_lawsmain(keyword, category=None, limit=20):
    """按关键词搜索 Laws-main 库"""
    if not DB_PATH.exists():
        return []
    
    with sqlite3.connect(str(DB_PATH)) as conn:
        cursor = conn.cursor()
        
        sql = """
        SELECT l.id, l.name, l.level, l.publish, c.name as category_name, l.filename, l.category_id
        FROM law l
        LEFT JOIN category c ON l.category_id = c.id
        WHERE (l.name LIKE ? OR l.tags LIKE ?)
        """
        params = [f'%{keyword}%', f'%{keyword}%']
        
        if category:
            sql += " AND c.name LIKE ?"
            params.append(f'%{category}%')
        
        sql += " ORDER BY l.publish DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(sql, params)
        results = []
        for row in cursor.fetchall():
            law_id, name, level, publish, cat_name, filename, category_id = row
            # 查找实际文件路径
            fp = find_law_file(name, category_id)
            filepath = str(fp.relative_to(LAWS_DIR)) if fp else filename
            results.append({
                'id': law_id, 'name': name, 'level': level, 'publish': publish,
                'category': cat_name, 'path': filepath, 'source': 'laws'
            })
    
    return results

def get_law_content_lawsmain(law_id):
    """获取 Laws-main 法规的完整内容"""
    if not DB_PATH.exists():
        return None
    
    with sqlite3.connect(str(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT filename, name, category_id FROM law WHERE id = ?", (law_id,))
        row = cursor.fetchone()
    
    if not row:
        return None
    
    filename, name, category_id = row
    
    if filename:
        filepath = LAWS_DIR / filename
        if filepath.exists():
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
    
    # 如果filename为空，尝试按名称查找
    filepath = find_law_file(name, category_id)
    if filepath and filepath.exists():
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    
    return None

def search_content_lawsmain(keyword, limit=10):
    """在 Laws-main 法规文件内容中搜索关键词"""
    results = []
    priority_dirs = ['刑法', '司法解释', '诉讼与非诉讼程序法', '宪法相关法']
    
    for priority_dir in priority_dirs:
        dir_path = LAWS_DIR / priority_dir
        if not dir_path.exists():
            continue
        for md_file in dir_path.glob('*.md'):
            try:
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                if keyword in content:
                    idx = content.find(keyword)
                    start = max(0, idx - 150)
                    end = min(len(content), idx + 300)
                    snippet = content[start:end].replace('\n', ' ')
                    results.append({
                        'name': md_file.stem,
                        'path': str(md_file.relative_to(LAWS_DIR)),
                        'snippet': snippet,
                        'source': 'laws'
                    })
                    if len(results) >= limit:
                        return results
            except Exception:
                continue
    
    if len(results) < limit:
        for dir_path in LAWS_DIR.iterdir():
            if not dir_path.is_dir() or dir_path.name.startswith('.') or dir_path.name in priority_dirs + ['scripts', 'DLC', '案例']:
                continue
            for md_file in dir_path.glob('*.md'):
                try:
                    with open(md_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    if keyword in content:
                        idx = content.find(keyword)
                        start = max(0, idx - 150)
                        end = min(len(content), idx + 300)
                        snippet = content[start:end].replace('\n', ' ')
                        results.append({
                            'name': md_file.stem,
                            'path': str(md_file.relative_to(LAWS_DIR)),
                            'snippet': snippet,
                            'source': 'laws'
                        })
                        if len(results) >= limit:
                            return results
                except Exception:
                    continue
    
    return results

def list_categories_lawsmain():
    """列出 Laws-main 所有法律法规类别"""
    if not DB_PATH.exists():
        return []
    with sqlite3.connect(str(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM category WHERE isSubFolder = 0 ORDER BY name")
        results = [r[0] for r in cursor.fetchall()]
    return results


# ==================== lawtext 库查询 ====================

def scan_lawtext_library():
    """扫描 lawtext 库中的所有法规文件，返回元数据列表"""
    results = []
    if not LAWS_LAWTEXT_DIR.exists():
        return results
    
    for dir_path in LAWS_LAWTEXT_DIR.iterdir():
        if not dir_path.is_dir() or dir_path.name.startswith('.'):
            continue
        for md_file in dir_path.rglob('*.md'):
            if md_file.name == '_index.md' or md_file.name == 'search.md':
                continue
            try:
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                fm, body = parse_front_matter(content)
                if fm.get('title'):
                    results.append({
                        'path': str(md_file.relative_to(LAWS_LAWTEXT_DIR)),
                        'title': fm.get('title', ''),
                        'date': fm.get('date', ''),
                        'publication_date': fm.get('publication_date', ''),
                        'status': fm.get('status', ''),
                        'group': fm.get('group', ''),
                        'categories': fm.get('categories', []),
                        'tags': fm.get('tags', []),
                        'filepath': md_file
                    })
            except Exception:
                continue
    return results

_LAWTEXT_CACHE = None

def get_lawtext_index():
    """获取 lawtext 库索引（带缓存）"""
    global _LAWTEXT_CACHE
    if _LAWTEXT_CACHE is None:
        _LAWTEXT_CACHE = scan_lawtext_library()
    return _LAWTEXT_CACHE

def search_laws_lawtext(keyword, category=None, limit=20):
    """按关键词搜索 lawtext 库"""
    index = get_lawtext_index()
    results = []
    keyword_lower = keyword.lower()
    
    for item in index:
        # 标题匹配优先
        score = 0
        title_lower = item['title'].lower()
        if keyword_lower in title_lower:
            score += 10
        if keyword in item.get('tags', []):
            score += 5
        if keyword in item.get('categories', []):
            score += 3
        
        if score == 0:
            continue
        
        if category:
            cats = [c.lower() for c in item.get('categories', [])]
            if category.lower() not in cats and category.lower() not in item.get('group', '').lower():
                continue
        
        results.append({
            'score': score,
            'name': item['title'],
            'path': item['path'],
            'publish': item.get('publication_date') or item.get('date', ''),
            'category': ', '.join(item.get('categories', [])),
            'level': item.get('group', ''),
            'status': item.get('status', ''),
            'source': 'laws-lawtext',
            'filepath': item['filepath']
        })
    
    # 按得分和日期排序
    results.sort(key=lambda x: (x['score'], x['publish']), reverse=True)
    return results[:limit]

def get_law_content_lawtext(filepath):
    """获取 lawtext 库法规的完整内容（去除 front matter）"""
    path = LAWS_LAWTEXT_DIR / filepath
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        fm, body = parse_front_matter(content)
        return body
    return None

def search_content_lawtext(keyword, limit=10):
    """在 lawtext 库法规内容中搜索关键词"""
    index = get_lawtext_index()
    results = []
    keyword_lower = keyword.lower()
    
    # 优先搜索刑事相关类别
    priority_cats = ['刑法', '司法解释', '诉讼与非诉讼程序法']
    
    for item in index:
        cats = item.get('categories', [])
        is_priority = any(c in priority_cats for c in cats)
        
        try:
            with open(item['filepath'], 'r', encoding='utf-8') as f:
                content = f.read()
            _, body = parse_front_matter(content)
            
            if keyword_lower in body.lower():
                idx = body.lower().find(keyword_lower)
                start = max(0, idx - 150)
                end = min(len(body), idx + 300)
                snippet = body[start:end].replace('\n', ' ')
                results.append({
                    'name': item['title'],
                    'path': item['path'],
                    'snippet': snippet,
                    'source': 'laws-lawtext',
                    'priority': is_priority
                })
                if len(results) >= limit:
                    break
        except Exception:
            continue
    
    # 优先项排前面
    results.sort(key=lambda x: x['priority'], reverse=True)
    return results


def list_categories_lawtext():
    """列出 lawtext 库所有类别"""
    index = get_lawtext_index()
    cats = set()
    for item in index:
        for c in item.get('categories', []):
            cats.add(c)
    return sorted(cats)


# ==================== 统一查询接口 ====================

def search_laws(keyword, category=None, limit=20, source='all'):
    """统一搜索两个库"""
    results = []
    if source in ('all', 'lawsmain'):
        results.extend(search_laws_lawsmain(keyword, category, limit))
    if source in ('all', 'lawtext'):
        results.extend(search_laws_lawtext(keyword, category, limit))
    return results

def search_content(keyword, limit=10, source='all'):
    """统一全文检索两个库"""
    results = []
    if source in ('all', 'lawsmain'):
        results.extend(search_content_lawsmain(keyword, limit))
    if source in ('all', 'lawtext'):
        lawtext_results = search_content_lawtext(keyword, limit)
        # 合并去重（基于名称）
        existing_names = {r['name'] for r in results}
        for r in lawtext_results:
            if r['name'] not in existing_names:
                results.append(r)
                existing_names.add(r['name'])
    return results[:limit]

def get_law_content(source, identifier):
    """统一获取法规内容"""
    if source == 'laws':
        return get_law_content_lawsmain(identifier)
    elif source == 'laws-lawtext':
        return get_law_content_lawtext(identifier)
    return None

def list_categories():
    """列出两个库的所有类别"""
    cats1 = list_categories_lawsmain()
    cats2 = list_categories_lawtext()
    all_cats = sorted(set(cats1 + cats2))
    return all_cats


# ==================== 命令行接口 ====================

def main():
    if len(sys.argv) < 2:
        print("""法律法规检索工具（支持双库检索）

用法:
  python query_laws.py search <关键词> [类别] [--source lawsmain|lawtext|all]
  python query_laws.py content <关键词> [数量] [--source lawsmain|lawtext|all]
  python query_laws.py read <来源> <标识>      # 读取指定法规全文
  python query_laws.py categories              # 列出所有类别

来源说明:
  laws       - Laws-main 数据库（1516部，结构化索引）
  laws-lawtext - lawtext 数据库（2466部，更新更全面）

示例:
  python query_laws.py search 诈骗罪
  python query_laws.py search 袭警 司法解释 --source lawtext
  python query_laws.py content 非法证据排除 5
  python query_laws.py read laws-lawtext 法律/刑法.md
""")
        return
    
    cmd = sys.argv[1]
    source = 'all'
    if '--source' in sys.argv:
        idx = sys.argv.index('--source')
        source = sys.argv[idx + 1]
        # 移除参数
        sys.argv = sys.argv[:idx] + sys.argv[idx+2:]
    
    if cmd == 'categories':
        cats = list_categories()
        print("法律法规类别：")
        for cat in cats:
            print(f"  {cat}")
    
    elif cmd == 'search' and len(sys.argv) >= 3:
        keyword = sys.argv[2]
        category = sys.argv[3] if len(sys.argv) > 3 else None
        results = search_laws(keyword, category, limit=20, source=source)
        print(f"找到 {len(results)} 条相关法规：\n")
        for r in results:
            if r.get('id'):
                print(f"[{r['id']}] {r['name']}")
            else:
                print(f"{r['name']}")
            print(f"  类别: {r.get('category', '')} | 级别: {r.get('level', '')} | 发布: {r.get('publish', '')} | 来源: {r['source']}")
            if r.get('path'):
                print(f"  文件: {r['path']}")
            if r.get('status'):
                print(f"  状态: {r['status']}")
            print()
    
    elif cmd == 'read' and len(sys.argv) >= 4:
        law_source = sys.argv[2]
        identifier = sys.argv[3]
        content = get_law_content(law_source, identifier)
        if content:
            print(content)
        else:
            print(f"未找到法规内容: {identifier} (来源: {law_source})")
    
    elif cmd == 'content' and len(sys.argv) >= 3:
        keyword = sys.argv[2]
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10
        results = search_content(keyword, limit, source=source)
        print(f"在内容中找到 {len(results)} 条相关法规：\n")
        for r in results:
            print(f"《{r['name']}》 ({r['path']}) [来源: {r['source']}]")
            print(f"  ...{r['snippet']}...")
            print()
    
    else:
        print("未知命令，请查看用法说明")

if __name__ == '__main__':
    main()
