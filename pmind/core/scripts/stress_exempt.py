#!/usr/bin/env python3
"""Lines of an artifact that no stress hole may land on (core/skills/stress/SKILL.md step 5).

Usage:
  stress_exempt.py <artifact> [<source> ...]

Prints one line per exempt artifact line: `<line no> | <why> | <text>`. Two kinds:
  open-questions  the line sits under a heading named Open questions (any case, any level):
                  that section holds open questions by design
  matches-source  the line says word for word what a line of a source says (case, punctuation,
                  markdown emphasis and list markers aside): the reader or fact agent may want
                  more detail there, but the line is true to its source
Step 5 drops every hole whose quoted line is one of these, and lists the drops in the report.
A line of 3 words or fewer never counts as a source match (a bare heading or label).

Exit 0 always on a readable input; 3 on a usage or read error.
"""
from __future__ import annotations

import pathlib
import re
import sys

HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
OPEN_Q = re.compile(r"^open\s+questions?\b", re.I)
MIN_WORDS = 4


def norm(line: str) -> str:
    """Words only, lower case: list markers, emphasis, punctuation and table pipes fold away."""
    line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line)
    return " ".join(re.findall(r"[\w%$.:/-]+", line.lower())).strip(" .:")


def open_question_lines(lines):
    out, level = set(), None
    for no, line in enumerate(lines, 1):
        h = HEADING.match(line)
        if h:
            depth = len(h.group(1))
            title = re.sub(r"[*_`]", "", h.group(2)).strip()
            if OPEN_Q.match(title):
                level = depth
                continue
            if level is not None and depth <= level:
                level = None
            continue
        if level is not None and line.strip():
            out.add(no)
    return out


def source_lines(texts):
    """Normalised source lines, plus each table cell, so a row's Detail cell matches a prose line."""
    keys = set()
    for text in texts:
        for line in text.splitlines():
            parts = [line] + (line.strip().strip("|").split("|") if "|" in line else [])
            for part in parts:
                k = norm(part)
                if len(k.split()) >= MIN_WORDS:
                    keys.add(k)
    return keys


def exempt(artifact: str, sources=()):
    """[(line_no, why, text)] for every line no hole may land on."""
    lines = artifact.splitlines()
    oq = open_question_lines(lines)
    keys = source_lines(sources)
    out = []
    for no, line in enumerate(lines, 1):
        if no in oq:
            out.append((no, "open-questions", line.strip()))
            continue
        k = norm(line)
        if len(k.split()) >= MIN_WORDS and k in keys:
            out.append((no, "matches-source", line.strip()))
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 3
    try:
        art = pathlib.Path(argv[0]).read_text("utf-8", "replace")
        srcs = [pathlib.Path(p).read_text("utf-8", "replace") for p in argv[1:]]
    except OSError as e:
        print(f"stress_exempt: {e}", file=sys.stderr)
        return 3
    rows = exempt(art, srcs)
    if not rows:
        print("No exempt lines.")
    for no, why, text in rows:
        print(f"{no} | {why} | {text[:160]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
