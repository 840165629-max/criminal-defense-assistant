#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地 RAG 知识库（关键词检索版）
无需外部向量数据库或深度学习模型，基于纯 Python 的 TF-IDF + 余弦相似度，
对个人优秀辩护词、质证模板、罪名辩护要点等进行检索推荐。
"""

import argparse
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

# 默认索引缓存路径
DEFAULT_INDEX_PATH = Path.home() / ".cache" / "criminal-defense-assistant" / "kb_index.json"

# 默认知识库目录
DEFAULT_KB_DIRS = [
    "templates",
    "case-library",
    "methodology-excellent-judgments",
]


def _tokenize(text):
    """
    轻量级分词：提取中文字符、2-gram、英文/数字单词。
    无需外部 NLP 库。
    """
    text = text.lower()
    tokens = []

    # 中文字符（单字）
    chinese_chars = re.findall(r"[\u4e00-\u9fff]", text)
    tokens.extend(chinese_chars)

    # 中文 2-gram
    for i in range(len(chinese_chars) - 1):
        tokens.append(chinese_chars[i] + chinese_chars[i + 1])

    # 英文/数字单词（至少2个字符）
    words = re.findall(r"[a-z0-9]{2,}", text)
    tokens.extend(words)

    return tokens


def _extract_title(text, filepath):
    """从文本首行或文件名提取标题"""
    lines = text.splitlines()
    for line in lines[:5]:
        line = line.strip()
        if line.startswith("#"):
            return line.lstrip("#").strip()
        if line:
            return line[:40]
    return Path(filepath).stem


def _extract_snippet(text, query_tokens, snippet_len=200):
    """提取包含查询关键词的文本片段"""
    text = text.replace("\n", " ")
    if len(text) <= snippet_len:
        return text

    # 找到第一个匹配位置
    best_pos = 0
    text_lower = text.lower()
    for token in query_tokens:
        pos = text_lower.find(token)
        if pos != -1:
            best_pos = pos
            break

    start = max(0, best_pos - snippet_len // 2)
    end = min(len(text), start + snippet_len)
    snippet = text[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


def build_index(kb_dirs=None, index_path=None):
    """
    构建知识库索引。
    返回索引字典，并保存到 index_path。
    """
    skill_root = Path(__file__).parent.parent
    kb_dirs = kb_dirs or [str(skill_root / d) for d in DEFAULT_KB_DIRS]
    index_path = Path(index_path) if index_path else DEFAULT_INDEX_PATH

    documents = {}
    doc_id = 0
    for d in kb_dirs:
        d = Path(d).expanduser()
        if not d.exists():
            continue
        for ext in (".md", ".txt"):
            for f in d.rglob(f"*{ext}"):
                try:
                    text = f.read_text(encoding="utf-8")
                except Exception:
                    continue
                tokens = _tokenize(text)
                if not tokens:
                    continue
                documents[str(doc_id)] = {
                    "path": str(f),
                    "rel_path": str(f.relative_to(skill_root)) if str(f).startswith(str(skill_root)) else str(f),
                    "title": _extract_title(text, f),
                    "tokens": dict(Counter(tokens)),
                    "length": len(tokens),
                }
                doc_id += 1

    if not documents:
        print("警告：未找到任何知识库文档。")
        return {}

    # 计算 DF
    df = Counter()
    for doc in documents.values():
        for term in doc["tokens"]:
            df[term] += 1

    N = len(documents)
    idf = {term: math.log(N / (count + 1)) for term, count in df.items()}

    # 预计算文档向量模长
    for doc_id, doc in documents.items():
        vec_norm = 0.0
        for term, tf in doc["tokens"].items():
            weight = tf * idf.get(term, 0)
            vec_norm += weight * weight
        doc["vec_norm"] = math.sqrt(vec_norm)

    index = {
        "documents": documents,
        "idf": idf,
        "N": N,
        "created_at": datetime.now().isoformat(),
    }

    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ 知识库索引已构建：共 {N} 篇文档，索引保存至 {index_path}")
    return index


def load_index(index_path=None):
    """加载本地索引，如果不存在则返回 None"""
    index_path = Path(index_path) if index_path else DEFAULT_INDEX_PATH
    if not index_path.exists():
        return None
    return json.loads(index_path.read_text(encoding="utf-8"))


def search(query, index=None, top_k=5):
    """
    基于 TF-IDF 余弦相似度检索知识库。
    返回排序后的结果列表。
    """
    if index is None:
        index = load_index()
    if not index:
        return []

    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    query_tf = dict(Counter(query_tokens))
    idf = index["idf"]

    # 查询向量
    query_vec = {}
    for term, tf in query_tf.items():
        query_vec[term] = tf * idf.get(term, 0)
    query_norm = math.sqrt(sum(v * v for v in query_vec.values()))

    if query_norm == 0:
        return []

    results = []
    for doc_id, doc in index["documents"].items():
        doc_vec = doc["tokens"]
        doc_norm = doc.get("vec_norm", 0)
        if doc_norm == 0:
            continue

        # 点积
        dot = 0.0
        for term, q_weight in query_vec.items():
            if term in doc_vec:
                d_weight = doc_vec[term] * idf.get(term, 0)
                dot += q_weight * d_weight

        similarity = dot / (query_norm * doc_norm)
        if similarity > 0:
            results.append({
                "doc_id": doc_id,
                "path": doc["path"],
                "rel_path": doc.get("rel_path", doc["path"]),
                "title": doc["title"],
                "score": similarity,
            })

    results.sort(key=lambda x: -x["score"])
    return results[:top_k]


def search_with_snippets(query, index=None, top_k=5):
    """检索并附加文本片段"""
    results = search(query, index, top_k)
    query_tokens = _tokenize(query)
    for r in results:
        try:
            text = Path(r["path"]).read_text(encoding="utf-8")
        except Exception:
            r["snippet"] = ""
            continue
        r["snippet"] = _extract_snippet(text, query_tokens)
    return results


def generate_markdown_report(query, results, output_path):
    """生成检索结果报告"""
    lines = [
        "# 个人知识库检索报告",
        "",
        f"**查询**：{query}",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**命中数量**：{len(results)} 篇",
        "",
        "---",
        "",
    ]

    if not results:
        lines.append("> 未检索到相关文档。建议尝试更换关键词，或扩充知识库内容。")
        lines.append("")
    else:
        for idx, r in enumerate(results, 1):
            lines.append(f"## {idx}. {r['title']}")
            lines.append(f"- **相关度得分**：{r['score']:.3f}")
            lines.append(f"- **文件路径**：`{r['rel_path']}`")
            lines.append("")
            lines.append(f"{r.get('snippet', '')}")
            lines.append("")
            lines.append("---")
            lines.append("")

    lines.extend([
        "## 使用建议",
        "",
        "1. 以上结果是基于关键词相似度从个人知识库中检索出的最佳实践。",
        "2. 直接引用时请注意根据本案具体事实进行适配修改。",
        "3. 如需扩充知识库，可将新的辩护词、模板放入 `templates/` 或 `methodology-excellent-judgments/` 目录，然后重新构建索引。",
        "",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 检索报告已保存: {output_path}")
    return content


def main():
    parser = argparse.ArgumentParser(description="本地 RAG 知识库（关键词检索版）")
    sub = parser.add_subparsers(dest="cmd")

    build = sub.add_parser("build", help="构建/重建知识库索引")
    build.add_argument("--dirs", nargs="+", help="知识库目录（默认使用项目自带目录）")
    build.add_argument("--index", help="索引保存路径")

    query = sub.add_parser("search", help="检索知识库")
    query.add_argument("q", help="查询语句")
    query.add_argument("-k", type=int, default=5, help="返回结果数量（默认5）")
    query.add_argument("--index", help="索引路径")
    query.add_argument("-o", "--output", help="输出 Word 报告路径")

    args = parser.parse_args()

    if args.cmd == "build":
        dirs = args.dirs or None
        build_index(kb_dirs=dirs, index_path=args.index)
    elif args.cmd == "search":
        index = load_index(args.index)
        if index is None:
            print("索引不存在，正在自动构建...")
            index = build_index(index_path=args.index)
        if not index or not index.get("documents"):
            print("知识库为空，请先执行 build 命令构建索引。")
            sys.exit(1)
        results = search_with_snippets(args.q, index, top_k=args.k)
        print(f"\n检索完成，命中 {len(results)} 篇文档：\n")
        for r in results:
            print(f"  [{r['score']:.3f}] {r['title']}")
            print(f"          {r['rel_path']}")
        if args.output:
            md_output = Path(args.output).with_suffix(".md")
            md_content = generate_markdown_report(args.q, results, str(md_output))
            save_word_report(md_content, args.output)
            print(f"\nWord报告已保存: {args.output}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
