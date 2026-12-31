#!/usr/bin/env bash
# Usage: run-commands.sh SECONDS COMMAND...   (SECONDS 0: no limit for the whole run)
# Runs the commands in order. Each gets its own process group, so what a command started ends with it, at the
# time limit and on a TERM signal; macOS has no `timeout` command.
# Prints `pid <n>` first, then `exit <code> | <seconds>s | <command>` after each command.
# Exits 0 when all are green, 1 when one is red, 2 when called wrong, 124 past the limit, 143 when stopped.

set -m

limit=${1:-}
case $limit in '' | *[!0-9]*) limit= ;; esac
if [ -z "$limit" ] || [ "$#" -lt 2 ]; then
  echo "usage: run-commands.sh SECONDS COMMAND..." >&2
  exit 2
fi
shift

job=
cmd=
result=0

end_job() {
  [ -n "$job" ] || return 0
  kill -TERM -- "-$job" 2>/dev/null || return 0
  sleep 2
  kill -KILL -- "-$job" 2>/dev/null
}

trap 'end_job; echo "stopped | $cmd"; exit 143' TERM INT HUP

echo "pid $$"
for cmd in "$@"; do
  start=$SECONDS
  bash -c "$cmd" </dev/null &
  job=$!
  while kill -0 "$job" 2>/dev/null; do
    if [ "$limit" -gt 0 ] && [ "$SECONDS" -ge "$limit" ]; then
      end_job
      echo "timed out | $((SECONDS - start))s | $cmd"
      exit 124
    fi
    sleep 0.2
  done
  wait "$job"
  code=$?
  end_job
  job=
  echo "exit $code | $((SECONDS - start))s | $cmd"
  [ "$code" -eq 0 ] || result=1
done
exit "$result"
