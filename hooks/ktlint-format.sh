#!/bin/sh
# PostToolUse hook: runs `ktlint --format` on the Kotlin file Claude just wrote.
# Fails open (exit 0, silent) on any missing prerequisite; exits 2 with the
# remaining violations on stderr (max 20 lines) when ktlint cannot autocorrect.
# CLAUDE_WORKFLOW_KTLINT picks the scope: changed (default) applies only the
# format hunks that touch lines changed since HEAD, file formats the whole
# file, off turns the hook off.

MAX_REPORT_LINES=20

case "${CLAUDE_WORKFLOW_KTLINT:-changed}" in
  off) exit 0 ;;
  file) scope='file' ;;
  *) scope='changed' ;;
esac

case "$0" in
  */*) here=${0%/*} ;;
  *) here=. ;;
esac

[ -f "$here/ktlint-ranges.sh" ] || exit 0
# shellcheck source=SCRIPTDIR/ktlint-ranges.sh
. "$here/ktlint-ranges.sh"

input=''
if [ ! -t 0 ]; then
  input=$(cat 2>/dev/null)
fi

has() {
  command -v "$1" >/dev/null 2>&1
}

json_field() {
  printf '%s' "$input" | jq -r "$1 // empty" 2>/dev/null
}

is_kotlin_source() {
  case "$1" in
    *.kt | *.kts) return 0 ;;
    *) return 1 ;;
  esac
}

has_glob_chars() {
  case "$1" in
    *'*'* | *'?'* | *'['* | *']'* | *'{'* | *'}'*) return 0 ;;
    *) return 1 ;;
  esac
}

find_ktlint() {
  if has ktlint; then
    echo ktlint
  elif [ -n "$root" ] && [ -f "$root/ktlint" ] && [ -x "$root/ktlint" ]; then
    echo "$root/ktlint"
  else
    return 1
  fi
}

run_in_project() {
  ( { cd "$root" 2>/dev/null || cd "${file%/*}/"; } && "$@" )
}

git_at_file() {
  git --no-pager --literal-pathspecs -C "${file%/*}/" "$@"
}

has_git_dir_above() {
  dir=${file%/*}
  while :; do
    [ -e "$dir/.git" ] && return 0
    [ -n "$dir" ] || return 1
    dir=${dir%/*}
  done
}

# Prints the scope for a tracked file, or fails on any git error so the hook
# never formats old lines just because git could not answer.
git_scope() {
  inside=$(git_at_file rev-parse --is-inside-work-tree 2>/dev/null) || {
    has_git_dir_above && return 1
    echo file
    return 0
  }
  [ "$inside" = true ] || {
    echo file
    return 0
  }
  git_at_file rev-parse --verify -q HEAD >/dev/null 2>&1
  case $? in
    0) ;;
    1) echo file; return 0 ;;
    *) return 1 ;;
  esac
  git_at_file ls-files --error-unmatch -- "${file##*/}" >/dev/null 2>&1
  case $? in
    0) echo changed ;;
    1) echo file ;;
    *) return 1 ;;
  esac
}

# git diffs a tracked symlink by the path it holds, not by the file content.
resolve_symlink() {
  target=$file
  hops=0
  while [ -h "$target" ]; do
    hops=$((hops + 1))
    [ "$hops" -le 40 ] || return 1
    link=$(readlink "$target" 2>/dev/null) || return 1
    case "$link" in
      /*) target=$link ;;
      *) target=${target%/*}/$link ;;
    esac
  done
  printf '%s\n' "$target"
}

changed_ranges() {
  diff_out=$(git_at_file diff -U0 --no-color --no-ext-diff --no-textconv HEAD -- "${file##*/}") || return 1
  printf '%s\n' "$diff_out" | awk '
    /^@@ / {
      n = split(substr($3, 2), new, ",")
      count = n > 1 ? new[2] + 0 : 1
      if (count > 0) printf "%d,%d\n", new[1], new[1] + count - 1
    }
  '
}

