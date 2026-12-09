#!/usr/bin/env bash
# PostToolUse wrapper for validate_brain_file.py.
# Starts Python only when the payload names a .md file under knowledge/ or decisions/,
# so every other write costs one bash call. Passes the payload and the exit code through.
payload="$(cat)"
case "$payload" in
  *knowledge[/\\]*.md*|*decisions[/\\]*.md*) ;;
  *) exit 0 ;;
esac
# The folder of this script without a subshell (each costs a fork, slow in Git Bash).
# A Windows path ("C:\x\hooks\validate_brain_file.sh") has backslashes: turn them into slashes first.
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
# Windows launcher first: python3 there is often a store stub that runs nothing.
if command -v py >/dev/null 2>&1; then
  PY=(py -3)
elif command -v python3 >/dev/null 2>&1; then
  PY=(python3)
elif command -v python >/dev/null 2>&1; then
  PY=(python)
else
  exit 0
fi
# -S: no site module; the validator uses the standard library only
printf '%s' "$payload" | "${PY[@]}" -I -S "$here/validate_brain_file.py"
exit $?
