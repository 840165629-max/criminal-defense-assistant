#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
内测版打包脚本
执行后生成去敏化的内测版压缩包，自动清除所有API Key并附带配置提醒。
"""

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

SKILL_NAME = "criminal-defense-assistant"
SKILL_DIR = Path(__file__).resolve().parent.parent
BETA_DIR = Path.home() / ".cache" / SKILL_NAME / "beta_builds"
SENSITIVE_KEYS = [
    "yd_api_key",
    "yuandian_api_key",
    "alpha_api_key",
    "chineselaw_api_key",
]

BETA_NOTICE = """# ⚠️ 内测版配置提醒

本包为刑事辩护助手内测版，已自动移除所有敏感API Key。

## 使用前必须自行配置以下API Key

1. **元典 API Key**（如需法规/案例检索）
   - 配置位置：`config/search_config.json` 中的 `yuandian_api_key`
   - 或设置环境变量：`export YUANDIAN_API_KEY="your_key_here"`

2. **元典 API Key**（如需元典法条/案例检索）
   - 配置位置：`config/search_config.json` 中的 `yd_api_key`
   - 或设置环境变量：`export YD_API_KEY="your_key_here"`

3. **中国法律资源库 API Key**（如需向量检索/企业涉诉检索）
   - 配置位置：`config/search_config.json` 中的 `chineselaw_api_key`
   - 或设置环境变量：`export CHINESELAW_API_KEY="your_key_here"`

## 快速配置命令

```bash
# 方法1：直接修改配置文件
python3 -c "
import json
path = 'config/search_config.json'
with open(path, 'r') as f: c = json.load(f)
c['yd_api_key'] = '你的元典Key'
c['chineselaw_api_key'] = '你的中国法律资源库Key'
with open(path, 'w') as f: json.dump(c, f, ensure_ascii=False, indent=2)
"

# 方法2：使用环境变量（推荐，更安全）
export YD_API_KEY="your_key"
export CHINESELAW_API_KEY="your_key"
```

## 验证配置

```bash
python3 scripts/yd_search.py --mode fatiao --keyword "故意伤害罪"
```

---
*本内测版生成时间：{timestamp}*
*请勿将含API Key的配置文件提交到公共代码仓库。*
"""


def clean_config(config_path: Path):
    """清除配置文件中的敏感API Key"""
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    removed = []
    for key in SENSITIVE_KEYS:
        if key in config and config[key]:
            config[key] = ""
            removed.append(key)

    # 添加内测版注释
    config["_beta_notice"] = "本配置文件已自动去敏化。请阅读 BETA_README.md 配置你的API Key。"

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    return removed


def generate_beta():
    if not SKILL_DIR.exists():
        print(f"错误：技能目录不存在 {SKILL_DIR}")
        sys.exit(1)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    beta_name = f"{SKILL_NAME}_beta_{timestamp}"
    beta_path = BETA_DIR / beta_name
    zip_path = beta_path.with_suffix(".zip")

    # 清理旧构建
    if beta_path.exists():
        shutil.rmtree(beta_path)
    if zip_path.exists():
        zip_path.unlink()

    BETA_DIR.mkdir(parents=True, exist_ok=True)

    # 复制整个skill目录
    shutil.copytree(SKILL_DIR, beta_path, ignore=shutil.ignore_patterns(
        "*.pyc", "__pycache__", ".pytest_cache", ".git", "*.bak",
        "~",  # 忽略临时目录
    ))

    # 清除敏感配置
    config_path = beta_path / "config" / "search_config.json"
    removed = clean_config(config_path)

    # 写入内测版提醒文档
    notice_path = beta_path / "BETA_README.md"
    notice_path.write_text(BETA_NOTICE.format(timestamp=timestamp), encoding="utf-8")

    # 同时写入SKILL.md顶部提醒（如果存在）
    skill_md_path = beta_path / "SKILL.md"
    if skill_md_path.exists():
        original = skill_md_path.read_text(encoding="utf-8")
        banner = (
            "> ⚠️ **内测版提醒**：本包已自动移除敏感API Key。"
            "使用前请务必阅读 [BETA_README.md](BETA_README.md) 完成配置。\n\n"
        )
        skill_md_path.write_text(banner + original, encoding="utf-8")

    # 打包
    shutil.make_archive(str(beta_path), "zip", root_dir=beta_path.parent, base_dir=beta_name)

    # 清理临时目录
    shutil.rmtree(beta_path)

    print(f"✅ 内测版已生成：{zip_path}")
    print(f"   已清除的敏感字段：{', '.join(removed) if removed else '无（原本即为空）'}")
    print(f"   请将此压缩包分发给内测用户，并提醒其阅读 BETA_README.md 配置API Key。")
    return zip_path


if __name__ == "__main__":
    generate_beta()
