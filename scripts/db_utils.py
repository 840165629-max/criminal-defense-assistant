#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刑事辩护助手 — SQLite 数据库共享工具
提供上下文管理器、统一时间戳和通用初始化辅助。
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


def iso_now() -> str:
    """返回 ISO 格式当前时间"""
    return datetime.now().isoformat()


@contextmanager
def db_connection(db_path, row_factory=None):
    """
    SQLite 连接上下文管理器，确保连接最终被关闭。

    Args:
        db_path: 数据库文件路径（str 或 Path）
        row_factory: 可选的 row_factory（如 sqlite3.Row）

    Yields:
        sqlite3.Connection
    """
    conn = sqlite3.connect(str(db_path))
    if row_factory is not None:
        conn.row_factory = row_factory
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path, schema_sql: str) -> bool:
    """
    使用提供的 CREATE TABLE / CREATE INDEX SQL 初始化数据库。
    自动创建父目录。
    """
    p = Path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with db_connection(p) as conn:
            conn.executescript(schema_sql)
        return True
    except sqlite3.Error as e:
        print(f"数据库初始化失败 {p}: {e}")
        return False
