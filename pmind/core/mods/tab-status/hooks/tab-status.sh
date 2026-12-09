#!/bin/bash
# tab-status mod. Colors this cmux tab (Mac) or labels this wmux tab (Windows) by Claude's state, with a white label under the title.
# Working is set when the owner sends a prompt. PostToolUse (unblock) only acts on a red tab: after an
# approved permission prompt it sets working again, so the tab does not stay red until the stop.
#   working -> green  "▶ RUNNING"
#   blocked -> red    "■ NEEDS YOUR OK"   (permission prompt)
#   stop    -> orange "● INPUT REQUIRED" if Claude's last reply ends with a question,
#              otherwise black with no label (done)
input=$(cat)
# A Python, picked without starting one (each start costs about 60 ms on Windows). On Windows
# python3 and python are often the Microsoft Store stubs under WindowsApps, which print "Python
# was not found" and exit 9009, so py -3 (the Windows launcher) comes first and a WindowsApps
# hit is skipped. A Python that fails prints nothing, and the stop reads as done.
pick_py() {   # sets PY; called without $( ), which would cost a fork
  PY=
  case "${OSTYPE:-}${OS:-}" in   # bash's own variables: no uname process
    *msys*|*cygwin*|*win*|*Windows*) command -v py >/dev/null 2>&1 && { PY="py -3"; return; } ;;
  esac
  for c in python3 python; do
    p=$(command -v "$c" 2>/dev/null) || continue
    case "$p" in *WindowsApps*) continue ;; esac
    PY=$c; return
  done
}
# cmux (Mac) sets CMUX_WORKSPACE_ID; wmux (Windows) sets WMUX_WORKSPACE_ID.
# wmux has no command to colour a tab, so on Windows only the label is set (wmux set-status).
if [ -n "$CMUX_WORKSPACE_ID" ]; then HOST=cmux; TAB=$CMUX_WORKSPACE_ID
elif [ -n "$WMUX_WORKSPACE_ID" ] && command -v wmux >/dev/null 2>&1; then HOST=wmux; TAB=$WMUX_WORKSPACE_ID
else exit 0; fi
[ "${CLAUDE_CODE_ENTRYPOINT:-cli}" = "cli" ] || exit 0   # skip headless claude -p runs
st="$1"
# PostToolUse: the approved tool ran, so a red tab goes back to RUNNING. Any other state exits at once,
# so this costs one state-file read per tool call.
if [ "$st" = unblock ]; then
  [ "$(cat "${TMPDIR:-/tmp}/tab-status-$TAB" 2>/dev/null)" = blocked ] || exit 0
  st=working
fi
if [ "$st" = stop ]; then
  pick_py
  # Reads the transcript from its end, as UTF-8 bytes (Windows' default cp1252 decode failed on any
  # em dash or emoji): the last 256 KB, line by line backward, stopping at the first assistant line
  # with text; only when that window holds none (long tool output) the last 2 MB. Only lines that
  # say "assistant" are parsed as JSON.
  [ -n "$PY" ] && st=$(printf '%s' "$input" | $PY -I -S -c '
import json,sys,os
def last_text(f,size):
    f.seek(0,os.SEEK_END); n=f.tell(); f.seek(max(0,n-size))
    for line in reversed(f.read().split(b"\n")):
        if b"\"assistant\"" not in line: continue
        try: e=json.loads(line.decode("utf-8","replace"))
        except Exception: continue
        if e.get("type")!="assistant": continue
        c=e.get("message",{}).get("content")
        if isinstance(c,list):
            t="".join(b.get("text","") for b in c if isinstance(b,dict) and b.get("type")=="text").strip()
            if t: return t
    return None
try:
    p=json.load(sys.stdin).get("transcript_path","")
    with open(p,"rb") as f:
        last=last_text(f,262144)
        if last is None: last=last_text(f,2000000) or ""
    print("input" if "?" in last[-400:] else "done")
except Exception:
    print("done")')
  # No Python at all, or it printed nothing: done, so the cmux case below still clears the tab.
  case "$st" in input|done) ;; *) st=done ;; esac
fi
C="${CMUX_BUNDLED_CLI_PATH:-/Applications/cmux.app/Contents/Resources/bin/cmux}"
state="${TMPDIR:-/tmp}/tab-status-$TAB"
[ "$(cat "$state" 2>/dev/null)" = "$st" ] && exit 0
echo "$st" > "$state"
if [ "$HOST" = wmux ]; then
  case "$st" in
    working) label="▶ RUNNING" ;; blocked) label="■ NEEDS YOUR OK" ;; input) label="● INPUT REQUIRED" ;; *) label=" " ;;
  esac
  wmux set-status "$label" >/dev/null 2>&1 &
  exit 0
fi
W=(--workspace "$CMUX_WORKSPACE_ID")
case "$st" in
  working) ( "$C" workspace-action --action set-color --color "#22C55E" "${W[@]}"; "$C" workspace-action --action set-description --description "▶ RUNNING" "${W[@]}" ) ;;
  blocked) ( "$C" workspace-action --action set-color --color "#E53935" "${W[@]}"; "$C" workspace-action --action set-description --description "■ NEEDS YOUR OK" "${W[@]}" ) ;;
  input)   ( "$C" workspace-action --action set-color --color "#EE8F1A" "${W[@]}"; "$C" workspace-action --action set-description --description "● INPUT REQUIRED" "${W[@]}" ) ;;
  done)    ( "$C" workspace-action --action clear-color "${W[@]}"; "$C" workspace-action --action clear-description "${W[@]}" ) ;;
esac >/dev/null 2>&1 &
exit 0
