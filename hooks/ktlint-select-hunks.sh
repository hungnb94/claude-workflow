#!/bin/sh
# Usage: ktlint-select-hunks.sh ORIGINAL FORMATTED RANGES
# Prints ORIGINAL with only the hunks of `diff ORIGINAL FORMATTED` that touch
# RANGES applied. RANGES holds one "start,end" line range of ORIGINAL per line
# (1-based, inclusive). A hunk that also covers lines outside RANGES is applied
# whole. Exits non-zero with nothing on stdout when an input is missing or bad.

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

    function put(text, has_newline) {
      if (emitted) printf "\n"
      printf "%s", text
      emitted = 1
      last_has_newline = has_newline
    }

    function put_original(from, to,   i) {
      for (i = from; i <= to; i++) put(orig[i], i < orig_count || original_nl)
    }

    BEGIN {
      if (!load_ranges(ENVIRON["RANGES"])) {
        bad_input = 1
        exit 65
      }

      while ((getline line < ENVIRON["ORIGINAL"]) > 0) orig[++orig_count] = line
      while ((getline line < ENVIRON["FORMATTED"]) > 0) fmt[++fmt_count] = line

      next_line = 1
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

      if (op == "a") {
        orig_from = a[1] + 1; orig_to = a[1]
        lo = a[1]; hi = a[1] + 1
      } else {
        orig_from = a[1]; orig_to = a[2]
        lo = a[1]; hi = a[2]
      }
      if (op == "d") {
        fmt_from = b[1] + 1; fmt_to = b[1]
      } else {
        fmt_from = b[1]; fmt_to = b[2]
      }

      if (!touches(lo, hi)) next
      put_original(next_line, orig_from - 1)
      for (j = fmt_from; j <= fmt_to; j++) put(fmt[j], j < fmt_count || formatted_nl)
      next_line = orig_to + 1
    }

    END {
      if (bad_input) exit 65
      put_original(next_line, orig_count)
      if (emitted && last_has_newline) printf "\n"
      printf "."
    }
  '
) || exit 65

printf '%s' "${merged%.}"
