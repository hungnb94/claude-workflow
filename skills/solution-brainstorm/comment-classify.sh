#!/bin/sh
# Usage: comment-added-lines.sh < diff | comment-classify.sh
# Prints "<path>:<line>: <comment>" and a hint for every added comment line,
# then a summary line. Exits 1 when it found one, 0 when it found none.

exec awk -F '\t' '
  function extension(name,   base) {
    base = tolower(name)
    sub(/.*\//, "", base)
    if (base !~ /\./) return ""
    sub(/.*\./, "", base)
    return base
  }

  function family(name, ext,   base) {
    base = tolower(name)
    sub(/.*\//, "", base)
    if (base == "dockerfile" || base == "makefile") return "hash"
    if (ext ~ /^(kt|kts|java|swift|js|jsx|mjs|cjs|ts|tsx|go|c|h|cc|cpp|cxx|hpp|hh|m|mm|cs|dart|scala|rs|gradle|groovy|php)$/) return "c"
    if (ext ~ /^(py|sh|bash|zsh|fish|rb|pl|pm|yml|yaml|toml|properties|r|mk)$/) return "hash"
    return ""
  }

  function trim(text) {
    sub(/^[ \t\r]+/, "", text)
    sub(/[ \t\r]+$/, "", text)
    return text
  }

  function note(from, to, text) {
    if (first == 0) first = from
    last = to
    body = body " " text
  }

  function closing_quote(s, i, q,   n, c) {
    n = length(s)
    for (i++; i <= n; i++) {
      c = substr(s, i, 1)
      if (c == "\\") i++
      else if (c == q) return i
    }
    return 0
  }

  function char_literal_length(s, i,   close_at) {
    if (substr(s, i + 1, 1) == "\\") {
      close_at = closing_quote(s, i, "\047")
      return close_at && close_at - i <= 9 ? close_at - i + 1 : 0
    }
    if (substr(s, i + 1, 1) != "\047" && substr(s, i + 2, 1) == "\047") return 3
    return 0
  }

  function opens_scalar(s, i,   before) {
    before = substr(s, 1, i - 1)
    if (ext ~ /^(yml|yaml)$/) return before ~ /^[ \t]*$|[:-][ \t]+$|[[,{][ \t]*$/
    if (ext == "toml") return before ~ /^[ \t]*$|=[ \t]*$|[[,{][ \t]*$/
    return 1
  }

  function multi_line_opener(s, i) {
    if (substr(s, i, 3) == "\"\"\"" && ext ~ TRIPLE_DOUBLE_STRINGS) return "\"\"\""
    if (substr(s, i, 3) == "\047\047\047" && ext ~ TRIPLE_SINGLE_STRINGS) return "\047\047\047"
    if (substr(s, i, 1) == "`" && ext ~ MULTI_LINE_BACKTICK_STRINGS) return "`"
    return ""
  }

  function multi_line_end(s, i,   n, size) {
    n = length(s)
    size = length(in_string)
    for (; i <= n; i++) {
      if (substr(s, i, 1) == "\\") i++
      else if (substr(s, i, size) == in_string) return i + size
    }
    return 0
  }

  function scan_c(s,   n, i, c, quote, close_at, star_shape, star_line, doc_line, char_length, opener, in_text) {
    n = length(s)
    in_text = in_string != ""
    star_shape = !in_block && !in_text && trim(s) ~ /^\*([ \t\/]|$)/
    star_line = star_shape && prev_doc
    doc_line = !in_text && (in_block || star_line || trim(s) ~ /^\/\*/ || (star_shape && hunk_start))
    prev_doc = doc_line
    hunk_start = 0
    if (star_line) in_block = 1
    i = 1
    quote = ""
    while (i <= n) {
      if (in_block) {
        close_at = index(substr(s, i), "*/")
        if (close_at == 0) {
          note(i, n, substr(s, i))
          break
        }
        note(i, i + close_at, substr(s, i, close_at - 1))
        i += close_at + 1
        in_block = 0
        continue
      }
      if (in_string != "") {
        close_at = multi_line_end(s, i)
        if (close_at == 0) break
        in_string = ""
        i = close_at
        continue
      }
      c = substr(s, i, 1)
      if (quote != "") {
        if (c == "\\") i++
        else if (c == quote) quote = ""
        i++
        continue
      }
      if (substr(s, i, 2) == "//") {
        note(i, n, substr(s, i + 2))
        break
      }
      if (substr(s, i, 2) == "/*") {
        if (first == 0) first = i
        in_block = 1
        i += 2
        continue
      }
      opener = multi_line_opener(s, i)
      if (opener != "") {
        in_string = opener
        i += length(opener)
        continue
      }
      if (c == "\047" && ext !~ SINGLE_QUOTE_STRINGS) {
        char_length = char_literal_length(s, i)
        i += char_length ? char_length : 1
        continue
      }
      if (c == "\"" || c == "`" || (c == "\047" && closing_quote(s, i, c))) quote = c
      i++
    }
    if (star_line) in_block = 0
  }

  function scan_hash(s,   n, i, c, quote, before, close_at, opener) {
    n = length(s)
    quote = ""
    for (i = 1; i <= n; i++) {
      if (in_string != "") {
        close_at = multi_line_end(s, i)
        if (close_at == 0) return
        in_string = ""
        i = close_at - 1
        continue
      }
      c = substr(s, i, 1)
      if (quote != "") {
        if (c == "\\") i++
        else if (c == quote) quote = ""
        continue
      }
      opener = multi_line_opener(s, i)
      if (opener != "") {
        in_string = opener
        i += length(opener) - 1
        continue
      }
      if (c == "\"" || (c == "\047" && closing_quote(s, i, c) && opens_scalar(s, i))) {
        quote = c
        continue
      }
      before = i == 1 ? " " : substr(s, i - 1, 1)
      if (c == "#" && before ~ /[ \t]/) {
        note(i, n, substr(s, i + 1))
        return
      }
    }
  }

  function strip_markers(text) {
    text = trim(text)
    sub(/^[\/*#!]+/, "", text)
    return trim(text)
  }

  function starts_with(text, prefix) {
    return substr(text, 1, length(prefix)) == prefix
  }

  function is_directive(text,   lower, count, i) {
    lower = tolower(text)
    count = split("noqa|type: ignore|pylint:|eslint-disable|eslint-enable|prettier-ignore|@ts-ignore|@ts-expect-error|@ts-nocheck|shellcheck |swiftlint:|ktlint-disable|ktlint-enable|nolint|nosonar|istanbul ignore|rubocop:|fmt: off|fmt: on|-*- coding|frozen_string_literal|go:|+build", directives, "|")
    for (i = 1; i <= count; i++) if (starts_with(lower, directives[i])) return 1
    return 0
  }

  function has_todo(text) {
    return text ~ /(^|[^A-Za-z])(TODO|FIXME)([^A-Za-z]|$)/
  }

  function has_todo_issue(text,   after) {
    if (!match(text, /(^|[^A-Za-z])(TODO|FIXME)/)) return 0
    after = substr(text, RSTART + RLENGTH)
    return after ~ /^(\(|[ \t]*:?[ \t]*)(#[0-9]+|[A-Z][A-Z0-9]+-[0-9]+([^A-Za-z0-9]|$)|https?:\/\/)/
  }

  function is_skipped(text, number, raw) {
    if (text == "") return 1
    if (number == 1 && starts_with(trim(raw), "#!")) return 1
    if (tolower(text) ~ /^(spdx-license-identifier|copyright|licensed under|\(c\))/) return 1
    if (tolower(text) ~ /^pseudo([^a-z]|$)/) return 1
    if (has_todo(text) && has_todo_issue(text)) return 1
    return is_directive(text)
  }

  function hint(text) {
    if (has_todo(text)) return "TODO without an issue: open an issue and write TODO(#<n>), or delete it."
    if (text ~ /[;{}]$/ || text ~ /^[A-Za-z_$][A-Za-z0-9_$.]*\(.*\)$/ || text ~ /^(val |var |let |const |return |import |if \(|for \()/) {
      return "Commented-out code: delete it; git keeps the history."
    }
    return "Try in order: rename or extract so the code says it; a test that fails when the constraint breaks; the commit message. Keep only if comment-policy.md \"Được giữ\" allows it."
  }

  BEGIN {
    SINGLE_QUOTE_STRINGS = "^(js|jsx|mjs|cjs|ts|tsx|dart|php|groovy|gradle)$"
    TRIPLE_DOUBLE_STRINGS = "^(kt|kts|java|swift|scala|groovy|gradle|dart|py)$"
    TRIPLE_SINGLE_STRINGS = "^(groovy|gradle|dart|py)$"
    MULTI_LINE_BACKTICK_STRINGS = "^(js|jsx|mjs|cjs|ts|tsx)$"
  }

  $1 == "F" {
    ext = extension($2)
    kind = family($2, ext)
    in_block = prev_doc = 0
    in_string = ""
    hunk_start = 1
    next
  }

  $1 == "H" {
    in_block = prev_doc = 0
    in_string = ""
    hunk_start = 1
    next
  }

  ($1 == "+" || $1 == " ") && kind != "" {
    raw = $0
    sub(/^[^\t]*\t[^\t]*\t[^\t]*\t/, "", raw)
    first = last = 0
    body = ""
    if (kind == "c") scan_c(raw)
    else scan_hash(raw)
    if ($1 != "+" || first == 0) next
    text = strip_markers(body)
    if (is_skipped(text, $3 + 0, raw)) next
    hits++
    printf "%s:%s: %s\n  hint: %s\n", $2, $3, trim(substr(raw, first, last - first + 1)), hint(text)
  }

  END {
    if (hits) {
      printf "comment-check: %d added comment line(s)\n", hits
      exit 1
    }
    print "comment-check: no added comment lines"
  }
'
