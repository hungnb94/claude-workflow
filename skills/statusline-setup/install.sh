#!/bin/sh
# Usage: install.sh [claude_config_dir]   (default: $HOME/.claude)
# Copies statusline.sh into the config dir and points settings.json at it.
# An existing statusline.sh or settings.json is backed up first; other settings keys are kept.
set -eu

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
CONFIG_DIR=${1:-"$HOME/.claude"}
TARGET="$CONFIG_DIR/statusline.sh"
SETTINGS="$CONFIG_DIR/settings.json"
STAMP=$(date +%Y%m%d%H%M%S)

if ! command -v jq >/dev/null 2>&1; then
  echo "error: jq is required (brew install jq)" >&2
  exit 1
fi

mkdir -p "$CONFIG_DIR"

if [ -f "$TARGET" ]; then
  if cmp -s "$SRC_DIR/statusline.sh" "$TARGET"; then
    echo "statusline.sh is already up to date"
  else
    cp "$TARGET" "$TARGET.bak.$STAMP"
    echo "backed up $TARGET to $TARGET.bak.$STAMP"
  fi
fi
cp "$SRC_DIR/statusline.sh" "$TARGET"
chmod +x "$TARGET"
echo "installed $TARGET"

if [ -f "$SETTINGS" ]; then
  if ! jq empty "$SETTINGS" >/dev/null 2>&1; then
    echo "error: $SETTINGS is not valid JSON; fix it and run again" >&2
    exit 1
  fi
  cp "$SETTINGS" "$SETTINGS.bak.$STAMP"
  echo "backed up $SETTINGS to $SETTINGS.bak.$STAMP"
else
  echo '{}' > "$SETTINGS"
fi

TMP_SETTINGS="$SETTINGS.tmp.$$"
jq --arg cmd "$TARGET" '.statusLine = {type: "command", command: $cmd, padding: 0, refreshInterval: 30}' \
  "$SETTINGS" > "$TMP_SETTINGS"
mv "$TMP_SETTINGS" "$SETTINGS"
echo "set statusLine in $SETTINGS"
