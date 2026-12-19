#!/usr/bin/env python3
"""
文件名去重脚本
当目标文件已存在时，自动追加版本号（v2, v3...）。
"""

import argparse
import os
import re
from pathlib import Path


def get_unique_filename(directory, filename):
    """获取不重复的文件名"""
    directory = Path(directory)
    filepath = directory / filename
    
    if not filepath.exists():
        return str(filepath)
    
    # 解析文件名
    stem = filepath.stem
    suffix = filepath.suffix
    
    # 检查是否已有版本号
    match = re.match(r'^(.*)_v(\d+)$', stem)
    if match:
        base_stem = match.group(1)
        start_version = int(match.group(2)) + 1
    else:
        base_stem = stem
        start_version = 2
    
    # 查找可用的版本号
    version = start_version
    while True:
        new_name = f"{base_stem}_v{version}{suffix}"
        new_path = directory / new_name
        if not new_path.exists():
            return str(new_path)
        version += 1


def main():
    parser = argparse.ArgumentParser(description="获取不重复的文件名")
    parser.add_argument("--dir", "-d", required=True, help="目标目录")
    parser.add_argument("--filename", "-f", required=True, help="原始文件名")
    args = parser.parse_args()
    
    unique_path = get_unique_filename(args.dir, args.filename)
    print(unique_path)


if __name__ == "__main__":
    main()
