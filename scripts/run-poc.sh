#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
backend_dir="$repo_dir/backend"
frontend_dir="$repo_dir/frontend"

backend_host="${POC_HOST:-127.0.0.1}"
backend_port="${POC_PORT:-8787}"
frontend_host="${POC_FRONTEND_HOST:-127.0.0.1}"
frontend_port="${POC_FRONTEND_PORT:-5179}"
frontend_url="${POC_FRONTEND_URL:-http://localhost:${frontend_port}}"
browser="${POC_BROWSER:-Firefox}"
open_browser=1

usage() {
  cat <<EOF
Usage: scripts/run-poc.sh [--no-open]

Starts the POC backend and frontend, waits until both respond, then opens
${frontend_url} in ${browser}.

Environment overrides:
  POC_HOST              Backend host, default 127.0.0.1
  POC_PORT              Backend port, default 8787
  POC_FRONTEND_HOST     Frontend host, default 127.0.0.1
  POC_FRONTEND_PORT     Frontend port, default 5179
  POC_FRONTEND_URL      URL to open, default http://localhost:5179
  POC_BROWSER           Browser app name, default Firefox
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-open)
      open_browser=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

require_file() {
  local path="$1"
  local help="$2"
  if [[ ! -e "$path" ]]; then
    printf '%s\n' "$help" >&2
    exit 1
  fi
}

require_file "$repo_dir/.env" "Missing .env. Run: cp .env.example .env, then fill in Google and OpenAI credentials."
require_file "$backend_dir/.venv/bin/uvicorn" "Missing backend venv. Run backend setup from README.md first."
require_file "$frontend_dir/node_modules/.bin/vite" "Missing frontend dependencies. Run: cd frontend && npm install"

backend_pid=""
frontend_pid=""

cleanup() {
  if [[ -n "$frontend_pid" ]] && kill -0 "$frontend_pid" 2>/dev/null; then
    kill "$frontend_pid" 2>/dev/null || true
  fi
  if [[ -n "$backend_pid" ]] && kill -0 "$backend_pid" 2>/dev/null; then
    kill "$backend_pid" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

wait_for_url() {
  local url="$1"
  local label="$2"
  local attempts=60

  for _ in $(seq 1 "$attempts"); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      printf '%s is ready: %s\n' "$label" "$url"
      return 0
    fi
    sleep 0.5
  done

  printf '%s did not become ready: %s\n' "$label" "$url" >&2
  return 1
}

printf 'Starting backend on http://%s:%s\n' "$backend_host" "$backend_port"
(
  cd "$backend_dir"
  exec .venv/bin/uvicorn ai_assist_poc.app:app --reload --host "$backend_host" --port "$backend_port"
) &
backend_pid="$!"

wait_for_url "http://${backend_host}:${backend_port}/health" "Backend"

printf 'Starting frontend on http://%s:%s\n' "$frontend_host" "$frontend_port"
(
  cd "$frontend_dir"
  exec npx vite --host "$frontend_host" --port "$frontend_port"
) &
frontend_pid="$!"

wait_for_url "http://${frontend_host}:${frontend_port}/" "Frontend"

if [[ "$open_browser" -eq 1 ]]; then
  printf 'Opening %s in %s\n' "$frontend_url" "$browser"
  open -a "$browser" "$frontend_url"
fi

printf '\nPOC is running. Press Ctrl+C to stop backend and frontend.\n'
wait
