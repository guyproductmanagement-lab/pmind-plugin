#!/usr/bin/env python3
"""Added-fact check for a de-slop rewrite: flag every fact in the rewrite that no source holds.

deslop_verify.py checks one direction: facts may not LEAVE the text. This checks the other one.
A rewrite that "tightens" by swapping a vague line for a confident number, name or date has
invented a fact, and the verifier lets it through because new text is allowed. The fix:
compare the original and the rewrite for added claims, and let a fresh model judge while you rewrite.
This is the mechanical half of that comparison.

Usage:
  deslop_facts.py <rewrite> <source> [<source>...] [--names "A,B"]

  rewrite   the SEND version
  source    the original draft, plus every file the draft cites. A directory reads every .md and
            .txt under it. A source that is not on disk (a Slack post, a Linear ticket) is saved
            to a scratch file first and passed like any other.

WHAT IT PULLS OUT OF THE REWRITE
  ticket   ticket ids: ABC-866, SYNC-412
  url      links
  quote    any "double-quoted" or curly-quoted string
  date     2026-10-29, 2026/10, 10/29/2026, Oct 29, 29 October 2026, October 2026, Q4 2026
  percent  43.8%, 12 percent
  number   every number, shown with its unit: 1,200 customers, $1.2M, 5x
  name     capitalised multi-word names (Marlo Quint), a capitalised word mid-sentence (Kestrin,
           Acme), and at a sentence start any name known from knowledge/org/team.md or --names

HOW IT MATCHES (liberal on the source side, so a flag means something)
  numbers  commas dropped and values compared, so 1,200 = 1200 = 1.2k; a percent passes when
           its number is in a source
  dates    compared by their digits: 2026-10-29 = 2026/10/29 = October 29, 2026. A rewrite date
           may drop a field the source has, never add one (except the year)
  rest     case ignored, whitespace collapsed, markdown emphasis and curly quotes folded

Output names each new item with its line and the line's text. Exit 0 clean, 1 something is new,
3 usage error.

Every flag is then fixed in the rewrite, or traced to a source and that source added to the
command line, or the unknown becomes [NEED SPECIFIC: what is missing]. Rerun until exit 0.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from decimal import Decimal, InvalidOperation

BRAIN = pathlib.Path(__file__).resolve().parents[2]
TEAM = BRAIN / "knowledge" / "org" / "team.md"

MONTHS = {m: i for i, ms in enumerate([
    ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",),
    ("jun", "june"), ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"),
    ("oct", "october"), ("nov", "november"), ("dec", "december")], 1) for m in ms}
_MON = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|" \
       r"Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
_ORD = r"(?:st|nd|rd|th)?"

URL = re.compile(r"https?://[^\s)\]\"'<>`]+")
QUOTE = re.compile(r'"([^"\n]{2,}?)"|“([^”\n]{2,}?)”')
TICKET = re.compile(r"\b[A-Z]{2,5}-[0-9]{1,6}\b")
QUARTER = re.compile(r"\b(?:Q[1-4](?:\s?(?:FY)?'?\d{2,4})?|(?:FY|H[12])\s?'?\d{2,4})\b")
D_ISO = re.compile(r"\b(\d{4})[-/.](\d{1,2})(?:[-/.](\d{1,2}))?\b")
D_SLASH = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
D_MON_DAY = re.compile(rf"\b({_MON})[ \t]+(\d{{1,2}}){_ORD}(?:,?[ \t]+(\d{{4}}))?\b(?!\s*%)", re.I)
D_DAY_MON = re.compile(rf"\b(\d{{1,2}}){_ORD}[ \t]+({_MON})(?:,?[ \t]+(\d{{4}}))?\b", re.I)
D_MON_YEAR = re.compile(rf"\b({_MON})[ \t]+(\d{{4}})\b", re.I)
NUM_CORE = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
NUMBER = re.compile(
    rf"(?<![\w.,])([$€£])?({NUM_CORE})"
    r"([ \t]?(?:%|percent\b))?"
    r"((?:[kKMB]|bn|x|st|nd|rd|th|[a-z]{1,3})\b)?"
    r"(?:[ \t]+(million|billion|thousand)\b)?"
    r"(?:[ \t]+([A-Za-z][\w-]*))?")
LIST_MARK = re.compile(r"^\s*\d+[.)]\s")
MULTI = re.compile(r"\b[A-Z][a-zA-Z0-9'’]*(?:[ \t]+[A-Z][a-zA-Z0-9'’]*)+")
SINGLE = re.compile(r"\b[A-Z][a-z][a-zA-Z0-9'’]*\b")
# Where a sentence starts: line start after any markdown marker, a table cell, or after . ! ? :
START = re.compile(r"(?:^|[.!?:|]\s+|^\s*(?:[-*+>]|\d+[.)]|#{1,6}|\*\*|__)\s*)\W*$")

LEAD = {"the", "a", "an", "in", "on", "at", "for", "by", "with", "from", "to", "and", "but", "or",
        "if", "when", "our", "we", "this", "that", "these", "those", "it", "its", "every", "each",
        "no", "not", "yes", "so", "then", "also", "as", "of", "after", "before", "since", "until",
        "while", "per", "via", "see", "my", "your", "their", "his", "her", "all", "both"}
NOT_UNIT = LEAD | {"is", "are", "was", "were", "be", "has", "have", "had", "will", "to", "than",
                   "more", "less", "out", "up", "in", "and", "or", "of", "per"}
NOT_NAME = {"I", "I'm", "I've", "I'd", "I'll", "OK", "Ok"}
SCALE = {"k": 1000, "K": 1000, "M": 10**6, "B": 10**9, "bn": 10**9,
         "thousand": 1000, "million": 10**6, "billion": 10**9}

# A capitalised word right after a number is its unit (15 KB, 15KB), and one after a number+unit
# ("15 KB Name", "10x Faster") is a label, not a person or product. Both were read as names, so a
# rewrite that lowercased "Name" lost a "fact", and "15 KB Field" in a rewrite read as invented.
NUM_GLUED = re.compile(r"\d$")
NUM_SPACED = re.compile(r"\d[\d,.]*[ \t]+$")
UNIT_WORD = re.compile(r"[A-Z]{1,3}s?")
NUM_UNIT = re.compile(r"\d[\d,.]*(?:[A-Za-z%]+|[ \t]+(?:[A-Z]{1,3}s?|%))[ \t]+$")


def after_number(prefix: str, word: str) -> bool:
    """True when `word` is a number's unit or follows a number+unit. prefix: line text before it."""
    if NUM_GLUED.search(prefix):
        return True
    if NUM_SPACED.search(prefix) and UNIT_WORD.fullmatch(word):
        return True
    return NUM_UNIT.search(prefix) is not None


