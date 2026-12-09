# Sourced by the ktlint hook scripts. RANGES_AWK holds awk functions for a list
# of "start,end" line ranges (1-based, inclusive), one per line; prepend it to
# an awk program. load_ranges returns 0 when a line is not "start,end".

# shellcheck disable=SC2034
RANGES_AWK='
  function load_ranges(text,   items, pair, n, i) {
    n = split(text, items, "\n")
    for (i = 1; i <= n; i++) {
      if (items[i] == "") continue
      if (items[i] !~ /^[0-9]+,[0-9]+$/) return 0
      split(items[i], pair, ",")
      range_start[++range_count] = pair[1] + 0
      range_end[range_count] = pair[2] + 0
    }
    return 1
  }

  function touches(lo, hi,   i) {
    for (i = 1; i <= range_count; i++)
      if (lo <= range_end[i] && hi >= range_start[i]) return 1
    return 0
  }
'
