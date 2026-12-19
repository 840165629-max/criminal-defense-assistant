#!/usr/bin/env python3
"""
正式文书自动保存脚本
将已生成的Word文档保存到 02_正式文书/ 目录，自动处理版本号防覆盖，
并更新案件总览文档。
"""

import argparse
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import find_case_dir, derive_suspect_crime_from_dir, sanitize_filename


def get_unique_filename(directory, filename):
    """获取不重复的文件名，自动追加版本号 v2, v3..."""
    directory = Path(directory)
    filepath = directory / filename

    if not filepath.exists():
        return str(filepath)

    stem = filepath.stem
    suffix = filepath.suffix

    match = re.match(r'^(.*)_v(\d+)$', stem)
    if match:
        base_stem = match.group(1)
        start_version = int(match.group(2)) + 1
    else:
        base_stem = stem
        start_version = 2

    version = start_version
    while True:
        new_name = f"{base_stem}_v{version}{suffix}"
        new_path = directory / new_name
        if not new_path.exists():
            return str(new_path)
        version += 1


def save_formal_doc(source_path, doc_type, case_dir=None, name=None, crime=None, base_dir=None):
    """保存正式文书到案件文件夹"""
    source_path = Path(source_path)
    if not source_path.exists():
        raise FileNotFoundError(f"源文件不存在：{source_path}")

    # 确定案件目录
    if not case_dir:
        if not name or not crime:
            raise ValueError("未提供 --case-dir 时，必须提供 --name 和 --crime")
        case_dir = find_case_dir(name, crime, base_dir)
        if not case_dir:
            raise RuntimeError(f"无法找到案件文件夹：{name} 涉嫌 {crime}")
    else:
        case_dir = Path(case_dir)

    formal_dir = case_dir / "02_正式文书"
    formal_dir.mkdir(parents=True, exist_ok=True)

    # 推断目标文件名
    today = datetime.now().strftime("%Y%m%d")
    if source_path.name.startswith("20") and len(source_path.name) > 10:
        # 文件名已规范，保留原名
        target_name = source_path.name
    else:
        # 从案件文件夹名推断姓名和罪名
        suspect_name, crime_name = derive_suspect_crime_from_dir(case_dir.name)
        doc_type_clean = sanitize_filename(doc_type)
        target_name = f"{today}_{suspect_name}_涉嫌{crime_name}_{doc_type_clean}.docx"

    # 获取唯一路径
    unique_path = Path(get_unique_filename(formal_dir, target_name))

    # 复制文件
    shutil.copy2(source_path, unique_path)

    # 更新案件总览
    from update_case_index import update_index
    update_index(str(case_dir), unique_path.name, doc_type, "02_正式文书")

    return unique_path


def main():
    parser = argparse.ArgumentParser(description="保存正式文书到案件文件夹")
    parser.add_argument("--source", "-s", required=True, help="源Word文档路径")
    parser.add_argument("--type", "-t", required=True, help="文书类型，如：辩护词、质证意见书、法律意见书")
    parser.add_argument("--name", "-n", help="当事人/嫌疑人姓名（未提供--case-dir时必须）")
    parser.add_argument("--crime", "-c", help="涉嫌罪名（未提供--case-dir时必须）")
    parser.add_argument("--case-dir", "-d", help="案件文件夹路径（优先于--name/--crime）")
    parser.add_argument("--base-dir", "-b", help="基础目录（默认~/Desktop）")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists() or not source.is_file():
        print(f"错误：源文件不存在或不是文件：{args.source}")
        sys.exit(1)
    
    doc_type = args.type.strip()
    if not doc_type:
        print("错误：--type 不能为空")
        sys.exit(1)

    try:
        unique_path = save_formal_doc(
            str(source), doc_type,
            case_dir=args.case_dir,
            name=args.name, crime=args.crime,
            base_dir=args.base_dir
        )
        print(f"✅ 正式文书已保存：{unique_path}")
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
