#!/usr/bin/env python3
"""
案件工作区自动初始化脚本
在桌面创建标准化的案件文件夹结构。
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path


def init_workspace(suspect_name, crime_name, base_dir=None):
    """初始化案件工作区"""
    if not base_dir:
        base_dir = Path.home() / "Desktop"
    else:
        base_dir = Path(base_dir)
    
    # 清理罪名中的"罪"字，使文件夹名称更简洁
    crime_clean = crime_name.replace("罪", "").replace("涉嫌", "")
    folder_name = f"{suspect_name}涉嫌{crime_clean}案材料"
    case_dir = base_dir / folder_name
    
    # 如果已存在，添加数字后缀
    counter = 1
    original_case_dir = case_dir
    while case_dir.exists():
        case_dir = base_dir / f"{folder_name}({counter})"
        counter += 1
    
    # 创建子目录
    dirs = [
        case_dir / "00_案件总览",
        case_dir / "01_分析草稿",
        case_dir / "02_正式文书",
        case_dir / "03_证据材料",
        case_dir / "04_references",
        case_dir / "05_工作记录",
        case_dir / "06_庭审材料",
    ]
    for d in dirs:
        d.mkdir(parents=True)
    
    # 创建案件总览文件
    overview_path = case_dir / "00_案件总览" / "00_案件总览.md"
    today = datetime.now().strftime("%Y-%m-%d")
    overview_content = f"""# {suspect_name}涉嫌{crime_clean}案 · 案件总览

## 基本信息
- **当事人**：{suspect_name}
- **涉嫌罪名**：{crime_name}
- **承办律师**：（请填写）
- **建档日期**：{today}
- **当前阶段**：待确认

## 已生成文书清单
| 日期 | 文书名称 | 路径 |
|:---|:---|:---|

## 关键日期
- 拘留日期：
- 逮捕日期：
- 审查起诉届满：
- 一审开庭日期：

## 辩护策略摘要
（待补充）

## 待办事项
- [ ] 
"""
    overview_path.write_text(overview_content, encoding="utf-8")
    
    # 创建办案日志文件
    log_path = case_dir / "05_工作记录" / "办案日志.md"
    log_content = f"""# 办案日志

## {today}
- **操作**：案件工作区初始化
- **内容**：建立标准案件文件夹结构
- **备注**：
"""
    log_path.write_text(log_content, encoding="utf-8")
    
    return case_dir


def main():
    parser = argparse.ArgumentParser(description="案件工作区自动初始化")
    parser.add_argument("--name", "-n", required=True, help="当事人/嫌疑人姓名")
    parser.add_argument("--crime", "-c", required=True, help="涉嫌罪名")
    parser.add_argument("--base-dir", "-b", help="基础目录（默认~/Desktop）")
    args = parser.parse_args()
    
    name = args.name.strip()
    crime = args.crime.strip()
    if not name or not crime:
        print("错误：--name 和 --crime 不能为空")
        sys.exit(1)
    
    try:
        case_dir = init_workspace(name, crime, args.base_dir)
        print(f"✅ 案件工作区已创建：{case_dir}")
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
