#!/bin/bash
# Claude Code status line: https://code.claude.com/docs/en/statusline
# Line 1: model, effort, project, git branch (+staged ~modified), worktree, session name
# Line 2: context window bar, tokens, cost, duration, lines added/removed
# Line 3: 5h and 7d rate limits with reset time, prompt cache

input=$(cat)

eval "$(echo "$input" | jq -r '
  @sh "MODEL=\(.model.display_name // "?")",
  @sh "EFFORT=\(.effort.level // "")",
  @sh "FAST=\(.fast_mode // false)",
  @sh "PROJECT_DIR=\(.workspace.project_dir // .workspace.current_dir // .cwd // "")",
  @sh "WT=\(.worktree.name // .workspace.git_worktree // "")",
  @sh "SESSION=\(.session_name // "")",
  @sh "SID=\(.session_id // "default")",
  @sh "PCT=\(.context_window.used_percentage // 0 | floor)",
  @sh "IN_TOK=\(.context_window.total_input_tokens // 0)",
  @sh "CTX_SIZE=\(.context_window.context_window_size // 200000)",
  @sh "COST=\(.cost.total_cost_usd // 0)",
  @sh "DUR_MS=\(.cost.total_duration_ms // 0 | floor)",
  @sh "ADDED=\(.cost.total_lines_added // 0)",
  @sh "REMOVED=\(.cost.total_lines_removed // 0)",
  @sh "H5_PCT=\(.rate_limits.five_hour.used_percentage // "" | if . == "" then . else floor end)",
  @sh "H5_RESET=\(.rate_limits.five_hour.resets_at // "")",
  @sh "D7_PCT=\(.rate_limits.seven_day.used_percentage // "" | if . == "" then . else floor end)",
  @sh "D7_RESET=\(.rate_limits.seven_day.resets_at // "")",
  @sh "CACHE_WARM=\(.prompt_cache.warm // "")",
  @sh "CACHE_HIT=\(.prompt_cache.hit_ratio // "" | if . == "" then . else (. * 100 | floor) end)"
')"

RESET=$'\033[0m'; DIM=$'\033[2m'; BOLD=$'\033[1m'
RED=$'\033[31m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'
BLUE=$'\033[34m'; MAGENTA=$'\033[35m'; CYAN=$'\033[36m'
SEP="${DIM} │ ${RESET}"

level_color() {
  if [ "$1" -ge 80 ]; then echo "$RED"; elif [ "$1" -ge 50 ]; then echo "$YELLOW"; else echo "$GREEN"; fi
}

human_tokens() {
  awk -v n="$1" 'BEGIN { if (n >= 1000000) printf "%.1fM", n/1000000; else if (n >= 1000) printf "%.0fk", n/1000; else printf "%d", n }'
}

human_duration() {
  local s=$1
  [ "$s" -lt 0 ] && s=0
  local d=$((s / 86400)) h=$(((s % 86400) / 3600)) m=$(((s % 3600) / 60))
  if [ "$d" -gt 0 ]; then echo "${d}d${h}h"
  elif [ "$h" -gt 0 ]; then echo "${h}h${m}m"
  else echo "${m}m"; fi
}

# The project folder comes from workspace.project_dir, not current_dir:
# current_dir follows every `cd` of the Bash tool, so it can name a subfolder of the project.
project_label() {
  local dir="${1%/}"
  if [ -z "$dir" ]; then echo "?"; else echo "${dir##*/}"; fi
}

# tr works on bytes in a non-UTF-8 locale and would emit only the first byte of a multibyte glyph
repeat() {
  local out="" i
  for ((i = 0; i < $2; i++)); do out+="$1"; done
  printf '%s' "$out"
}

mtime() {
  stat -f %m "$1" 2>/dev/null || stat -c %Y "$1" 2>/dev/null || echo 0
}

format_epoch() {
  date -r "$1" "$2" 2>/dev/null || date -d "@$1" "$2" 2>/dev/null
}

MODEL_STR="${BOLD}${CYAN}${MODEL}${RESET}"
[ -n "$EFFORT" ] && MODEL_STR+="${DIM}·${EFFORT}${RESET}"
[ "$FAST" = "true" ] && MODEL_STR+=" ${YELLOW}⚡${RESET}"

LINE1="${MODEL_STR}${SEP}${BLUE}📁 $(project_label "$PROJECT_DIR")${RESET}"

