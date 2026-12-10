#!/usr/bin/env bash
# agy-image.sh — POSIX wrapper around agy_image.py (macOS, Linux, WSL).
# Windows users run the Python entry point directly:
#   python scripts\agy_image.py "<prompt>" "<absolute target path>" [timeout_seconds]
#
# Usage: bash agy-image.sh "<prompt>" "<absolute target path>" [timeout_seconds]
# Prints one JSON line: {"status":"ok"|"error", ...}
set -u

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo '{"status":"error","error":"python3 not found on PATH"}'
  exit 2
fi

exec "$PY" "$HERE/agy_image.py" "$@"
