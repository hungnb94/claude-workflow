#!/bin/sh
# Usage: git diff | comment-added-lines.sh
# Prints one tab-separated record per line: "F<TAB>path" at each file,
# "H<TAB>path" at each hunk, then "+" for added and " " for context lines as
# "<tag><TAB>path<TAB>new line number<TAB>text". Deleted files give nothing.

exec awk '
  function unquote(name) {
    if (name !~ /^".*"$/) return name
    name = substr(name, 2, length(name) - 2)
    gsub(/\\"/, "\"", name)
    gsub(/\\\\/, "\\", name)
    return name
  }

  function new_path(header,   name) {
    name = substr(header, 5)
    sub(/\t$/, "", name)
    if (name == "/dev/null") return ""
    name = unquote(name)
    sub(/^b\//, "", name)
    return name
  }

  function start_hunk(header,   fields, parts, count) {
    split(header, fields, " ")
    count = split(substr(fields[2], 2), parts, ",")
    old_left = (count > 1 ? parts[2] : 1) + 0
    count = split(substr(fields[3], 2), parts, ",")
    line = parts[1] + 0
    new_left = (count > 1 ? parts[2] : 1) + 0
  }

  old_left > 0 || new_left > 0 {
    tag = substr($0, 1, 1)
    if (tag == "\\") next
    if (tag == "-") {
      old_left--
      next
    }
    if (tag == "+" || tag == " " || $0 == "") {
      if (path != "") printf "%s\t%s\t%d\t%s\n", (tag == "+" ? "+" : " "), path, line, substr($0, 2)
      line++
      new_left--
      if (tag != "+") old_left--
      next
    }
    old_left = new_left = 0
  }

  /^diff --git / {
    path = ""
    next
  }

  /^\+\+\+ / {
    path = new_path($0)
    if (path != "") printf "F\t%s\n", path
    next
  }

  /^@@ -[0-9]/ {
    start_hunk($0)
    if (path != "") printf "H\t%s\n", path
  }
'
