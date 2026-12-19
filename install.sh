#!/usr/bin/env bash
# Cross-platform virtual environment setup for criminal-defense-assistant
# Works on Git Bash (Windows), Linux and macOS.
set -e

echo "=== 刑事辩护助手 - Python 环境安装 ==="
SKILL_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SKILL_DIR"

if command -v python3 >/dev/null 2>&1; then
  PY_BASE="python3"
elif command -v python >/dev/null 2>&1; then
  PY_BASE="python"
else
  echo "[错误] 未找到 python3 或 python，请先安装 Python 3.10+"
  exit 1
fi

PYTHON_VER=$("$PY_BASE" -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "[信息] 检测到 Python $PYTHON_VER"

if [ ! -d ".venv" ]; then
  echo "[1/3] 创建虚拟环境 .venv ..."
  "$PY_BASE" -m venv .venv
else
  echo "[1/3] 复用已有虚拟环境 .venv ..."
fi

if [ -f ".venv/Scripts/python.exe" ]; then
  VENV_PY=".venv/Scripts/python.exe"
elif [ -f ".venv/bin/python" ]; then
  VENV_PY=".venv/bin/python"
else
  echo "[错误] 未找到虚拟环境解释器"
  exit 1
fi

echo "[2/3] 安装 Python 依赖 ..."
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r requirements.txt

echo "[3/3] 验证核心依赖 ..."
"$VENV_PY" -c "import docx, matplotlib, requests; print('核心依赖检查通过')"

echo ""
echo "=== 安装完成 ==="
echo "虚拟环境解释器: $SKILL_DIR/$VENV_PY"
echo "下一步: 请按需配置 config/search_config.json 并编辑 SKILL.md 律师信息、替换律所页眉模板。"
