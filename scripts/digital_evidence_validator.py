#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
电子数据完整性校验器
从电子数据检查笔录（OCR文本或结构化文本）中提取哈希值，
与随案移送光盘/存储介质中的实际文件哈希进行比对，
输出完整性校验报告（Word格式，可选封面目录）。
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report


def _calculate_hash(file_path, algorithm="md5"):
    """计算单个文件的哈希值"""
    try:
        h = hashlib.new(algorithm)
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest().lower()
    except Exception as e:
        return f"[计算失败: {e}]"


def extract_hashes_from_text(text):
    """从OCR文本中提取哈希值记录"""
    records = []
    
    # 模式1：文件名 + 哈希值在同一行或相邻行
    # 常见格式：文件名：xxx.jpg  MD5：a1b2c3...
    patterns = [
        # 文件名列 + MD5/SHA1/SHA256列（跨行，但紧邻）
        r"(?:文件名称|文件名|文件)[:：\s]*([^\n\r]{1,100}?)[\n\r]\s*(?:MD5|SHA1|SHA256|SHA-1|SHA-256)[:：\s]*([a-fA-F0-9]{32,64})",
        # 同一行
        r"(?:文件名称|文件名|文件)[:：\s]*([^\n\r]{1,100}?)(?:[\s,，;；]|(?:的?))(?!.*\n)(?:MD5|SHA1|SHA256|SHA-1|SHA-256)[:：\s]*([a-fA-F0-9]{32,64})",
    ]
    
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            if len(m.groups()) == 2:
                # 判断哪个是文件名哪个是哈希
                g1, g2 = m.group(1).strip(), m.group(2).strip()
                if re.match(r"^[a-fA-F0-9]{32,64}$", g1):
                    hash_val, filename = g1.lower(), g2
                elif re.match(r"^[a-fA-F0-9]{32,64}$", g2):
                    filename, hash_val = g1, g2.lower()
                else:
                    continue
                
                # 推断算法类型
                algo = _detect_algorithm(hash_val)
                records.append({
                    "filename": _clean_filename(filename),
                    "hash": hash_val,
                    "algorithm": algo,
                    "source": "文本提取"
                })
    
    # 模式2：更宽松的扫描，只要一行有文件名和哈希值
    lines = text.split("\n")
    for line in lines:
        # 查找哈希值
        hash_match = re.search(r"([a-fA-F0-9]{32,64})", line)
        if not hash_match:
            continue
        hash_val = hash_match.group(1).lower()
        algo = _detect_algorithm(hash_val)
        
        # 查找文件名（常见扩展名）
        filename_match = re.search(r"([\w\-\u4e00-\u9fa5]+\.(?:jpg|jpeg|png|gif|bmp|mp4|avi|mov|doc|docx|pdf|txt|xls|xlsx|csv|db|zip|rar|7z))", line, re.IGNORECASE)
        if filename_match:
            filename = filename_match.group(1)
            # 去重检查
            if not any(r["filename"] == filename and r["hash"] == hash_val for r in records):
                records.append({
                    "filename": filename,
                    "hash": hash_val,
                    "algorithm": algo,
                    "source": "文本提取"
                })
    
    # 去重：同一文件名+同一哈希值只保留一条
    seen = set()
    unique_records = []
    for r in records:
        key = (r["filename"], r["hash"])
        if key not in seen:
            seen.add(key)
            unique_records.append(r)
    return unique_records


def _detect_algorithm(hash_val):
    """根据哈希值长度推断算法"""
    length = len(hash_val)
    if length == 32:
        return "MD5"
    elif length == 40:
        return "SHA1"
    elif length == 64:
        return "SHA256"
    return "未知"


def _clean_filename(filename):
    """清理文件名中的干扰字符"""
    filename = filename.strip()
    # 去除常见的后缀描述
    filename = re.sub(r"[（(].*?[）)]", "", filename)
    filename = filename.strip()
    return filename


def validate_hashes(records, target_dir):
    """校验哈希值与实际文件是否一致"""
    target_path = Path(target_dir)
    results = []
    
    for rec in records:
        filename = rec["filename"]
        expected_hash = rec["hash"]
        algo = rec["algorithm"]
        
        # 在目标目录中查找文件（支持递归）
        matched_files = list(target_path.rglob(filename))
        
        if not matched_files:
            rec["status"] = "文件缺失"
            rec["actual_hash"] = "—"
            rec["match"] = False
            rec["found_path"] = "—"
        else:
            # 取第一个匹配
            file_path = matched_files[0]
            actual_hash = _calculate_hash(str(file_path), algo.lower() if algo != "未知" else "md5")
            rec["actual_hash"] = actual_hash
            rec["found_path"] = str(file_path.relative_to(target_path))
            
            if actual_hash.startswith("["):
                rec["status"] = "计算失败"
                rec["match"] = False
            elif actual_hash == expected_hash:
                rec["status"] = "一致"
                rec["match"] = True
            else:
                rec["status"] = "不一致"
                rec["match"] = False
        
        results.append(rec)
    
    return results


