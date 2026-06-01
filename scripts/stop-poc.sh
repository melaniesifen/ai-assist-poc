#!/usr/bin/env bash
set -euo pipefail

ports=("${POC_PORT:-8787}" "${POC_FRONTEND_PORT:-5179}")
found=0

for port in "${ports[@]}"; do
  pids="$(lsof -ti "tcp:${port}" 2>/dev/null || true)"
  if [[ -z "$pids" ]]; then
    printf 'No POC process found on port %s\n' "$port"
    continue
  fi

  found=1
  printf 'Stopping port %s: %s\n' "$port" "$pids"
  while IFS= read -r pid; do
    [[ -n "$pid" ]] || continue
    kill "$pid" 2>/dev/null || true
  done <<< "$pids"
done

if [[ "$found" -eq 0 ]]; then
  printf 'POC was not running.\n'
else
  printf 'POC stop signal sent.\n'
fi
