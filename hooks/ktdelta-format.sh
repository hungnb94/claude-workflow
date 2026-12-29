#!/bin/sh
# PostToolUse hook: `ktdelta hook claude` formats the changed lines of the
# Kotlin file Claude just wrote. Exits 2 only for a syntax error, which Claude
# can fix; any other failure is silent.
# Set CLAUDE_WORKFLOW_KTDELTA=off (or 0) to disable; the older
# CLAUDE_WORKFLOW_KTLINT=off still works.

case "${CLAUDE_WORKFLOW_KTDELTA:-}" in
  off | 0) exit 0 ;;
esac
[ "${CLAUDE_WORKFLOW_KTLINT:-}" = off ] && exit 0

# The ktdelta installer does not add its folder to PATH.
find_ktdelta() {
  installed="${HOME:-}/.local/bin/ktdelta"
  if command -v ktdelta >/dev/null 2>&1; then
    echo ktdelta
  elif [ -f "$installed" ] && [ -x "$installed" ]; then
    printf '%s\n' "$installed"
  else
    return 1
  fi
}

# Quotes inside JSON strings are escaped, so file content never matches.
edits_kotlin_file() {
  grep -Eq '"file_path"[[:space:]]*:[[:space:]]*"[^"]*\.kt"' 2>/dev/null
}

is_first_time_in_session() {
  mkdir "${TMPDIR:-/tmp}/claude-workflow-ktdelta-${CLAUDE_CODE_SESSION_ID:-unknown}" 2>/dev/null
}

print_install_reminder() {
  cat <<'JSON'
{"systemMessage": "Kotlin files are not formatted: ktdelta is not installed. Install it with: curl -fsSL https://github.com/hungnb94/ktdelta/releases/latest/download/install.sh | sh\nTo turn this hook off, set CLAUDE_WORKFLOW_KTDELTA=off."}
JSON
}

if ! ktdelta=$(find_ktdelta); then
  edits_kotlin_file && is_first_time_in_session && print_install_reminder
  exit 0
fi

report=$("$ktdelta" hook claude 2>&1 >/dev/null)
[ $? -eq 2 ] || exit 0

case "$report" in
  *.kt:[0-9]*:[0-9]*:*)
    printf '%s\n' "$report" >&2
    exit 2
    ;;
esac
exit 0
