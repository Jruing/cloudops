#!/usr/bin/env bash
# 运维综合管理平台 —— 源码环境一键安装与启动（Linux / macOS）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

# 安装后 uv / node 可能不在当前 PATH，记录真实路径供后续使用
UV=""

find_uv() {
  command -v uv 2>/dev/null && return
  [ -n "$UV" ] && [ -x "$UV" ] && echo "$UV" && return
  [ -x "$HOME/.local/bin/uv" ] && echo "$HOME/.local/bin/uv" && return
  echo ""
}

install_uv() {
  echo "  未检测到 uv，正在安装..."
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- https://astral.sh/uv/install.sh | sh
  else
    echo "错误: 需要 curl 或 wget 才能安装 uv，请先安装其一" >&2
    exit 1
  fi
  UV="$HOME/.local/bin/uv"
}

check_node() {
  # 返回 0 表示 node 可用且 >= 22
  command -v node >/dev/null 2>&1 || return 1
  local major
  major="$(node -v | sed 's/^v//' | cut -d. -f1)"
  [ "$major" -ge 22 ]
}

install_node() {
  echo "  未检测到 Node.js >= 22.12，正在安装..."
  if command -v apt-get >/dev/null 2>&1; then
    curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
    sudo apt-get install -y nodejs
  elif command -v dnf >/dev/null 2>&1; then
    curl -fsSL https://rpm.nodesource.com/setup_22.x | sudo -E bash -
    sudo dnf install -y nodejs
  elif command -v brew >/dev/null 2>&1; then
    brew install node@22
    # brew node@22 需手动加入 PATH（Intel / Apple Silicon 两个位置）
    export PATH="/opt/homebrew/opt/node@22/bin:/usr/local/opt/node@22/bin:$PATH"
  elif [ -s "$HOME/.nvm/nvm.sh" ]; then
    source "$HOME/.nvm/nvm.sh"
    nvm install 22
  else
    echo "错误: 无法自动安装 Node.js，请手动安装 https://nodejs.org/（>= 22.12）" >&2
    exit 1
  fi
}

echo "==> [1/4] 检查并安装工具链"

UV="$(find_uv)"
if [ -n "$UV" ]; then
  echo "  uv 已安装: $UV"
else
  install_uv
fi

# uv 需要 Python 3.12（backend/.python-version）来创建虚拟环境；缺失时自动安装
if ! "$UV" python find 3.12 >/dev/null 2>&1; then
  echo "  未检测到 Python 3.12，正在通过 uv 安装..."
  "$UV" python install 3.12
fi

if check_node && command -v npm >/dev/null 2>&1; then
  echo "  Node.js/npm 已安装: node $(node -v)"
else
  install_node
  check_node || { echo "错误: Node.js 安装后仍不可用（>= 22.12）" >&2; exit 1; }
  command -v npm >/dev/null 2>&1 || { echo "错误: npm 不可用" >&2; exit 1; }
  echo "  Node.js 安装完成: node $(node -v)"
fi

echo "==> [2/4] 安装依赖"
if [ -d "$BACKEND/.venv" ]; then
  echo "  backend/.venv 已存在，跳过 uv sync"
else
  (cd "$BACKEND" && "$UV" sync)
fi

if [ -d "$FRONTEND/node_modules" ]; then
  echo "  frontend/node_modules 已存在，跳过 npm install"
else
  (cd "$FRONTEND" && npm install)
fi

echo "==> [3/4] 启动开发服务（监听 0.0.0.0，局域网可访问）"
echo "  后端 API: http://localhost:8000/docs"
echo "  前端页面: http://localhost:8001"
echo "  默认账号: admin / admin123"
echo "  Ctrl+C 停止"

(cd "$BACKEND" && "$UV" run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
BACKEND_PID=$!

(cd "$FRONTEND" && npm run dev) &
FRONTEND_PID=$!

cleanup() {
  trap - EXIT INT TERM   # 防止 kill 进程组时自身再次触发 trap
  echo ""
  echo "正在停止服务..."
  # 非交互 bash 中后台任务与脚本同属一个进程组，按 $$（脚本 PGID）终止
  kill -- -$$ 2>/dev/null || kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

wait
