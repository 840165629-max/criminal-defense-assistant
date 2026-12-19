#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
审判阶段开庭材料合并工具
将发问提纲、质证意见书、辩护词等审判阶段文书合并为一份开庭材料，
并可选添加封面和目录。
新增：支持根据 --judge 参数自动插入法官画像庭审策略提示页。
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from word_generator import LegalDocumentGenerator


def main():
    parser = argparse.ArgumentParser(description="合并审判阶段开庭材料（发问提纲、质证意见、辩护词等）")
    parser.add_argument("--questioning", help="发问提纲 Word 文件路径")
    parser.add_argument("--evidence", help="质证意见书 Word 文件路径")
    parser.add_argument("--defense", help="辩护词 Word 文件路径")
    parser.add_argument("--docs", help="其他审判阶段文书路径，逗号分隔")
    parser.add_argument("-o", "--output", required=True, help="合并后的开庭材料输出路径")
    parser.add_argument("-n", "--name", dest="suspect_name", default="", help="嫌疑人/被告人姓名")
    parser.add_argument("-c", "--crime", dest="crime_name", default="", help="罪名")
    parser.add_argument("--include-cover-toc", action="store_true", help="添加封面和目录")
    parser.add_argument("--judge", help="主审法官姓名（自动从画像库提取庭审策略提示）")
    parser.add_argument("--judge-db", help="法官画像数据库路径（默认使用 ~/.cache/...）")
    args = parser.parse_args()

    doc_paths = []
    for path in [args.questioning, args.evidence, args.defense]:
        if path and Path(path).exists():
            doc_paths.append(str(Path(path).resolve()))

    if args.docs:
        for p in args.docs.split(","):
            p = p.strip()
            if p and Path(p).exists():
                doc_paths.append(str(Path(p).resolve()))

    if len(doc_paths) < 2:
        print("错误：至少需要提供两份有效的 Word 文档才能合并。", file=sys.stderr)
        sys.exit(1)

    # 法官画像策略提示
    if args.judge:
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            from judge_profile_builder import (
                get_db_path, get_judge_strategy_markdown, sqlite3
            )
            db_path = get_db_path(args.judge_db)
            if db_path.exists():
                conn = sqlite3.connect(str(db_path))
                strategy_md = get_judge_strategy_markdown(args.judge, conn)
                conn.close()
                if strategy_md:
                    # 生成临时策略提示 Word 文档
                    gen = LegalDocumentGenerator()
                    tmpdir = Path(tempfile.gettempdir()) / "trial_strategy"
                    tmpdir.mkdir(parents=True, exist_ok=True)
                    strategy_doc = tmpdir / f"{args.judge}_庭审策略提示.docx"
                    orig_cwd = os.getcwd()
                    try:
                        os.chdir(strategy_doc.parent)
                        gen.generate_document(
                            content=strategy_md,
                            doc_type="庭审策略提示",
                            output_path=str(strategy_doc),
                            skip_validation=True,
                            include_cover_toc=False,
                        )
                    finally:
                        os.chdir(orig_cwd)
                    # 插入到合并列表最前面
                    doc_paths.insert(0, str(strategy_doc))
                    print(f"已自动插入 {args.judge} 法官的庭审策略提示页")
                else:
                    print(f"提示：未在画像库中找到 {args.judge} 法官的策略数据")
            else:
                print(f"警告：法官画像数据库不存在 {db_path}，跳过策略提示")
        except Exception as e:
            print(f"警告：提取法官画像策略时出错 ({e})，跳过策略提示")

    generator = LegalDocumentGenerator()
    result = generator.merge_trial_documents(
        doc_paths=doc_paths,
        output_path=args.output,
        suspect_name=args.suspect_name,
        crime_name=args.crime_name,
        include_cover_toc=args.include_cover_toc
    )

    print(f"开庭材料已合并：{result}")


if __name__ == "__main__":
    main()
