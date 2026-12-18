#!/usr/bin/env python3
"""Keep only the answer lines that cite a source; "Not in the sources." when none is left.

  py -3 core/scripts/answer_check.py <answer.md> [--brain <root>] [--write]   (python3 on Mac and Linux)

For a lookup answer (core/rules/sources-and-homes.md § Lookup asks). Each bullet, and each sentence of a plain
paragraph, is kept only when it cites at least one source that holds up:
  - a relative markdown link to a file that exists (resolved from the answer file, then the brain root)
  - a backticked brain path with a folder and an extension that exists, optionally with "§ Section"
  - a tag that names an outside source: [src: said|relayed|measured, ...], [src: code, ...],
    [src: local:...]
[src: hunch], [src: chat only] and [src: known pattern] are not sources for a lookup. A link whose
target does not exist is struck from the line; a line left with no source is dropped. A heading
with nothing kept under it goes too. When nothing is kept, the answer is "Not in the sources."

Prints the kept answer on stdout and one line per drop on stderr; --write puts the kept answer
back into the file. Exit 0 when something is kept, 1 when the answer is "Not in the sources.",
2 on a usage error. A run that drops lines logs one fire line per drop reason (check answer-check,
answer warn); "Not in the sources." logs one block line (core/scripts/checks/lib.py § Fire log,
the brain.config.json found from the answer file, then --brain). Python 3, standard library only.
"""
import re, sys
from pathlib import Path

NOT_IN = "Not in the sources."
LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
TICK_RE = re.compile(r"`([^`\s]+/[^`\s]+\.[A-Za-z0-9]+)`")
TAG_RES = (
    re.compile(r"\[src:\s*(?:said|relayed|measured)\s*,\s*[^,\]]+,\s*\d{4}-\d{2}-\d{2}\s*\]", re.I),
    re.compile(r"\[src:\s*code\s*,\s*[^\s,\]]+:\d+[^\]]*\]", re.I),
    re.compile(r"\[src:\s*local:[A-Za-z0-9_-]+/[^\]\s]+\s*\]", re.I),
)
BULLET_RE = re.compile(r"^(\s*)(?:[-*+]|\d+\.)\s+")
HEADING_RE = re.compile(r"^#{1,6}\s")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(\[`])")


def resolves(target, base, root):
    if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
        return False
    path = target.split("#", 1)[0]
    return bool(path) and ((base / path).exists() or (root / path).exists())


def judge(unit, base, root):
    """(kept text or None, reason)."""
    broken = []

    def strike(m):
        if resolves(m.group(2), base, root):
            return m.group(0)
        broken.append(m.group(2))
        return m.group(1)

    text = LINK_RE.sub(strike, unit)
    cites = len(LINK_RE.findall(text))
    cites += sum(1 for t in TICK_RE.findall(text) if (root / t).exists() or (base / t).exists())
    cites += sum(1 for rx in TAG_RES if rx.search(text))
    if cites:
        return text, ""
    return None, f"broken link {broken[0]}" if broken else "no source"


def check(text, base, root):
    """(kept lines, drops)."""
    kept, drops = [], []
    for line in text.splitlines():
        if not line.strip() or HEADING_RE.match(line):
            kept.append(line)
            continue
        units = [line] if BULLET_RE.match(line) else SENTENCE_RE.split(line)
        parts = []
        for u in units:
            k, why = judge(u, base, root)
            if k is None:
                drops.append(f"dropped ({why}): {u.strip()[:80]}")
            else:
                parts.append(k)
        if parts:
            kept.append(" ".join(parts))
    # a heading with nothing kept under it goes too
    out = []
    for i, line in enumerate(kept):
        if HEADING_RE.match(line):
            level = len(line) - len(line.lstrip("#"))
            rest = kept[i + 1:]
            body = []
            for nxt in rest:
                if HEADING_RE.match(nxt) and len(nxt) - len(nxt.lstrip("#")) <= level:
                    break
                body.append(nxt)
            if not any(b.strip() and not HEADING_RE.match(b) for b in body):
                continue
        out.append(line)
    if not any(l.strip() and not HEADING_RE.match(l) for l in out):
        return [NOT_IN], drops
    while out and not out[-1].strip():
        out.pop()
    return out, drops


def log_fires(starts, kept, drops, name):
    """The fire lines for one run (lib.fire_lines). Never raises, prints nothing."""
    if kept == [NOT_IN]:
        fires = [("answer-check", "block", f"not in the sources: {name}")]
    else:
        kinds = {}
        for d in drops:
            m = re.match(r"dropped \((broken link|no source)", d)
            k = m.group(1) if m else "dropped"
            kinds[k] = kinds.get(k, 0) + 1
        fires = [("answer-check", "warn", f"{k} x{n}: {name}") for k, n in kinds.items()]
    if not fires:
        return
    try:
        checks = str(Path(__file__).resolve().parent / "checks")
        if checks not in sys.path:
            sys.path.insert(1, checks)
        import lib
        lib.fire_lines(starts, "answer_check", fires)
    except Exception:  # noqa: BLE001  a failed log changes no answer
        pass


def main(argv):
    args = list(argv)
    write = "--write" in args
    if write:
        args.remove("--write")
    root = Path.cwd()
    if "--brain" in args:
        i = args.index("--brain")
        if i + 1 >= len(args):
            print(__doc__, file=sys.stderr)
            return 2
        root = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1 or not Path(args[0]).is_file():
        print(__doc__, file=sys.stderr)
        return 2
    f = Path(args[0]).resolve()
    kept, drops = check(f.read_text(encoding="utf-8-sig"), f.parent, root.resolve())
    for d in drops:
        print(d, file=sys.stderr)
    log_fires([f, root], kept, drops, f.name)
    result = "\n".join(kept) + "\n"
    if write:
        f.write_text(result, encoding="utf-8")
    sys.stdout.write(result)
    return 1 if kept == [NOT_IN] else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    raise SystemExit(main(sys.argv[1:]))
