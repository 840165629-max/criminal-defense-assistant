#!/usr/bin/env python3
"""
中间产物自动落盘脚本
将分析内容保存为Markdown草稿到案件文件夹。
"""

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import find_case_dir, sanitize_filename


def save_draft(name, crime, doc_type, content, base_dir=None):
    """保存草稿到案件文件夹"""
    case_dir = find_case_dir(name, crime, base_dir)
    if not case_dir:
        # 自动初始化
        from init_case_workspace import init_workspace
        init_workspace(name, crime, base_dir)
        case_dir = find_case_dir(name, crime, base_dir)
        if not case_dir:
            raise RuntimeError(f"无法创建或找到案件文件夹：{name} 涉嫌 {crime}")
    
    draft_dir = case_dir / "01_分析草稿"
    today = datetime.now().strftime("%Y%m%d")
    
    # 清理文件名
    doc_type_clean = sanitize_filename(doc_type)
    filename = f"{today}_{doc_type_clean}.md"
    filepath = draft_dir / filename
    
    # 如果已存在，添加序号
    counter = 1
    while filepath.exists():
        filepath = draft_dir / f"{today}_{doc_type_clean}_{counter}.md"
        counter += 1
    
    filepath.write_text(content, encoding="utf-8")
    
    # 更新案件总览
    overview_path = case_dir / "00_案件总览" / "00_案件总览.md"
    if overview_path.exists():
        overview_text = overview_path.read_text(encoding="utf-8")
        # 在"已生成文书清单"表格后追加一行（如果内容还没被记录）
        relative_path = f"01_分析草稿/{filepath.name}"
        if filepath.name not in overview_text:
            lines = overview_text.split("\n")
            new_lines = []
            inserted = False
            skip_next = False
            for i, line in enumerate(lines):
                if skip_next:
                    skip_next = False
                    continue
                new_lines.append(line)
                if not inserted and line.startswith("| 日期 | 文书名称 | 路径 |"):
                    if i + 1 < len(lines) and lines[i + 1].startswith("|:---|"):
                        new_lines.append(lines[i + 1])
                        new_lines.append(f"| {today} | {doc_type_clean} | {relative_path} |")
                        inserted = True
                        skip_next = True
            if not inserted:
                # 如果没找到表格，就不插入
                pass
            else:
                overview_path.write_text("\n".join(new_lines), encoding="utf-8")
    
    return filepath


def main():
    parser = argparse.ArgumentParser(description="保存分析草稿到案件文件夹")
    parser.add_argument("--name", "-n", required=True, help="当事人/嫌疑人姓名")
    parser.add_argument("--crime", "-c", required=True, help="涉嫌罪名")
    parser.add_argument("--type", "-t", required=True, help="文档类型，如：案情梳理、辩护策略、案件分析报告")
    parser.add_argument("--content", "-x", help="文档内容（直接传入）")
    parser.add_argument("--file", "-f", help="从文件读取内容")
    parser.add_argument("--base-dir", "-b", help="基础目录（默认~/Desktop）")
    args = parser.parse_args()
    
    name = args.name.strip()
    crime = args.crime.strip()
    doc_type = args.type.strip()
    if not name or not crime or not doc_type:
        print("错误：--name、--crime、--type 不能为空")
        sys.exit(1)
    
    try:
        if args.content:
            content = args.content
        elif args.file:
            content = Path(args.file).read_text(encoding="utf-8")
        else:
            content = sys.stdin.read()
        
        filepath = save_draft(name, crime, doc_type, content, args.base_dir)
        print(f"✅ 草稿已保存：{filepath}")
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)


if __name__ == "__main__":
    import sys
    main()