is_hard_linked() {
  [ -n "$(find "$file" -links +1 2>/dev/null)" ]
}

# A rename next to the file never leaves it half written if the hook is killed.
# A symlink or a hard-linked file is written in place so its links still share
# the new content.
replace_file_with() {
  if [ -h "$file" ] || is_hard_linked; then
    cat "$1" >"$file"
    return
  fi
  tmp=$(mktemp "${file%/*}/.${file##*/}.XXXXXX") || return 1
  cp -p "$file" "$tmp" && cat "$1" >"$tmp" && mv -f "$tmp" "$file"
}

format_changed_lines() {
  ranges=$(changed_ranges) || return 1
  [ -n "$ranges" ] || return 0
  tmp=''
  work=$(mktemp -d) || return 1
  trap 'rm -rf "$work" ${tmp:+"$tmp"}' EXIT
  trap 'exit 1' HUP INT TERM

  run_in_project "$bin" --log-level=none --format --stdin --stdin-path="$file" \
    <"$file" >"$work/formatted" 2>/dev/null
  case $? in
    0 | 1) ;;
    *) return 1 ;;
  esac
  # ktlint exits 0 with empty stdout when the file does not parse; the lint
  # that follows still reports the parse error.
  [ -s "$work/formatted" ] || [ ! -s "$file" ] || return 0

  sh "$here/ktlint-select-hunks.sh" "$file" "$work/formatted" "$ranges" >"$work/merged"
  case $? in
    0) ;;
    1) return 0 ;;
    *) return 1 ;;
  esac
  cmp -s "$work/merged" "$file" || replace_file_with "$work/merged"
}

changed_line_violations() {
  ranges=$(changed_ranges) || return 0
  [ -n "$ranges" ] || return 0
  # ktlint exits 0 even when the file does not parse, so the output decides.
  lint=$(run_in_project "$bin" --log-level=none --stdin --stdin-path="$file" <"$file" 2>&1)
  printf '%s\n' "$lint" | RANGES=$ranges FILE=$file awk "$RANGES_AWK"'
    BEGIN {
      if (!load_ranges(ENVIRON["RANGES"])) exit 65
    }
    /^<stdin>:[0-9]+:[0-9]+: / {
      split($0, parts, ":")
      line = parts[2] + 0
      if (touches(line, line)) print ENVIRON["FILE"] substr($0, length("<stdin>") + 1)
    }
  '
}

truncate_report() {
  awk -v max="$MAX_REPORT_LINES" '
    NR <= max { print }
    END { if (NR > max) printf "... (%d more lines truncated)\n", NR - max }
  '
}

has jq || exit 0

file=$(json_field '.tool_input.file_path')
is_kotlin_source "$file" || exit 0

cwd=$(json_field '.cwd')
root=${CLAUDE_PROJECT_DIR:-$cwd}
case "$file" in
  /*) ;;
  *)
    base=${cwd:-$root}
    [ -n "$base" ] || exit 0
    file="$base/$file"
    ;;
esac

has_glob_chars "$file" && exit 0
[ -f "$file" ] || exit 0

bin=$(find_ktlint) || exit 0

if [ "$scope" = changed ]; then
  if [ -h "$file" ]; then
    file=$(resolve_symlink) || exit 0
    has_glob_chars "$file" && exit 0
  fi
  if has git; then
    scope=$(git_scope) || exit 0
  else
    has_git_dir_above && exit 0
    scope='file'
  fi
fi

if [ "$scope" = changed ]; then
  format_changed_lines || exit 0
  out=$(changed_line_violations)
else
  out=$(run_in_project "$bin" --format "$file" 2>&1) && exit 0
fi
[ -n "$out" ] || exit 0

{
  printf 'ktlint could not autocorrect %s:\n' "$file"
  printf '%s\n' "$out" | truncate_report
} >&2
exit 2
