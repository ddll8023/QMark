#!/bin/bash
# QMark 开发启动脚本（macOS）：环境守卫、双服务编排、统一退出链。双击运行或终端执行均可。
set -uo pipefail

# 图形界面启动的 PATH 常缺少 Homebrew，主动补齐。
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
API_PORT=28417
WEB_PORT=28418

MODE="all"
case "${1:-}" in
  --backend) MODE="backend" ;;
  --frontend) MODE="frontend" ;;
  "") ;;
  *)
    echo "用法: $0 [--backend|--frontend]" >&2
    exit 2
    ;;
esac

API_PID=""
WEB_PID=""
abnormal=0

cleanup() {
  local code=$?
  trap - INT TERM EXIT
  set +u
  if [[ -n "${API_PID:-}" ]]; then
    kill "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  if [[ -n "${WEB_PID:-}" ]]; then
    kill "$WEB_PID" 2>/dev/null || true
    wait "$WEB_PID" 2>/dev/null || true
  fi
  if [[ "$code" -eq 130 || "$code" -eq 143 ]]; then
    code=0
  fi
  if [[ "$code" -ne 0 || "$abnormal" -ne 0 ]]; then
    echo "启动异常或提前退出，按回车关闭窗口…" >&2
    read -r || true
  fi
  exit "$code"
}
trap cleanup INT TERM EXIT

fail() {
  echo "[守卫] $1" >&2
  abnormal=1
  exit 1
}

port_busy() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
}

command -v uv >/dev/null 2>&1 || fail "未找到 uv，请先安装 uv"
command -v node >/dev/null 2>&1 || fail "未找到 node，请先安装 Node.js"
command -v npm >/dev/null 2>&1 || fail "未找到 npm，请先安装 Node.js"
[[ -x "$BACKEND/.venv/bin/python" ]] || fail "后端依赖未安装：cd backend && uv sync"
[[ -d "$FRONTEND/node_modules" ]] || fail "前端依赖未安装：cd frontend && npm install"
if [[ "$MODE" != "frontend" ]] && port_busy "$API_PORT"; then fail "端口 $API_PORT 已被占用"; fi
if [[ "$MODE" != "backend" ]] && port_busy "$WEB_PORT"; then fail "端口 $WEB_PORT 已被占用"; fi

# 本地开发默认连随仓库的 SQLite（相对 backend/，即 backend/data/qmark.db）；
# 外部已设置则沿用，需要连服务端 MySQL 时先 export QMARK_DATABASE_URL。
export QMARK_DATABASE_URL="${QMARK_DATABASE_URL:-sqlite:///./data/qmark.db}"
export QMARK_COOKIE_SECURE="${QMARK_COOKIE_SECURE:-false}"
# 开发期默认 DEBUG 且落盘（backend/data/logs/），按天轮转、保留 30 天；外部已设置则沿用。
export QMARK_LOG_LEVEL="${QMARK_LOG_LEVEL:-DEBUG}"
export QMARK_LOG_FILE="${QMARK_LOG_FILE:-./data/logs/qmark.log}"

if [[ "$MODE" != "frontend" ]]; then
  (
    cd "$BACKEND" || exit 1
    exec uv run uvicorn qmark.main:app --host 127.0.0.1 --port "$API_PORT" 2>&1 | sed 's/^/[api] /'
  ) &
  API_PID=$!
fi

if [[ "$MODE" != "backend" ]]; then
  (
    cd "$FRONTEND" || exit 1
    exec npm run dev -- --port "$WEB_PORT" 2>&1 | sed 's/^/[web] /'
  ) &
  WEB_PID=$!
fi

echo "QMark 启动完成：API http://127.0.0.1:${API_PORT}，Web http://localhost:${WEB_PORT}"
echo "按 Ctrl+C 停止全部服务。"
wait
