#!/usr/bin/env bash
# agy-image.sh — one-shot image generation/editing through the agy CLI.
# Usage: bash agy-image.sh "<prompt>" "<absolute target path>" [timeout_seconds]
# Prints one JSON line: {"status":"ok"|"error", ...}
set -u

PROMPT=${1:?prompt required}
TARGET=${2:?absolute target path required}
TIMEOUT=${3:-300}
BRAIN="$HOME/.gemini/antigravity-cli/brain"

case "$TARGET" in
  /*) ;;
  *) echo '{"status":"error","error":"target path must be absolute"}'; exit 2 ;;
esac

START=$(date +%s)

run_once() {
  local out
  out=$(mktemp)
  agy --dangerously-skip-permissions --effort low --print-timeout "${TIMEOUT}s" --print "$PROMPT" >"$out" 2>&1 &
  local pid=$!
  local last="" stable=0 found=""
  while kill -0 "$pid" 2>/dev/null; do
    local cand
    cand=$(find "$BRAIN" -type f \( -name '*.jpg' -o -name '*.jpeg' -o -name '*.png' -o -name '*.webp' \) \
      -newermt "@$((START-1))" -printf '%T@ %p\n' 2>/dev/null | sort -n | tail -1 | cut -d' ' -f2-)
    if [ -n "$cand" ]; then
      if [ "$cand" = "$last" ]; then
        stable=$((stable+1))
      else
        stable=0
        last="$cand"
      fi
      if [ "$stable" -ge 3 ]; then
        found="$cand"
        kill "$pid" 2>/dev/null
        break
      fi
    fi
    if [ $(( $(date +%s) - START )) -gt $((TIMEOUT + 15)) ]; then
      kill "$pid" 2>/dev/null
      break
    fi
    sleep 1
  done
  wait "$pid" 2>/dev/null
  echo "$found|$out"
}

validate_and_copy() {
  local src=$1
  python3 - "$src" "$TARGET" <<'PY'
import sys, os
from PIL import Image
src, target = sys.argv[1], sys.argv[2]
try:
    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        w, h = im.size
        im.load()
        if target.lower().endswith(".png"):
            im.convert("RGB").save(target, "PNG")
        else:
            im.convert("RGB").save(target)
    print(f"OK {w}x{h}")
except Exception as e:
    print(f"ERR {type(e).__name__}: {e}")
PY
}

ATTEMPT=1
while [ "$ATTEMPT" -le 2 ]; do
  RES=$(run_once)
  SRC=${RES%%|*}
  LOG=${RES#*|}
  if [ -n "$SRC" ] && [ -f "$SRC" ]; then
    VERDICT=""
    for _ in 1 2 3 4 5 6; do
      VERDICT=$(validate_and_copy "$SRC")
      case "$VERDICT" in OK\ *) break ;; esac
      sleep 1
    done
    if [ "${VERDICT#OK }" != "$VERDICT" ]; then
      DIMS=${VERDICT#OK }
      ELAPSED=$(( $(date +%s) - START ))
      printf '{"status":"ok","target":"%s","source":"%s","dimensions":"%s","elapsed":%d,"attempts":%d}\n' \
        "$TARGET" "$SRC" "$DIMS" "$ELAPSED" "$ATTEMPT"
      rm -f "$LOG"
      exit 0
    fi
  fi
  ATTEMPT=$((ATTEMPT+1))
done

TAILMSG=$(tail -n 3 "$LOG" 2>/dev/null | tr '\n' ' ' | tr '"' "'" | cut -c1-400)
printf '{"status":"error","error":"no valid image produced","agy_tail":"%s"}\n' "$TAILMSG"
rm -f "$LOG"
exit 1
