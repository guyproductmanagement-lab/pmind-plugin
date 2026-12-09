#!/bin/bash
# tab-status has no hooks module, so `claude plugin test` cannot run it. This drives
# hooks/tab-status.sh with a fake wmux on PATH and checks the label it sets.
#   bash core/mods/tab-status/tests/test-tab-status.sh   (exit 0 = all pass)
HERE=$(cd "$(dirname "$0")" && pwd)
SCRIPT="$HERE/../hooks/tab-status.sh"
T=$(mktemp -d 2>/dev/null || echo "${TMPDIR:-/tmp}/tabst.$$"); mkdir -p "$T/bin"
trap 'rm -rf "$T"' EXIT
cat > "$T/bin/wmux" <<'EOF'
#!/bin/sh
[ "$1" = set-status ] && printf '%s' "$2" > "$WMUX_TEST_OUT"
EOF
chmod +x "$T/bin/wmux"
export PATH="$T/bin:$PATH" WMUX_WORKSPACE_ID="test-$$" WMUX_TEST_OUT="$T/label" TMPDIR="$T"
unset CMUX_WORKSPACE_ID CLAUDE_CODE_ENTRYPOINT
fail=0

# One assistant line per text; the text may carry non-ASCII (em dash, Greek) to catch cp1252 decoding.
transcript() {
  : > "$T/t.jsonl"
  echo '{"type":"user","message":{"content":"hi"}}' >> "$T/t.jsonl"
  for text in "$@"; do
    printf '{"type":"assistant","message":{"content":[{"type":"text","text":"%s"}]}}\n' "$text" >> "$T/t.jsonl"
  done
}

run() { # expected-label state
  rm -f "$T/label" "$T"/tab-status-*
  # Claude Code hands a native path; a Windows Python cannot open Git Bash's /tmp form.
  tp="$T/t.jsonl"; command -v cygpath >/dev/null 2>&1 && tp=$(cygpath -m "$tp")
  printf '{"transcript_path":"%s"}' "$tp" | bash "$SCRIPT" "$2"
  sleep 1   # the wmux call runs in the background
  got=$(cat "$T/label" 2>/dev/null)
  if [ "$got" = "$1" ]; then echo "ok: $3"; else echo "FAIL: $3 (want '$1', got '$got')"; fail=1; fi
}

transcript "Done — the deck is in drafts. Γειά σου" "Want me to push it, A or B?"
run "● INPUT REQUIRED" stop "last reply asks, transcript has non-ASCII text"

transcript "Should I?" "Pushed — all done."
run " " stop "last reply asks nothing"

# The reply is read from the end: a later assistant line with only a tool call, and 300 KB of tool
# output after it, still leave the last text reply as the one that counts.
transcript "Pushed." "Which deck, A or B?"
echo '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{}}]}}' >> "$T/t.jsonl"
big=$(printf '%300000s' '' | tr ' ' x)
printf '{"type":"user","message":{"content":[{"type":"tool_result","content":"%s"}]}}
' "$big" >> "$T/t.jsonl"
run "● INPUT REQUIRED" stop "last text reply asks, past a tool call and 300 KB of output"

run "▶ RUNNING" working "working label"
run "■ NEEDS YOUR OK" blocked "blocked label"

# unblock (PostToolUse): a red tab goes back to RUNNING; any other tab is left alone.
unblock() { # expected-label prior-state
  rm -f "$T/label"; echo "$2" > "$T/tab-status-$WMUX_WORKSPACE_ID"
  echo "{}" | bash "$SCRIPT" unblock; sleep 1
  got=$(cat "$T/label" 2>/dev/null)
  if [ "$got" = "$1" ]; then echo "ok: unblock after $2"; else echo "FAIL: unblock after $2 (want '$1', got '$got')"; fail=1; fi
}
unblock "▶ RUNNING" blocked
unblock "" working
unblock "" input
unblock "" done

exit $fail
