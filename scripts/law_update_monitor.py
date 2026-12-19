#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
法律法规更新预警监控器
扫描历史生成的法律文书，提取其中引用的法规，
与本地的 laws/db.sqlite3 进行比对，识别已废止或有新版本的法规引用，
生成 Markdown / Word 预警报告。
"""

import argparse
import json
import re
import sqlite3
import sys
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


DOCX_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
}


def normalize_law_name(name):
    """清理法规名称，去除书名号和常见前缀"""
    name = name.strip()
    # 去除书名号
    name = name.strip("《》")
    # 去除"中华人民共和国"前缀（文书引用时常省略）
    name = name.replace("中华人民共和国", "")
    return name.strip()


def extract_law_references(text):
    """从文本中提取法规引用（书名号内容）"""
    # 匹配《...》，允许内部嵌套单书名号〈〉但不跨行
    refs = re.findall(r"《([^《》\n]+?)》", text)
    # 去重并保持顺序
    seen = set()
    results = []
    for r in refs:
        r = r.strip()
        if r and r not in seen:
            seen.add(r)
            results.append(r)
    return results


def extract_text_from_docx(file_path):
    """从 .docx 文件中提取纯文本"""
    texts = []
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml = zf.read("word/document.xml")
            root = ET.fromstring(xml)
            for t in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"):
                if t.text:
                    texts.append(t.text)
    except Exception:
        return ""
    return "".join(texts)


def extract_text_from_file(file_path):
    """根据文件类型提取文本内容"""
    path = Path(file_path)
    suffix = path.suffix.lower()
    try:
        if suffix == ".docx":
            return extract_text_from_docx(path)
        elif suffix == ".json":
            return json.dumps(json.loads(path.read_text(encoding="utf-8")), ensure_ascii=False)
        elif suffix in (".md", ".txt", ".csv", ".py", ".html"):
            return path.read_text(encoding="utf-8")
    except Exception:
        return ""
    return ""


def load_law_index(db_path):
    """加载本地法规索引 {canonical_name: 记录列表}"""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT name, publish, expired, ver FROM law ORDER BY name, publish")
    index = defaultdict(list)
    for row in cursor.fetchall():
        index[row["name"]].append(dict(row))
    conn.close()
    return dict(index)


def match_law_name(ref_name, law_index):
    """
    将文书中的法规引用匹配到本地法规库中的标准名称
    返回 canonical_name 或 None
    """
    ref = normalize_law_name(ref_name)
    if not ref:
        return None

    names = list(law_index.keys())

    # 1. 精确匹配（去除前缀后）
    for name in names:
        if normalize_law_name(name) == ref:
            return name

    # 2. 子串匹配：互相包含
    candidates = []
    for name in names:
        norm = normalize_law_name(name)
        if ref in norm or norm in ref:
            candidates.append(name)

    if candidates:
        # 优先选择长度最接近的（避免《刑法》匹配到《刑法修正案》）
        candidates.sort(key=lambda x: abs(len(normalize_law_name(x)) - len(ref)))
        return candidates[0]

    return None


def classify_law_status(records):
    """
    根据本地法规记录判断风险等级
    返回: (risk_level, details)
    risk_level: "high" | "medium" | "low"
    """
    has_expired = any(r["expired"] == 1 for r in records)
    has_valid = any(r["expired"] == 0 for r in records)

    if has_expired and not has_valid:
        return "high", {"reason": "该法规已废止或失效，且本地库中无现行有效版本", "records": records}
    if has_expired and has_valid:
        current = [r for r in records if r["expired"] == 0]
        outdated = [r for r in records if r["expired"] == 1]
        return "medium", {
            "reason": "该法规已有新版本，引用的可能是旧版本",
            "current": current,
            "outdated": outdated,
        }
    return "low", {"reason": "本地库中该法规为现行有效版本", "records": records}


def scan_documents(directories, extensions=None):
    """扫描目录中的文档，提取法规引用"""
    if extensions is None:
        extensions = {".md", ".txt", ".docx", ".json", ".py", ".html"}
    results = []
    for d in directories:
        d = Path(d).expanduser()
        if not d.exists():
            continue
        for path in d.rglob("*"):
            if path.suffix.lower() not in extensions:
                continue
            text = extract_text_from_file(path)
            refs = extract_law_references(text)
            if refs:
                results.append({
                    "path": str(path),
                    "filename": path.name,
                    "references": refs,
                })
    return results


def analyze_references(documents, law_index):
    """分析所有文档中的法规引用状态"""
    # reference -> {matched_name, risk_level, details, documents: []}
    findings = defaultdict(lambda: {"matched_name": None, "risk_level": "low", "details": {}, "documents": []})

    for doc in documents:
        for ref in doc["references"]:
            matched = match_law_name(ref, law_index)
            if not matched:
                continue
            key = f"{ref}||{matched}"
            findings[key]["matched_name"] = matched
            records = law_index.get(matched, [])
            risk, details = classify_law_status(records)
            findings[key]["risk_level"] = risk
            findings[key]["details"] = details
            if doc["path"] not in findings[key]["documents"]:
                findings[key]["documents"].append(doc["path"])

    # 按风险等级分组
    grouped = {"high": [], "medium": [], "low": []}
    for key, info in findings.items():
        ref, matched = key.split("||", 1)
        grouped[info["risk_level"]].append({
            "reference": ref,
            "matched_name": matched,
            "details": info["details"],
            "documents": info["documents"],
        })

    return grouped


def generate_markdown_report(grouped, output_path, scan_dirs, db_path):
    """生成 Markdown 预警报告"""
    lines = [
        "# 法律法规更新预警报告",
        "",
        f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**法规库**: `{db_path}`",
        f"**扫描目录**: {', '.join(scan_dirs)}",
        "",
        "## 摘要",
        "",
        f"- 🔴 高风险（已废止/失效）: {len(grouped['high'])} 条",
        f"- 🟡 中风险（存在新版本）: {len(grouped['medium'])} 条",
        f"- 🟢 低风险（现行有效）: {len(grouped['low'])} 条",
        "",
    ]

    if grouped["high"]:
        lines.extend([
            "## 🔴 高风险：引用已废止/失效的法规",
            "",
            "以下法规引用在本地法规库中仅查到已废止/失效的记录，建议立即核对并替换为现行有效法规。",
            "",
        ])
        for item in grouped["high"]:
            lines.append(f"### {item['reference']}")
            lines.append(f"- **匹配法规**: {item['matched_name']}")
            lines.append(f"- **风险说明**: {item['details']['reason']}")
            if item["details"]["records"]:
                lines.append("- **本地记录**:")
                for r in item["details"]["records"]:
                    status = "已废止" if r["expired"] else "有效"
                    lines.append(f"  - 发布日期: {r['publish'] or '未知'}，状态: {status}")
            lines.append("- **涉及文档**:")
            for doc in item["documents"][:10]:
                lines.append(f"  - `{doc}`")
            if len(item["documents"]) > 10:
                lines.append(f"  - … 等共 {len(item['documents'])} 份文档")
            lines.append("")

    if grouped["medium"]:
        lines.extend([
            "## 🟡 中风险：引用法规存在新旧版本",
            "",
            "以下法规引用可能指向旧版本，建议核对是否已更新至最新有效版本。",
            "",
        ])
        for item in grouped["medium"]:
            lines.append(f"### {item['reference']}")
            lines.append(f"- **匹配法规**: {item['matched_name']}")
            lines.append(f"- **风险说明**: {item['details']['reason']}")
            current = item["details"].get("current", [])
            outdated = item["details"].get("outdated", [])
            if current:
                lines.append("- **现行有效版本**:")
                for r in current:
                    lines.append(f"  - 发布日期: {r['publish'] or '未知'}")
            if outdated:
                lines.append("- **已废止旧版本**:")
                for r in outdated:
                    lines.append(f"  - 发布日期: {r['publish'] or '未知'}")
            lines.append("- **涉及文档**:")
            for doc in item["documents"][:10]:
                lines.append(f"  - `{doc}`")
            if len(item["documents"]) > 10:
                lines.append(f"  - … 等共 {len(item['documents'])} 份文档")
            lines.append("")

    if not grouped["high"] and not grouped["medium"]:
        lines.extend([
            "## 扫描结果",
            "",
            "✅ 未发现引用已废止法规或旧版本法规的风险。",
            "",
        ])

    lines.extend([
        "## 使用建议",
        "",
        "1. **高风险项**：务必逐条核对，确认该法规是否确实已被废止或全面修订。",
        "2. **中风险项**：核对文书生成时间，判断引用的是否为当时最新版本；如非最新版，建议在后续文书中更新。",
        "3. **本地法规库局限性**：本报告仅基于本地 `laws/db.sqlite3` 进行对比，无法获取互联网上的实时立法动态，建议定期更新本地法规库。",
        "4. **匹配误差**：文书中的法规引用可能存在简写，AI 匹配结果仅供参考，请以实际法规名称为准。",
        "",
        "---",
        "> **说明**: 本报告由AI基于本地法规元数据自动生成，仅供参考。",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 法规更新预警报告已保存: {output_path}")
    return content




def main():
    parser = argparse.ArgumentParser(
        description="法律法规更新预警监控器"
    )
    parser.add_argument(
        "--scan-dir",
        action="append",
        default=[],
        help="需要扫描的目录（可多次指定，默认扫描技能根目录下的 references 和 case-library）",
    )
    parser.add_argument(
        "--laws-db",
        default="",
        help="法规数据库路径（默认自动查找技能根目录下的 laws/db.sqlite3）",
    )
    parser.add_argument(
        "--output", "-o", required=True,
        help="输出报告路径（支持 .md 或 .docx）"
    )
    parser.add_argument(
        "--include-cover-toc", action="store_true",
        help="是否包含封面目录"
    )
    args = parser.parse_args()

    # 确定法规数据库路径
    skill_root = Path(__file__).parent.parent
    if args.laws_db:
        db_path = Path(args.laws_db).expanduser()
    else:
        db_path = skill_root / "laws" / "db.sqlite3"

    if not db_path.exists():
        print(f"错误：法规数据库不存在: {db_path}")
        sys.exit(1)

    # 确定扫描目录
    scan_dirs = args.scan_dir or []
    if not scan_dirs:
        # 默认扫描 references 和 case-library
        default_dirs = [skill_root / "references", skill_root / "case-library"]
        scan_dirs = [str(d) for d in default_dirs if d.exists()]
    
    if not scan_dirs:
        print("错误：未指定扫描目录，且默认目录不存在")
        sys.exit(1)

    print(f"扫描目录: {scan_dirs}")
    print(f"法规数据库: {db_path}")

    # 加载法规索引
    print("加载法规索引...")
    law_index = load_law_index(db_path)
    print(f"已加载 {len(law_index)} 部法规")

    # 扫描文档
    print("扫描文档中的法规引用...")
    documents = scan_documents(scan_dirs)
    print(f"扫描到 {len(documents)} 份含法规引用的文档")

    # 分析引用状态
    print("分析法规引用状态...")
    grouped = analyze_references(documents, law_index)

    # 生成报告
    output_path = Path(args.output).expanduser()
    print(f"生成报告: {output_path}")
    md_content = generate_markdown_report(grouped, output_path, scan_dirs, db_path)

    # 若输出为 docx，同时生成 Word 版本
    if output_path.suffix.lower() == ".docx":
        try:
            md_path = output_path.with_suffix(".md")
            md_path.write_text(md_content, encoding="utf-8")
            save_word_report(
                md_content,
                str(output_path),
                doc_title="法律法规更新预警报告",
                include_cover_toc=args.include_cover_toc,
                skip_validation=True,
            )
            print(f"✅ Word报告已保存: {output_path}")
        except Exception as e:
            print(f"⚠️ Word生成失败: {e}")


if __name__ == "__main__":
    main()

