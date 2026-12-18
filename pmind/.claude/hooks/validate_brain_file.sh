#!/usr/bin/env bash
# PostToolUse and PreToolUse wrapper for validate_brain_file.py.
# Starts Python only when the payload names a file the script checks: after a write, a .md file under
# knowledge/ or decisions/, or anything under source/; before a write or a Bash call, a scoring file
# (the lock). Every other call costs one bash call. Passes the payload and the exit code through.
payload="$(cat)"
case "$payload" in
  *'"hook_event_name":"PreToolUse"'*|*'"hook_event_name": "PreToolUse"'*)
    case "$payload" in
      *evals*|*checks*|*hooks*|*selftest*|*baseline.py*|*scripts[/\\]tests*) ;;
      *) exit 0 ;;
    esac ;;
  *knowledge[/\\]*.md*|*decisions[/\\]*.md*|*source[/\\]*) ;;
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
