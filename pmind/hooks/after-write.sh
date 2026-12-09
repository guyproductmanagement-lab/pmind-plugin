#!/usr/bin/env bash
# pmind plugin, PostToolUse: the brain's own source check on writes under knowledge/ and decisions/.
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
check="$dir/.claude/hooks/validate_brain_file.sh"
[ -f "$check" ] || exit 0
exec bash "$check"
