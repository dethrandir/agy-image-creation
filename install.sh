#!/usr/bin/env bash
# Installs the agy-image-creation skill and its /agy-image-creation command.
# Re-run it to update.
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
SKILL="$CONFIG/skills/agy-image-creation"
COMMANDS="$CONFIG/commands"

mkdir -p "$SKILL/scripts" "$COMMANDS"
cp -f "$HERE/SKILL.md" "$SKILL/SKILL.md"
cp -f "$HERE/scripts/agy_image.py" "$SKILL/scripts/agy_image.py"
cp -f "$HERE/scripts/agy-image.sh" "$SKILL/scripts/agy-image.sh"
chmod +x "$SKILL/scripts/agy_image.py" "$SKILL/scripts/agy-image.sh" 2>/dev/null || true
cp -f "$HERE/commands/agy-image-creation.md" "$COMMANDS/agy-image-creation.md"

echo "Installed /agy-image-creation"

if ! command -v agy >/dev/null 2>&1; then
  echo "  ! agy is not on PATH - install it and run: agy login"
fi
if ! python3 -c "import PIL" >/dev/null 2>&1 && ! python -c "import PIL" >/dev/null 2>&1; then
  echo "  ! Pillow is missing - run: python3 -m pip install pillow"
fi

echo "Restart OpenCode to pick it up."
