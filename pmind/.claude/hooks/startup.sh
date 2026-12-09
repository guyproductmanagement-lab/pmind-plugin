#!/usr/bin/env bash
# SessionStart wrapper for core/scripts/startup.py: runs it with the first working Python 3.9+.
# Python is optional. With none, it prints what to read and exits 0, so the brain still loads.
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
script="$here/../../core/scripts/startup.py"
# Windows launcher first: python3 there is often a store stub that runs nothing.
for cand in "py -3" python3 python; do
  set -- $cand
  command -v "$1" >/dev/null 2>&1 || continue
  "$@" -c "import sys; sys.exit(sys.version_info < (3, 9))" </dev/null >/dev/null 2>&1 || continue
  exec "$@" "$script"
done
echo "PM Brain startup: no Python 3.9+ found, so the pull, the new-version check and the reads due today were skipped. Read AGENTS.md and INDEX.md (and personal/PERSONAL.md) before the first reply, then give a short orientation from INDEX.md. Python is optional; installing it turns these checks on."
exit 0