if [ -n "$PROJECT_DIR" ] && git -C "$PROJECT_DIR" rev-parse --git-dir >/dev/null 2>&1; then
  BRANCH=$(git -C "$PROJECT_DIR" branch --show-current 2>/dev/null)
  [ -z "$BRANCH" ] && BRANCH="($(git -C "$PROJECT_DIR" rev-parse --short HEAD 2>/dev/null))"

  # git status is slow on large repos, so cache it for 5 seconds per session
  CACHE_FILE="${TMPDIR:-/tmp}/claude-statusline-git-${SID}"
  NOW=$(date +%s)
  if [ ! -f "$CACHE_FILE" ] || [ $((NOW - $(mtime "$CACHE_FILE"))) -gt 5 ]; then
    STATUS=$(git -C "$PROJECT_DIR" --no-optional-locks status --porcelain 2>/dev/null)
    STAGED=$(printf '%s\n' "$STATUS" | grep -c '^[MADRC]')
    MODIFIED=$(printf '%s\n' "$STATUS" | grep -c '^.[MD]')
    UNTRACKED=$(printf '%s\n' "$STATUS" | grep -c '^??')
    AHEAD_BEHIND=$(git -C "$PROJECT_DIR" rev-list --left-right --count '@{upstream}...HEAD' 2>/dev/null)
    echo "$STAGED $MODIFIED $UNTRACKED ${AHEAD_BEHIND:-}" > "$CACHE_FILE"
  fi
  read -r STAGED MODIFIED UNTRACKED BEHIND AHEAD < "$CACHE_FILE"

  GIT_STR="${MAGENTA}🌿 ${BRANCH}${RESET}"
  [ "${STAGED:-0}" -gt 0 ] && GIT_STR+=" ${GREEN}+${STAGED}${RESET}"
  [ "${MODIFIED:-0}" -gt 0 ] && GIT_STR+=" ${YELLOW}~${MODIFIED}${RESET}"
  [ "${UNTRACKED:-0}" -gt 0 ] && GIT_STR+=" ${DIM}?${UNTRACKED}${RESET}"
  [ "${AHEAD:-0}" -gt 0 ] && GIT_STR+=" ${CYAN}↑${AHEAD}${RESET}"
  [ "${BEHIND:-0}" -gt 0 ] && GIT_STR+=" ${RED}↓${BEHIND}${RESET}"
  LINE1+="${SEP}${GIT_STR}"
fi

[ -n "$WT" ] && LINE1+="${SEP}${DIM}🌳 ${WT}${RESET}"
[ -n "$SESSION" ] && LINE1+="${SEP}${DIM}💬 ${SESSION}${RESET}"

BAR_WIDTH=15
FILLED=$((PCT * BAR_WIDTH / 100))
[ "$FILLED" -gt "$BAR_WIDTH" ] && FILLED=$BAR_WIDTH
EMPTY=$((BAR_WIDTH - FILLED))
BAR="$(repeat '█' "$FILLED")$(repeat '░' "$EMPTY")"
CTX_COLOR=$(level_color "$PCT")

LINE2="🧠 ${CTX_COLOR}${BAR} ${PCT}%${RESET} ${DIM}($(human_tokens "$IN_TOK")/$(human_tokens "$CTX_SIZE"))${RESET}"
LINE2+="${SEP}${YELLOW}💰 \$$(printf '%.2f' "$COST")${RESET}"
LINE2+="${SEP}⏱  $(human_duration $((DUR_MS / 1000)))"
LINE2+="${SEP}${GREEN}+${ADDED}${RESET} ${RED}-${REMOVED}${RESET}"

NOW=$(date +%s)
LIMIT_PARTS=()
if [ -n "$H5_PCT" ]; then
  S="5h $(level_color "$H5_PCT")${H5_PCT}%${RESET}"
  [ -n "$H5_RESET" ] && S+=" ${DIM}↻ $(human_duration $((H5_RESET - NOW))) ($(format_epoch "$H5_RESET" +%H:%M))${RESET}"
  LIMIT_PARTS+=("$S")
fi
if [ -n "$D7_PCT" ]; then
  S="7d $(level_color "$D7_PCT")${D7_PCT}%${RESET}"
  [ -n "$D7_RESET" ] && S+=" ${DIM}↻ $(human_duration $((D7_RESET - NOW))) ($(format_epoch "$D7_RESET" '+%a %d/%m %H:%M'))${RESET}"
  LIMIT_PARTS+=("$S")
fi
if [ -n "$CACHE_WARM" ]; then
  if [ "$CACHE_WARM" = "true" ]; then S="${GREEN}cache warm${RESET}"; else S="${DIM}cache cold${RESET}"; fi
  [ -n "$CACHE_HIT" ] && S+=" ${DIM}hit ${CACHE_HIT}%${RESET}"
  LIMIT_PARTS+=("$S")
fi

echo "$LINE1"
echo "$LINE2"
if [ ${#LIMIT_PARTS[@]} -gt 0 ]; then
  LINE3="⏳ ${LIMIT_PARTS[0]}"
  for p in "${LIMIT_PARTS[@]:1}"; do LINE3+="${SEP}${p}"; done
  echo "$LINE3"
fi
