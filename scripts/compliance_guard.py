#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
合规性防火墙
在生成正式法律文书前执行二次确认、注入免责声明、记录操作日志。
"""

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DB_PATH = Path.home() / ".cache" / "criminal-defense-assistant" / "compliance_log.db"
DISCLAIMER_TEXT = (
    "（本材料由AI辅助生成，仅供律师工作参考，不构成正式法律意见。"
    "具体案件分析请以执业律师的最终意见为准。）"
)


def ensure_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS compliance_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            suspect_name TEXT,
            crime_name TEXT,
            doc_type TEXT,
            status TEXT NOT NULL,
            message TEXT,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def log_action(action, suspect_name, crime_name, doc_type, status, message=""):
    ensure_db()
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO compliance_logs (action, suspect_name, crime_name, doc_type, status, message, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (action, suspect_name, crime_name, doc_type, status, message, now)
    )
    conn.commit()
    conn.close()


def check_prerequisites(draft_path, has_researched=False, has_validated=False):
    """检查生成正式文书的前置条件"""
    errors = []
    warnings = []

    if not Path(draft_path).exists():
        errors.append(f"草稿文件不存在：{draft_path}")

    if not has_researched:
        warnings.append("未确认已完成前置法律法规/案例检索")

    if not has_validated:
        warnings.append("未确认已完成文书质检")

    return errors, warnings


def inject_disclaimer_to_markdown(draft_path, output_path=None):
    """向 Markdown 草稿注入免责声明"""
    content = Path(draft_path).read_text(encoding="utf-8")
    # 如果已经存在免责声明，不再重复注入
    if DISCLAIMER_TEXT in content:
        return content

    # 在文件末尾添加免责声明
    new_content = content.rstrip() + f"\n\n> {DISCLAIMER_TEXT}\n"

    out = output_path or draft_path
    Path(out).write_text(new_content, encoding="utf-8")
    return new_content


def interactive_confirm(suspect_name, crime_name, doc_type, errors, warnings):
    """交互式二次确认"""
    print("\n" + "=" * 50)
    print("          ⚠️  合规性确认")
    print("=" * 50)
    print(f"当事人：{suspect_name or '未填写'}")
    print(f"涉嫌罪名：{crime_name or '未填写'}")
    print(f"文书类型：{doc_type or '未填写'}")
    print("-" * 50)

    if errors:
        print("\n❌ 阻断性问题（必须解决后方可生成）：")
        for e in errors:
            print(f"  • {e}")

    if warnings:
        print("\n⚠️ 警告（建议确认）：")
        for w in warnings:
            print(f"  • {w}")

    if errors:
        print("\n由于存在阻断性问题，无法继续生成正式文书。\n")
        return False

    print("\n免责声明：")
    print(f"  {DISCLAIMER_TEXT}")
    print("\n请确认：")
    print("  1. 本材料已逐字审阅，法条引用已核验")
    print("  2. 本案已履行前置检索与质检程序")
    print("  3. 本材料对外提供前将附加AI辅助生成免责声明（如属草稿）")

    try:
        choice = input("\n是否确认继续生成正式文书？[yes/no]: ").strip().lower()
    except EOFError:
        # 非交互环境默认通过（由调用方负责真实确认）
        choice = "yes"

    return choice in ("yes", "y", "是", "确认")


def main():
    parser = argparse.ArgumentParser(description="合规性防火墙")
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # check
    check_parser = subparsers.add_parser("check", help="检查前置条件")
    check_parser.add_argument("--draft", required=True, help="Markdown 草稿路径")
    check_parser.add_argument("--researched", action="store_true", help="已确认完成前置检索")
    check_parser.add_argument("--validated", action="store_true", help="已确认完成质检")
    check_parser.add_argument("--json", action="store_true", help="JSON 输出")

    # confirm
    confirm_parser = subparsers.add_parser("confirm", help="二次确认")
    confirm_parser.add_argument("--name", help="嫌疑人姓名")
    confirm_parser.add_argument("--crime", help="涉嫌罪名")
    confirm_parser.add_argument("--doc-type", required=True, help="文书类型")
    confirm_parser.add_argument("--draft", required=True, help="Markdown 草稿路径")
    confirm_parser.add_argument("--researched", action="store_true")
    confirm_parser.add_argument("--validated", action="store_true")
    confirm_parser.add_argument("--json", action="store_true")
    confirm_parser.add_argument("--auto-yes", action="store_true", help="自动确认（用于自动化脚本）")

    # inject
    inject_parser = subparsers.add_parser("inject", help="注入免责声明")
    inject_parser.add_argument("--draft", required=True, help="Markdown 草稿路径")
    inject_parser.add_argument("--output", help="输出路径（默认覆盖原文件）")

    # log
    log_parser = subparsers.add_parser("log", help="记录操作日志")
    log_parser.add_argument("--action", required=True, help="操作名称")
    log_parser.add_argument("--name", help="嫌疑人姓名")
    log_parser.add_argument("--crime", help="涉嫌罪名")
    log_parser.add_argument("--doc-type", help="文书类型")
    log_parser.add_argument("--status", required=True, choices=["allowed", "denied", "injected", "warning"], help="状态")
    log_parser.add_argument("--message", default="", help="附加信息")

    args = parser.parse_args()

    if args.command == "check":
        errors, warnings = check_prerequisites(args.draft, args.researched, args.validated)
        result = {
            "pass": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        }
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print("通过" if result["pass"] else "未通过")
            for e in errors:
                print(f"  错误：{e}")
            for w in warnings:
                print(f"  警告：{w}")
        sys.exit(0 if result["pass"] else 1)

    elif args.command == "confirm":
        errors, warnings = check_prerequisites(args.draft, args.researched, args.validated)
        if args.auto_yes:
            confirmed = True
        else:
            confirmed = interactive_confirm(args.name, args.crime, args.doc_type, errors, warnings)

        status = "allowed" if confirmed else "denied"
        msg = "用户确认通过" if confirmed else "用户拒绝或存在阻断性错误"
        if errors:
            msg = "存在阻断性错误，确认被拒绝"
            status = "denied"

        log_action("confirm", args.name, args.crime, args.doc_type, status, msg)

        result = {
            "confirmed": confirmed and len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        }
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print("✅ 已确认，可以继续生成" if result["confirmed"] else "❌ 未确认，中止生成")
        sys.exit(0 if result["confirmed"] else 1)

    elif args.command == "inject":
        inject_disclaimer_to_markdown(args.draft, args.output)
        out = args.output or args.draft
        print(f"✅ 免责声明已注入：{out}")

    elif args.command == "log":
        log_action(args.action, args.name, args.crime, args.doc_type, args.status, args.message)
        print("✅ 日志已记录")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
