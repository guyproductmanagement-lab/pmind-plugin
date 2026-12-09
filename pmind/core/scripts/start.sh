#!/usr/bin/env bash
# Start a PM Brain: runs core/scripts/start.py with the first Python 3 it finds.
#   bash core/scripts/start.sh [--dry-run] [--answers FILE] [--root DIR] [--overwrite] [--no-intro]
# Mac, Linux and Git Bash on Windows.

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONIOENCODING=utf-8

# The Windows launcher first: python3 there is often a stub that opens the store.
if command -v py >/dev/null 2>&1 && py -3 -c "" >/dev/null 2>&1; then
  exec py -3 "$HERE/start.py" "$@"
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sys; sys.exit(sys.version_info[0] != 3)" >/dev/null 2>&1; then
  exec python3 "$HERE/start.py" "$@"
elif command -v python >/dev/null 2>&1 && python -c "import sys; sys.exit(sys.version_info[0] != 3)" >/dev/null 2>&1; then
  exec python "$HERE/start.py" "$@"
fi
echo "start: no Python 3 found. Install it from python.org, then run this again." >&2
exit 1
