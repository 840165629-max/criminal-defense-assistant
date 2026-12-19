#!/usr/bin/env python3
"""
结案归档脚本
整理案件文件夹，生成归档清单，并打包为 ZIP 压缩文件。
可选生成归档副本文件夹（删除草稿以节省空间）。
"""

import argparse
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import derive_suspect_crime_from_dir


def archive_case(case_dir, create_copy=False):
    """归档案件"""
    case_dir = Path(case_dir)
    if not case_dir.exists():
        raise RuntimeError(f"案件文件夹不存在：{case_dir}")

    today = datetime.now().strftime("%Y%m%d")

    # 1. 清理分析草稿中的临时文件（保留.md文件，删除.temp等）
    draft_dir = case_dir / "01_分析草稿"
    if draft_dir.exists():
        for f in draft_dir.iterdir():
            if f.suffix in ['.temp', '.tmp', '.bak']:
                f.unlink()

    # 2. 核对正式文书命名
    formal_dir = case_dir / "02_正式文书"
    naming_issues = []
    if formal_dir.exists():
        for f in formal_dir.glob("*.docx"):
            # 命名规则：YYYYMMDD_姓名_涉嫌罪名_文书名称.docx
            if not f.name.startswith("20"):
                naming_issues.append(f.name)

    # 3. 生成归档清单
    archive_list = []
    for subdir in sorted(case_dir.iterdir()):
        if subdir.is_dir():
            files = sorted(subdir.iterdir())
            for f in files:
                if f.is_file():
                    archive_list.append(f"[{subdir.name}] {f.name}")

    archive_content = f"""# {case_dir.name} · 归档清单

**归档日期**：{datetime.now().strftime("%Y-%m-%d %H:%M")}
**案件文件夹**：{case_dir}

## 文件清单

| 序号 | 文件路径 |
|:---|:---|
"""
    for i, item in enumerate(archive_list, 1):
        archive_content += f"| {i} | {item} |\n"

    if naming_issues:
        archive_content += "\n## 命名规范问题\n\n以下文件可能不符合命名规则：\n"
        for name in naming_issues:
            archive_content += f"- {name}\n"
    else:
        archive_content += "\n## 命名规范检查\n\n✅ 所有正式文书命名规范。\n"

    archive_path = case_dir / "00_案件总览" / "归档清单.md"
    archive_path.write_text(archive_content, encoding="utf-8")

    # 4. 生成 ZIP 归档包
    # 从文件夹名推导姓名和罪名
    suspect_name, crime_name = derive_suspect_crime_from_dir(case_dir.name)

    zip_name = f"{today}_{suspect_name}_{crime_name}_归档.zip"
    zip_path = case_dir.parent / zip_name

    # 如果已存在则删除旧包
    if zip_path.exists():
        zip_path.unlink()

    # 打包整个案件文件夹
    shutil.make_archive(str(zip_path.with_suffix("")), 'zip', root_dir=case_dir.parent, base_dir=case_dir.name)

    # 5. 可选：生成归档副本
    copy_dir = None
    if create_copy:
        copy_dir = case_dir.parent / f"{case_dir.name}_归档版"
        if copy_dir.exists():
            shutil.rmtree(copy_dir)
        shutil.copytree(case_dir, copy_dir)

        # 归档版中删除草稿文件夹
        draft_copy = copy_dir / "01_分析草稿"
        if draft_copy.exists():
            shutil.rmtree(draft_copy)

        # 更新归档版中的归档清单
        archive_copy = copy_dir / "00_案件总览" / "归档清单.md"
        if archive_copy.exists():
            text = archive_copy.read_text(encoding="utf-8")
            text += "\n\n**注意**：本文件夹为归档副本，已删除分析草稿文件夹以节省空间。\n"
            archive_copy.write_text(text, encoding="utf-8")

    return archive_path, zip_path, copy_dir


def main():
    parser = argparse.ArgumentParser(description="结案归档")
    parser.add_argument("--case-dir", "-d", required=True, help="案件文件夹路径")
    parser.add_argument("--copy", "-c", action="store_true", help="额外生成归档副本文件夹（删除草稿）")
    args = parser.parse_args()

    case_dir = Path(args.case_dir)
    if not case_dir.exists() or not case_dir.is_dir():
        print(f"错误：案件文件夹不存在或不是目录：{args.case_dir}")
        sys.exit(1)

    try:
        archive_path, zip_path, copy_dir = archive_case(str(case_dir), args.copy)
        print(f"✅ 归档清单已生成：{archive_path}")
        print(f"✅ 归档压缩包已生成：{zip_path}")
        if copy_dir:
            print(f"✅ 归档副本已生成：{copy_dir}")
    except Exception as e:
        print(f"错误：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