def at_start(prefix: str) -> bool:
    """True when the line text before a word puts that word at a sentence or bullet start."""
    return START.search(prefix) is not None


def not_a_name(start_prefix: str, num_prefix: str, word: str, names=frozenset()) -> bool:
    """A capitalised word that is no evidence of a name: it opens a sentence or bullet and is not a
    known name, or it is a number's unit or follows one. Two prefixes because extract() judges the
    sentence start on its blanked working line and the number on the original line."""
    if after_number(num_prefix, word):
        return True
    return at_start(start_prefix) and re.sub(r"['’]s$", "", word).lower() not in names


# --- normalising ----------------------------------------------------------------------------

def fold(t: str) -> str:
    """Lowercase, curly quotes and dashes folded, emphasis stripped, whitespace collapsed."""
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = re.sub("[\u2013\u2014]", "-", t)
    t = re.sub(r"[*_`]", "", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def num_value(s: str) -> str | None:
    try:
        d = Decimal(s.replace(",", ""))
    except InvalidOperation:
        return None
    return format(d.normalize(), "f")


def scaled(val: str, mag: str | None) -> str | None:
    if not mag or mag not in SCALE:
        return None
    return format((Decimal(val) * SCALE[mag]).normalize(), "f")


def strip_poss(name: str) -> str:
    return re.sub(r"['’]s$", "", name)


# --- dates ----------------------------------------------------------------------------------

def _year(y):
    if not y:
        return None
    y = int(y)
    return y + 2000 if y < 100 else y


def date_hits(line: str):
    """(start, end, raw, [candidate (y, m, d) tuples]). Slash dates are ambiguous, so they carry
    both orders; any candidate matching a source date counts."""
    out = []
    for m in D_ISO.finditer(line):
        y, mo, d = int(m.group(1)), int(m.group(2)), m.group(3)
        if 1 <= mo <= 12 and 1900 < y < 2100:
            out.append((m.start(), m.end(), m.group(0), [(y, mo, int(d) if d else None)]))
    for m in D_SLASH.finditer(line):
        a, b, y = int(m.group(1)), int(m.group(2)), _year(m.group(3))
        cands = [(y, a, b), (y, b, a)]
        cands = [c for c in cands if 1 <= c[1] <= 12 and 1 <= c[2] <= 31]
        if cands:
            out.append((m.start(), m.end(), m.group(0), cands))
    for m in D_MON_DAY.finditer(line):
        mo = MONTHS[m.group(1).rstrip(".").lower()]
        out.append((m.start(), m.end(), m.group(0), [(_year(m.group(3)), mo, int(m.group(2)))]))
    for m in D_DAY_MON.finditer(line):
        mo = MONTHS[m.group(2).rstrip(".").lower()]
        out.append((m.start(), m.end(), m.group(0), [(_year(m.group(3)), mo, int(m.group(1)))]))
    for m in D_MON_YEAR.finditer(line):
        mo = MONTHS[m.group(1).rstrip(".").lower()]
        out.append((m.start(), m.end(), m.group(0), [(int(m.group(2)), mo, None)]))
    # Overlaps: keep the longest span starting first.
    out.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    kept, end = [], -1
    for h in out:
        if h[0] >= end:
            kept.append(h)
            end = h[1]
    return kept


def date_ok(cands, src_dates) -> bool:
    for (y, m, d) in cands:
        for (Y, M, D) in src_dates:
            if m != M:
                continue
            if d is not None and d != D:
                continue
            if y is not None and Y is not None and y != Y:
                continue
            return True
    return False


# --- sources --------------------------------------------------------------------------------

class Sources:
    def __init__(self, texts):
        raw = "\n".join(texts)
        self.hay = fold(raw)
        self.words = set(re.findall(r"[a-z0-9][a-z0-9'&.-]*", self.hay))
        self.numbers = set()
        for m in NUMBER.finditer(raw):
            v = num_value(m.group(2))
            if v is None:
                continue
            self.numbers.add(v)
            for mag in (m.group(4), m.group(5)):
                s = scaled(v, mag)
                if s:
                    self.numbers.add(s)
        for m in re.finditer(r"\d+(?:\.\d+)?", raw):
            v = num_value(m.group(0))
            if v is not None:
                self.numbers.add(v)
        self.dates = set()
        for ln in raw.splitlines():
            for h in date_hits(ln):
                self.dates.update(h[3])

    def has_text(self, s: str) -> bool:
        s = fold(s).strip(" .,;:")
        if not s:
            return True
        return re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", self.hay) is not None


def read_sources(paths):
    texts = []
    for p in paths:
        p = pathlib.Path(p)
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.suffix.lower() in (".md", ".txt") and f.is_file():
                    texts.append(f.read_text(encoding="utf-8", errors="replace"))
        else:
            texts.append(p.read_text(encoding="utf-8", errors="replace"))
    return texts


def known_names(extra=()):
    names = {n.strip() for n in extra if n.strip()}
    try:
        t = TEAM.read_text(encoding="utf-8", errors="replace")
    except OSError:
        t = ""
    for m in re.finditer(r"\*\*([A-Z][a-zA-Z]+)(?: ([A-Z][a-zA-Z]+))?\*\*", t):
        names.update(g for g in m.groups() if g)
    return {n.lower() for n in names}


# --- extraction -----------------------------------------------------------------------------

def _blank(line: str, a: int, b: int) -> str:
    return line[:a] + " " * (b - a) + line[b:]


def extract(text: str, names=frozenset()):
    """[(line_no, kind, item, match_key, line_text)] for every fact in the rewrite."""
    items = []
    for no, line in enumerate(text.splitlines(), 1):
        orig, work = line, line
        if LIST_MARK.match(work):
            work = LIST_MARK.sub(lambda m: " " * len(m.group(0)), work, 1)

        def take(rx, kind, key=lambda m: m.group(0)):
            nonlocal work
            for m in list(rx.finditer(work)):
                items.append((no, kind, m.group(0), key(m), orig))
                work = _blank(work, m.start(), m.end())

        take(URL, "url", lambda m: m.group(0).rstrip(".,;:"))
        for m in list(QUOTE.finditer(work)):
            q = m.group(1) or m.group(2)
            items.append((no, "quote", m.group(0), q, orig))
            work = _blank(work, m.start(), m.end())
        take(TICKET, "ticket")
        take(QUARTER, "date")
        for (a, b, raw, cands) in date_hits(work):
            items.append((no, "date", raw, cands, orig))
        for (a, b, _r, _c) in date_hits(work):
            work = _blank(work, a, b)

        for m in list(NUMBER.finditer(work)):
            cur, core, pct, suf, word_mag, nxt = m.groups()
            v = num_value(core)
            if v is None:
                continue
            show_end = m.end(5) if word_mag else (m.end(4) if suf else (m.end(3) if pct else m.end(2)))
            if nxt and nxt.lower() not in NOT_UNIT:
                show_end = m.end(6)
            shown = work[m.start():show_end].strip()
            keys = {v}
            for mag in (suf, word_mag):
                s = scaled(v, mag)
                if s:
                    keys.add(s)
            items.append((no, "percent" if pct else "number", shown, keys, orig))
            work = _blank(work, m.start(), m.end(2) + len(pct or "") + len(suf or ""))

        for m in list(MULTI.finditer(work)):
            parts = m.group(0).split()
            lead = False
            while parts and parts[0].lower() in LEAD:
                parts.pop(0)
                lead = True
            # First word capitalised for its position (sentence or bullet start, a number's unit,
            # after a number+unit), not because it is a name: judge the run without it.
            positional = (not lead and parts
                          and not_a_name(work[:m.start()], orig[:m.start()], parts[0], names))
            if positional:
                parts.pop(0)
            if len(parts) >= 2:
                nm = strip_poss(" ".join(parts))
                items.append((no, "name", nm, nm, orig))
                work = _blank(work, m.start(), m.end())
            elif positional:
                # "Support Leads", "KB Field": one title-cased word left riding on a non-name.
                # A name only when known; never re-read below as a lone mid-sentence name.
                if parts and strip_poss(parts[0]).lower() in names:
                    items.append((no, "name", strip_poss(parts[0]), strip_poss(parts[0]), orig))
                work = _blank(work, m.start(), m.end())
        for m in SINGLE.finditer(work):
            w = strip_poss(m.group(0))
            if w in NOT_NAME or w.lower() in LEAD:
                continue
            if not_a_name(work[:m.start()], orig[:m.start()], w, names):
                continue
            items.append((no, "name", w, w, orig))
    return items


def check(rewrite: str, srcs: Sources, names=frozenset()):
    """[(line_no, kind, item, line_text)] for every item in no source."""
    new = []
    for (no, kind, item, key, line) in extract(rewrite, names):
        if kind == "date" and isinstance(key, list):
            ok = date_ok(key, srcs.dates) or srcs.has_text(item)
        elif kind in ("number", "percent"):
            ok = bool(key & srcs.numbers)
        else:
            ok = srcs.has_text(key)
        if not ok:
            new.append((no, kind, item, line))
    return new


def report(new, rewrite_name: str, n_sources: int):
    if not new:
        return [f"CLEAN: every number, date, name, quote and ticket in {rewrite_name} is in one of "
                f"the {n_sources} source(s)."]
    seen, rows = {}, []
    for (no, kind, item, line) in new:
        k = (kind, fold(item))
        if k in seen:
            seen[k].append(no)
            continue
        seen[k] = []
        rows.append((no, kind, item, line, seen[k]))
    out = [f"NEW in {rewrite_name}, found in none of the {n_sources} source(s) ({len(rows)}):"]
    for (no, kind, item, line, more) in rows:
        also = f" (also line {', '.join(map(str, more))})" if more else ""
        out.append(f"  line {no}{also}  {kind}  \"{item}\"")
        out.append(f"      | {line.strip()[:160]}")
    out.append("Fix each: cut or correct it, or trace it to a source and pass that source too, or "
               "write [NEED SPECIFIC: what is missing]. Then rerun.")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Flag facts in a rewrite that no source holds.")
    ap.add_argument("rewrite")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--names", default="", help="extra known names, comma-separated")
    a = ap.parse_args(argv)
    try:
        text = pathlib.Path(a.rewrite).read_text(encoding="utf-8", errors="replace")
        texts = read_sources(a.sources)
    except OSError as e:
        print(f"deslop-facts: {e}", file=sys.stderr)
        return 3
    names = known_names(a.names.split(","))
    new = check(text, Sources(texts), names)
    print("\n".join(report(new, a.rewrite, len(texts))))
    return 1 if new else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
