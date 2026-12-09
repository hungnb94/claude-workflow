#!/bin/sh
# Usage: ktlint-select-hunks.sh ORIGINAL FORMATTED RANGES
# Prints ORIGINAL with only the hunks of `diff ORIGINAL FORMATTED` that touch
# RANGES applied. RANGES holds one "start,end" line range of ORIGINAL per line
# (1-based, inclusive). A hunk that also covers lines outside RANGES is applied
# whole, and so is the other half of a line that ktlint moved. Exits 1 with
# nothing on stdout when the merge would lose or repeat a line, and another
# non-zero code when an input is missing or bad.

[ "$#" -eq 3 ] || {
  echo 'usage: ktlint-select-hunks.sh ORIGINAL FORMATTED RANGES' >&2
  exit 64
}

case "$0" in
  */*) here=${0%/*} ;;
  *) here=. ;;
esac
[ -f "$here/ktlint-ranges.sh" ] || exit 66
# shellcheck source=SCRIPTDIR/ktlint-ranges.sh
. "$here/ktlint-ranges.sh"

[ -f "$1" ] && [ -r "$1" ] || exit 66
[ -f "$2" ] && [ -r "$2" ] || exit 66

ends_with_newline() {
  [ ! -s "$1" ] || [ -z "$(tail -c 1 "$1")" ]
}

hunks=$(diff "$1" "$2")
case $? in
  0 | 1) ;;
  *) exit 70 ;;
esac

ORIGINAL=$1 FORMATTED=$2 RANGES=$3
export ORIGINAL FORMATTED RANGES

original_nl=0
formatted_nl=0
ends_with_newline "$1" && original_nl=1
ends_with_newline "$2" && formatted_nl=1

merged=$(
  printf '%s\n' "$hunks" | awk -v original_nl="$original_nl" -v formatted_nl="$formatted_nl" "$RANGES_AWK"'
    function parse_range(text, bounds,   parts, count) {
      count = split(text, parts, ",")
      bounds[1] = parts[1] + 0
      bounds[2] = (count > 1 ? parts[2] : parts[1]) + 0
    }

    function is_blank(text) {
      return text ~ /^[ \t]*$/
    }

    function can_move(text) {
      return text ~ /[A-Za-z0-9_]/ && orig_seen[text] == 1 && fmt_seen[text] == 1
    }

    function put(text, has_newline) {
      merged[++merged_count] = text
      merged_seen[text]++
      last_has_newline = has_newline
    }

    function put_original(from, to,   i) {
      for (i = from; i <= to; i++) put(orig[i], i < orig_count || original_nl)
    }

    function select_moved_lines(   text, from, to, grew) {
      do {
        grew = 0
        for (text in removed_by) {
          if (!(text in added_by)) continue
          from = removed_by[text]
          to = added_by[text]
          if (chosen[from] != chosen[to]) {
            chosen[from] = chosen[to] = 1
            grew = 1
          }
        }
      } while (grew)
    }

    function keeps_count(text,   low, high) {
      if (is_blank(text)) return 1
      low = orig_seen[text] < fmt_seen[text] ? orig_seen[text] : fmt_seen[text]
      high = orig_seen[text] > fmt_seen[text] ? orig_seen[text] : fmt_seen[text]
      return merged_seen[text] >= low && merged_seen[text] <= high
    }

    function is_consistent(   text) {
      for (text in orig_seen) if (!keeps_count(text)) return 0
      for (text in fmt_seen) if (!keeps_count(text)) return 0
      for (text in merged_seen) if (!keeps_count(text)) return 0
      return 1
    }

    BEGIN {
      if (!load_ranges(ENVIRON["RANGES"])) {
        bad_input = 1
        exit 65
      }

      while ((getline line < ENVIRON["ORIGINAL"]) > 0) orig_seen[orig[++orig_count] = line]++
      while ((getline line < ENVIRON["FORMATTED"]) > 0) fmt_seen[fmt[++fmt_count] = line]++
    }

    /^[0-9]+(,[0-9]+)?[acd][0-9]+(,[0-9]+)?$/ {
      header = $0
      op = header
      sub(/^[0-9,]+/, "", op)
      op = substr(op, 1, 1)
      left = header
      sub(/[acd].*/, "", left)
      right = header
      sub(/^[0-9,]+[acd]/, "", right)
      parse_range(left, a)
      parse_range(right, b)

      n = ++hunk_count
      if (op == "a") {
        orig_from[n] = a[1] + 1; orig_to[n] = a[1]
        lo = a[1]; hi = a[1] + 1
      } else {
        orig_from[n] = a[1]; orig_to[n] = a[2]
        lo = a[1]; hi = a[2]
      }
      if (op == "d") {
        fmt_from[n] = b[1] + 1; fmt_to[n] = b[1]
      } else {
        fmt_from[n] = b[1]; fmt_to[n] = b[2]
      }
      chosen[n] = touches(lo, hi)

      for (i = orig_from[n]; i <= orig_to[n]; i++) if (can_move(orig[i])) removed_by[orig[i]] = n
      for (j = fmt_from[n]; j <= fmt_to[n]; j++) if (can_move(fmt[j])) added_by[fmt[j]] = n
    }

    END {
      if (bad_input) exit 65

      # ktlint moves a line (import ordering) as a removal hunk plus an
      # insertion hunk; applying only one of them loses or repeats the line.
      # Lines without a name, such as a lone ")", are too common to pair, so a
      # merge that leaves them miscounted is refused instead.
      select_moved_lines()

      next_line = 1
      for (n = 1; n <= hunk_count; n++) {
        if (!chosen[n]) continue
        put_original(next_line, orig_from[n] - 1)
        for (j = fmt_from[n]; j <= fmt_to[n]; j++) put(fmt[j], j < fmt_count || formatted_nl)
        next_line = orig_to[n] + 1
      }
      put_original(next_line, orig_count)

      if (!is_consistent()) exit 1

      for (i = 1; i <= merged_count; i++) printf "%s%s", merged[i], (i < merged_count ? "\n" : "")
      if (merged_count && last_has_newline) printf "\n"
      printf "."
    }
  '
)
case $? in
  0) ;;
  1) exit 1 ;;
  *) exit 65 ;;
esac

printf '%s' "${merged%.}"
