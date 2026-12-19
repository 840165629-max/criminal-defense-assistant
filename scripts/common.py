#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刑事辩护助手 — 共享工具模块
集中处理跨脚本的基础设施：路径解析、JSON I/O、文件名清理、案件目录发现等。
"""

import json
import re
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional


SKILL_PATH = Path(__file__).resolve().parent.parent


def get_skill_path() -> Path:
    """返回 skill 根目录路径"""
    return SKILL_PATH


def setup_imports():
    """
    将 skill 根目录和 scripts 目录加入 sys.path，供直接运行的脚本使用。
    若已存在则避免重复插入。
    """
    skill = str(SKILL_PATH)
    scripts = str(SKILL_PATH / "scripts")
    for p in (skill, scripts):
        if p not in sys.path:
            sys.path.insert(0, p)


def load_json(path) -> dict:
    """安全读取 JSON 文件，失败时返回空 dict 并打印警告"""
    p = Path(path) if not isinstance(path, Path) else path
    if not p.exists():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"警告：JSON 解析失败 {p}: {e}")
        return {}
    except Exception as e:
        print(f"警告：读取文件失败 {p}: {e}")
        return {}


def save_json(path, data, indent=2) -> bool:
    """安全写入 JSON 文件"""
    p = Path(path) if not isinstance(path, Path) else path
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        return True
    except Exception as e:
        print(f"错误：写入 JSON 失败 {p}: {e}")
        return False


def sanitize_filename(name: str) -> str:
    """去除文件名中的非法字符"""
    return re.sub(r'[\\/:*?"<>|]', '', name)


def format_datetime(dt=None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """格式化日期时间，默认返回当前时间"""
    if dt is None:
        dt = datetime.now()
    return dt.strftime(fmt)


def iso_now() -> str:
    """返回 ISO 格式当前时间"""
    return datetime.now().isoformat()


# =============================================================================
# 案件目录发现（从 save_formal_doc.py / save_draft.py / init_case_workspace.py
# / archive_case.py 中提取的统一逻辑）
# =============================================================================


def find_case_dir(name: str, crime: str, base_dir=None) -> Optional[Path]:
    """
    在 base_dir（默认 ~/Desktop）下查找案件文件夹。
    文件夹命名规则：{name}涉嫌{crime_clean}案材料
    返回最新修改的候选目录，若未找到则返回 None。
    """
    base = Path(base_dir) if base_dir else Path.home() / "Desktop"
    if not base.exists():
        return None

    crime_clean = crime.replace("罪", "").replace("涉嫌", "")
    folder_prefix = f"{name}涉嫌{crime_clean}案材料"

    candidates = sorted(
        [d for d in base.iterdir() if d.is_dir() and d.name.startswith(folder_prefix)],
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def derive_suspect_crime_from_dir(dir_name: str) -> tuple[str, str]:
    """
    从案件文件夹名称反向推导姓名和罪名。
    例如：'张三涉嫌盗窃案材料' -> ('张三', '盗窃')
    若无法拆分，返回 (dir_name, '未知罪名')
    """
    folder_name = dir_name.replace("案材料", "")
    parts = folder_name.split("涉嫌", 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return folder_name, "未知罪名"


def ensure_case_dir_exists(name: str, crime: str, base_dir=None) -> Path:
    """
    确保案件目录存在；若不存在则尝试通过 init_case_workspace 初始化。
    返回 case_dir Path。
    """
    case_dir = find_case_dir(name, crime, base_dir)
    if case_dir:
        return case_dir

    # 尝试自动初始化
    import subprocess

    script_dir = Path(__file__).parent
    cmd = [sys.executable, str(script_dir / "init_case_workspace.py"), "--name", name, "--crime", crime]
    if base_dir:
        cmd.extend(["--base-dir", str(base_dir)])
    subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60)

    case_dir = find_case_dir(name, crime, base_dir)
    if not case_dir:
        raise RuntimeError(f"无法创建或找到案件文件夹：{name} 涉嫌 {crime}")
    return case_dir