def generate_markdown_report(results, target_dir):
    """生成Markdown格式的校验报告"""
    lines = []
    lines.append("# 电子数据完整性校验报告\n")
    
    total = len(results)
    matched = sum(1 for r in results if r.get("match"))
    missing = sum(1 for r in results if r["status"] == "文件缺失")
    mismatch = sum(1 for r in results if r["status"] == "不一致")
    failed = sum(1 for r in results if r["status"] == "计算失败")
    
    lines.append(f"**校验文件总数**：{total}\n")
    lines.append(f"**校验结果**：✅ 一致 {matched} 个，❌ 不一致 {mismatch} 个，⚠️ 文件缺失 {missing} 个，🔧 计算失败 {failed} 个\n")
    lines.append(f"**比对目录**：`{target_dir}`\n")
    lines.append("")
    
    if not results:
        lines.append("> 未能从检查笔录中提取到任何哈希值记录，请确认输入文本格式。\n")
        return "\n".join(lines)
    
    lines.append("## 校验明细\n")
    lines.append("| 序号 | 文件名 | 算法 | 笔录中的哈希值 | 实际文件哈希值 | 状态 | 文件位置 |")
    lines.append("|------|--------|------|----------------|----------------|------|----------|")
    
    for idx, r in enumerate(results, 1):
        status_icon = {
            "一致": "✅",
            "不一致": "❌",
            "文件缺失": "⚠️",
            "计算失败": "🔧"
        }.get(r["status"], "❓")
        lines.append(
            f"| {idx} | {r['filename']} | {r['algorithm']} | `{r['hash']}` | "
            f"`{r.get('actual_hash', '—')}` | {status_icon} {r['status']} | {r.get('found_path', '—')} |"
        )
    
    lines.append("")
    
    # 问题汇总
    issues = [r for r in results if not r.get("match")]
    if issues:
        lines.append("## 问题汇总\n")
        for r in issues:
            if r["status"] == "不一致":
                lines.append(
                    f"- **{r['filename']}**：笔录记录为 `{r['algorithm']}:{r['hash']}`，"
                    f"实际计算为 `{r.get('actual_hash')}`，电子数据在移送过程中可能被篡改、损坏或不完整。"
                )
            elif r["status"] == "文件缺失":
                lines.append(
                    f"- **{r['filename']}**：在比对目录中未找到该文件，"
                    f"可能未随案移送或文件名在笔录与实际介质中不一致。"
                )
            elif r["status"] == "计算失败":
                lines.append(
                    f"- **{r['filename']}**：哈希计算失败（{r.get('actual_hash')}），"
                    f"请检查文件是否损坏或权限不足。"
                )
        lines.append("")
    
    lines.append("## 法律参考\n")
    lines.append("- 《刑事诉讼法》第50条：电子数据属于法定证据种类，必须查证属实才能作为定案根据。")
    lines.append("- 《最高人民法院关于适用〈刑事诉讼法〉的解释》第110条：电子数据的真实性应当通过完整性校验值等方法进行审查。")
    lines.append("- 《公安机关办理刑事案件电子数据取证规则》：电子数据的完整性校验值应当随案移送，并与原始数据一致。\n")
    
    lines.append("> **说明**：本报告由AI基于OCR提取的笔录哈希值自动比对生成，"
    "关键数据请务必与原始电子数据检查笔录及随案介质人工核对。")
    
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="电子数据完整性校验器")
    parser.add_argument("--input", "-i", required=True, help="电子数据检查笔录文本文件（.txt/.md）")
    parser.add_argument("--target-dir", "-t", required=True, help="随案移送光盘/存储介质目录（含实际文件）")
    parser.add_argument("--output", "-o", required=True, help="输出报告路径（默认生成.docx及同名.md）")
    parser.add_argument("--include-cover-toc", action="store_true", help="添加封面和目录")
    args = parser.parse_args()
    
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}")
        sys.exit(1)
    
    target_dir = Path(args.target_dir)
    if not target_dir.exists() or not target_dir.is_dir():
        print(f"错误：目标目录不存在: {target_dir}")
        sys.exit(1)
    
    text = input_path.read_text(encoding="utf-8")
    records = extract_hashes_from_text(text)
    results = validate_hashes(records, target_dir)
    
    md_content = generate_markdown_report(results, str(target_dir))
    md_output = Path(args.output).with_suffix(".md")
    md_output.write_text(md_content, encoding="utf-8")
    print(f"✅ Markdown报告已保存: {md_output}")
    
    save_word_report(md_content, args.output, include_cover_toc=args.include_cover_toc)
    
    # 打印摘要
    matched = sum(1 for r in results if r.get("match"))
    print(f"\n校验完成: 共 {len(results)} 条记录，{matched} 条一致")


if __name__ == "__main__":
    main()
