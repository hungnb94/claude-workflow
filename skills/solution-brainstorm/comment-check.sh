#!/bin/sh
# Usage: comment-check.sh BASE
# Lists every comment line added in BASE..HEAD of the current git repository,
# with a fix hint for each. Exits 1 when there is one, 0 when there is none,
# and 2 when it is called wrong.

fail() {
  echo "comment-check.sh: $1" >&2
  exit 2
}

[ "$#" -eq 1 ] && [ -n "$1" ] || fail 'usage: comment-check.sh BASE'
git rev-parse --git-dir >/dev/null 2>&1 || fail 'not inside a git repository'
base=$(git rev-parse --verify --quiet --end-of-options "$1^{commit}") || fail "BASE is not a commit: $1"
diff=$(git -c core.quotePath=false diff --no-color --no-ext-diff --no-textconv --unified=1000000 \
  --src-prefix=a/ --dst-prefix=b/ "$base" HEAD --) || fail "git diff $base HEAD failed"

dir=$(dirname "$0")
printf '%s\n' "$diff" | sh "$dir/comment-added-lines.sh" | sh "$dir/comment-classify.sh"
