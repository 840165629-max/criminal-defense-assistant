#!/usr/bin/env python3
"""
案件总览文档维护脚本
自动在 00_案件总览.md 中追加新生成的文件记录。
"""

import argparse
import os
import re
from datetime import datetime
from pathlib import Path


def update_index(case_dir, filename, doc_type, subdir="02_正式文书"):
    """更新案件总览文档"""
    case_dir = Path(case_dir)
    overview_path = case_dir / "00_案件总览" / "00_案件总览.md"
    
    if not overview_path.exists():
        # 尝试创建基础总览文件
        suspect_name = case_dir.name.replace("案材料", "").split("涉嫌")[0]
        crime_name = case_dir.name.replace("案材料", "").split("涉嫌")[-1] if "涉嫌" in case_dir.name else "未知罪名"
        
        from init_case_workspace import init_workspace
        init_workspace(suspect_name, crime_name, case_dir.parent)
    
    if not overview_path.exists():
        return False
    
    content = overview_path.read_text(encoding="utf-8")
    
    today = datetime.now().strftime("%Y-%m-%d")
    relative_path = f"{subdir}/{filename}"
    doc_type_clean = doc_type.strip()
    
    # 检查是否已存在
    if filename in content:
        return True
    
    # 找到表格位置并插入新行
    lines = content.split("\n")
    new_lines = []
    inserted = False
    skip_next = False
    
    for i, line in enumerate(lines):
        if skip_next:
            skip_next = False
            continue
        new_lines.append(line)
        if not inserted and line.startswith("| 日期 | 文书名称 | 路径 |"):
            # 下一行是分隔线
            if i + 1 < len(lines):
                new_lines.append(lines[i + 1])
                new_lines.append(f"| {today} | {doc_type_clean} | {relative_path} |")
                inserted = True
                skip_next = True
    
    if inserted:
        overview_path.write_text("\n".join(new_lines), encoding="utf-8")
    
    return True


def main():
    parser = argparse.ArgumentParser(description="更新案件总览文档")
    parser.add_argument("--case-dir", "-d", required=True, help="案件文件夹路径")
    parser.add_argument("--file", "-f", required=True, help="文件名")
    parser.add_argument("--type", "-t", required=True, help="文档类型")
    parser.add_argument("--subdir", "-s", default="02_正式文书", help="子目录")
    args = parser.parse_args()
    
    result = update_index(args.case_dir, args.file, args.type, args.subdir)
    if result:
        print(f"✅ 案件总览已更新：{args.file}")
    else:
        print(f"⚠️ 未能更新案件总览")


if __name__ == "__main__":
    main()
