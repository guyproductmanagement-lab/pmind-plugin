#!/usr/bin/env bash
# PostToolUse wrapper for sessions opened outside the brain (the home folder settings,
# ~/.claude/settings.json). Runs the provenance hook only when the payload names a .md
# file under this brain's knowledge/ or decisions/; every other write exits 0.
# Inside the brain the project settings already run validate_brain_file.sh, so a session
# whose project folder is this brain skips here to avoid a double run.
# Wire it with: bash "<brain>/.claude/hooks/validate_brain_file_home.sh"
payload="$(cat)"
# Lowercase, forward slashes, no drive prefix: "C:\x", "C:/x" and "/c/x" all become "/x".
norm() {
  local s="${1//\\//}"
  while [[ $s == *//* ]]; do s="${s//\/\//\/}"; done
  s="${s,,}"
  case "$s" in
    [a-z]:/*) s="${s:2}" ;;
    /[a-z]/*) s="${s:2}" ;;
  esac
  printf '%s' "$s"
}
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"
brain="${here%/*}"; brain="${brain%/*}"
nbrain="$(norm "$brain")"
[ -n "$nbrain" ] || exit 0
if [ -n "$CLAUDE_PROJECT_DIR" ] && [ "$(norm "$CLAUDE_PROJECT_DIR")" = "$nbrain" ]; then
  exit 0
fi
np="$(norm "$payload")"
case "$np" in
  *"$nbrain/knowledge/"*.md*|*"$nbrain/decisions/"*.md*) ;;
  *) exit 0 ;;
esac
printf '%s' "$payload" | bash "$here/validate_brain_file.sh"
exit $?
