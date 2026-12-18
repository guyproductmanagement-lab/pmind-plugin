#!/usr/bin/env bash
# Wrapper for deslop_auto.py (UserPromptSubmit: prompt, Stop: stop). Passes the payload through.
# No Python: exit 0, the hook is skipped and the rule in AGENTS.md § De-slop, the banlist still holds.
payload="$(cat)"
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
if command -v py >/dev/null 2>&1; then
  PY=(py -3)
elif command -v python3 >/dev/null 2>&1; then
  PY=(python3)
elif command -v python >/dev/null 2>&1; then
  PY=(python)
else
  exit 0
fi
printf '%s' "$payload" | "${PY[@]}" -I -S "$here/deslop_auto.py" "$1"
exit 0
