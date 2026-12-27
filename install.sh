#!/bin/bash
set -e

echo "=== 刑事辩护律师AI助手 - 自动安装脚本 ==="
SKILL_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SKILL_DIR"

# 检测 Python
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未找到 python3，请先安装 Python 3.10+"
    exit 1
fi

PYTHON_VER=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "[信息] 检测到 Python $PYTHON_VER"

# 创建虚拟环境
if [ ! -d ".venv" ]; then
    echo "[1/3] 创建虚拟环境..."
    python3 -m venv .venv
fi

source .venv/bin/activate

# 安装依赖
echo "[2/3] 安装 Python 依赖..."
pip install --upgrade pip
pip install -r requirements.txt

# 验证关键脚本可执行
echo "[3/3] 验证环境..."
python3 -c "import docx; import matplotlib; import requests; print('核心依赖检查通过')"

echo ""
echo "=== 安装完成 ==="
echo "激活环境: source $SKILL_DIR/.venv/bin/activate"
echo "生成文书示例: python3 $SKILL_DIR/scripts/init_case_workspace.py --name 张三 --crime 诈骗罪"
