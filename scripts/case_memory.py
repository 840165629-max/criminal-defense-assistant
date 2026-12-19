#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
案件记忆管理工具
使用 SQLite 建立轻量级案件数据库，支持跨对话续办案件。
"""

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DB_PATH = Path.home() / ".cache" / "criminal-defense-assistant" / "case_memory.db"


def ensure_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            suspect_name TEXT NOT NULL,
            crime_name TEXT NOT NULL,
            stage TEXT DEFAULT '待确认',
            status TEXT DEFAULT '进行中',
            strategy_summary TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            doc_name TEXT NOT NULL,
            doc_path TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS milestones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            event_name TEXT NOT NULL,
            event_date TEXT,
            note TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()


def get_case(suspect_name, crime_name):
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM cases WHERE suspect_name=? AND crime_name=? ORDER BY updated_at DESC LIMIT 1",
        (suspect_name, crime_name)
    )
    case = cursor.fetchone()
    if not case:
        conn.close()
        return None
    case_id = case["id"]
    cursor.execute("SELECT * FROM documents WHERE case_id=? ORDER BY created_at DESC", (case_id,))
    docs = cursor.fetchall()
    cursor.execute("SELECT * FROM milestones WHERE case_id=? ORDER BY event_date ASC", (case_id,))
    milestones = cursor.fetchall()
    conn.close()
    return dict(case), [dict(d) for d in docs], [dict(m) for m in milestones]


def create_case(suspect_name, crime_name, stage="待确认", strategy_summary=""):
    ensure_db()
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO cases (suspect_name, crime_name, stage, status, strategy_summary, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (suspect_name, crime_name, stage, "进行中", strategy_summary, now, now)
    )
    case_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return case_id


def update_case(suspect_name, crime_name, stage=None, status=None, strategy_summary=None):
    ensure_db()
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    case = get_case(suspect_name, crime_name)
    if not case:
        conn.close()
        return False
    case_id = case[0]["id"]
    now = datetime.now().isoformat()
    fields = []
    params = []
    if stage is not None:
        fields.append("stage=?")
        params.append(stage)
    if status is not None:
        fields.append("status=?")
        params.append(status)
    if strategy_summary is not None:
        fields.append("strategy_summary=?")
        params.append(strategy_summary)
    if not fields:
        conn.close()
        return True
    params.append(now)
    params.append(case_id)
    cursor.execute(f"UPDATE cases SET {', '.join(fields)}, updated_at=? WHERE id=?", params)
    conn.commit()
    conn.close()
    return True


def add_document(suspect_name, crime_name, doc_name, doc_path=""):
    ensure_db()
    case = get_case(suspect_name, crime_name)
    if not case:
        return False
    case_id = case[0]["id"]
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO documents (case_id, doc_name, doc_path, created_at) VALUES (?, ?, ?, ?)",
        (case_id, doc_name, doc_path, now)
    )
    conn.commit()
    conn.close()
    # 同时更新 updated_at
    update_case(suspect_name, crime_name)
    return True


def add_milestone(suspect_name, crime_name, event_name, event_date="", note=""):
    ensure_db()
    case = get_case(suspect_name, crime_name)
    if not case:
        return False
    case_id = case[0]["id"]
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO milestones (case_id, event_name, event_date, note, created_at) VALUES (?, ?, ?, ?, ?)",
        (case_id, event_name, event_date, note, now)
    )
    conn.commit()
    conn.close()
    update_case(suspect_name, crime_name)
    return True


def list_cases(limit=20):
    ensure_db()
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM cases ORDER BY updated_at DESC LIMIT ?",
        (limit,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def print_case_summary(suspect_name, crime_name):
    result = get_case(suspect_name, crime_name)
    if not result:
        print(f"未找到案件记录：{suspect_name} 涉嫌 {crime_name}")
        print("提示：可使用 `python3 scripts/case_memory.py --action create --name 姓名 --crime 罪名` 创建新案件")
        sys.exit(1)
    case, docs, milestones = result
    print(f"\n=== 案件续办上下文 ===")
    print(f"当事人：{case['suspect_name']}")
    print(f"涉嫌罪名：{case['crime_name']}")
    print(f"当前阶段：{case['stage']}")
    print(f"案件状态：{case['status']}")
    print(f"最后更新：{case['updated_at'][:19]}")
    if case['strategy_summary']:
        print(f"\n辩护策略摘要：\n{case['strategy_summary']}")
    if milestones:
        print(f"\n关键节点：")
        for m in milestones:
            date_str = f" ({m['event_date']})" if m['event_date'] else ""
            print(f"  - {m['event_name']}{date_str}: {m['note'] or ''}")
    if docs:
        print(f"\n已生成文书（最近5份）：")
        for d in docs[:5]:
            print(f"  - {d['created_at'][:10]} {d['doc_name']}")
    print(f"\n======================\n")


def main():
    parser = argparse.ArgumentParser(description="案件记忆管理工具")
    parser.add_argument("--action", "-a", required=True,
                        choices=["create", "get", "list", "update", "add_doc", "add_milestone", "continue"],
                        help="操作类型")
    parser.add_argument("--name", "-n", help="嫌疑人姓名")
    parser.add_argument("--crime", "-c", help="涉嫌罪名")
    parser.add_argument("--stage", help="案件阶段")
    parser.add_argument("--status", help="案件状态")
    parser.add_argument("--strategy", help="辩护策略摘要")
    parser.add_argument("--doc-name", help="文书名称")
    parser.add_argument("--doc-path", help="文书路径")
    parser.add_argument("--event", help="节点事件名称")
    parser.add_argument("--event-date", help="节点日期（YYYY-MM-DD）")
    parser.add_argument("--note", help="备注")
    args = parser.parse_args()

    if args.action == "create":
        if not args.name or not args.crime:
            print("错误：create 操作需要 --name 和 --crime")
            sys.exit(1)
        case_id = create_case(args.name, args.crime, args.stage or "待确认", args.strategy or "")
        print(f"✅ 案件已创建，ID: {case_id}")

    elif args.action == "get" or args.action == "continue":
        if not args.name or not args.crime:
            print("错误：get/continue 操作需要 --name 和 --crime")
            sys.exit(1)
        print_case_summary(args.name, args.crime)

    elif args.action == "list":
        cases = list_cases()
        print(f"\n最近 {len(cases)} 个案件：\n")
        for case in cases:
            print(f"[{case['status']}] {case['suspect_name']} 涉嫌 {case['crime_name']} | 阶段: {case['stage']} | 更新: {case['updated_at'][:19]}")
        print()

    elif args.action == "update":
        if not args.name or not args.crime:
            print("错误：update 操作需要 --name 和 --crime")
            sys.exit(1)
        ok = update_case(args.name, args.crime, args.stage, args.status, args.strategy)
        print("✅ 案件已更新" if ok else "❌ 案件不存在")

    elif args.action == "add_doc":
        if not args.name or not args.crime or not args.doc_name:
            print("错误：add_doc 操作需要 --name、--crime 和 --doc-name")
            sys.exit(1)
        ok = add_document(args.name, args.crime, args.doc_name, args.doc_path or "")
        print("✅ 文书记录已添加" if ok else "❌ 案件不存在")

    elif args.action == "add_milestone":
        if not args.name or not args.crime or not args.event:
            print("错误：add_milestone 操作需要 --name、--crime 和 --event")
            sys.exit(1)
        ok = add_milestone(args.name, args.crime, args.event, args.event_date or "", args.note or "")
        print("✅ 节点已添加" if ok else "❌ 案件不存在")


if __name__ == "__main__":
    main()
