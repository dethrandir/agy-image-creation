#!/usr/bin/env bash
# Installs the agy-image-creation skill and its /agy-image-creation command.
# Re-run it to update.
#
#   curl -fsSL https://raw.githubusercontent.com/dethrandir/agy-image-creation/main/install.sh | bash
#
# Run from a checkout, it installs that checkout; piped, it downloads the repo.
set -eu

REPO=dethrandir/agy-image-creation
BRANCH=${AGY_IMAGE_BRANCH:-main}
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd || echo "")

TMP=""
cleanup() { [ -n "$TMP" ] && rm -rf "$TMP"; }
trap cleanup EXIT INT TERM

if [ -n "$HERE" ] && [ -f "$HERE/SKILL.md" ] && [ -f "$HERE/scripts/agy_image.py" ]; then
  SRC=$HERE
else
  TMP=$(mktemp -d)
  URL="https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH"
  echo "Downloading $REPO ($BRANCH)..."
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$URL" -o "$TMP/src.tar.gz"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$TMP/src.tar.gz" "$URL"
  else
    echo "error: curl or wget is required" >&2
    exit 1
  fi
  tar -xzf "$TMP/src.tar.gz" -C "$TMP"
  set -- "$TMP"/agy-image-creation-*/
  SRC=${1%/}
fi

CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
SKILL="$CONFIG/skills/agy-image-creation"
COMMANDS="$CONFIG/commands"

mkdir -p "$SKILL/scripts" "$COMMANDS"
cp -f "$SRC/SKILL.md" "$SKILL/SKILL.md"
cp -f "$SRC/scripts/agy_image.py" "$SKILL/scripts/agy_image.py"
cp -f "$SRC/scripts/agy-image.sh" "$SKILL/scripts/agy-image.sh"
chmod +x "$SKILL/scripts/agy_image.py" "$SKILL/scripts/agy-image.sh" 2>/dev/null || true
cp -f "$SRC/commands/agy-image-creation.md" "$COMMANDS/agy-image-creation.md"

echo "Installed /agy-image-creation"

if ! command -v agy >/dev/null 2>&1; then
  echo "  ! agy is not on PATH - install it and run: agy login"
fi
if ! python3 -c "import PIL" >/dev/null 2>&1 && ! python -c "import PIL" >/dev/null 2>&1; then
  echo "  ! Pillow is missing - run: python3 -m pip install pillow"
fi

echo "Restart OpenCode to pick it up."
