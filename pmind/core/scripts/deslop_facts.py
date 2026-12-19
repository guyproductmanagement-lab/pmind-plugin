#!/usr/bin/env python3
"""The fact checks for a de-slop pass, both directions, in one module.

  deslop_facts.py <rewrite> <source> [<source>...] [--names "A,B"]     facts may not ARRIVE
  deslop_facts.py verify <before> <after> [flags]                        facts may not LEAVE

ADDED FACTS. A rewrite that "tightens" by swapping a vague line for a confident number, name or
date has invented a fact. This lists every fact in the rewrite that no source holds.

  rewrite   the SEND version
  source    the original draft, plus every file the draft cites. A directory reads every .md and
            .txt under it. A source that is not on disk (a Slack post, a Linear ticket) is saved
            to a scratch file first and passed like any other.

  What it pulls out: ticket ids (ABC-866), links, "quoted" strings, dates (2026-10-29, Oct 29,
  Q4 2026), percents, numbers with their unit (1,200 customers, $1.2M, 5x), names (capitalised
  runs, a capitalised word mid-sentence, a known name from knowledge/org/team.md or --names).
  How it matches, liberal on the source side so a flag means something: numbers by value
  (1,200 = 1200 = 1.2k); dates by their digits, a rewrite date may drop a field, never add one
  (except the year); quotes by locate(): words in order, case and punctuation ignored, "..." a
  cut; the rest case-folded with whitespace and emphasis folded.

CLAIMS. Two checks on what the rewrite asserts:
  quote    a quote tied to a speaker (Dana Reyes said "...", "..." (Dana Reyes), an entry line
           "- Call, 2026-10-02, Dana Reyes, [call](source/x.md)" with > lines under it) must be in
           the transcript the line names, and at least half of it in that speaker's turns. With
           no transcript named, every source is searched. A transcript with no speaker names gets
           a note, not a failure.
  count    "N calls (A, B, C)" or "Label: N (A, B)" must list N items, no repeats; "N calls" with
           bullets right under it must match them (distinct first fields for accounts, customers).

  added    every clause must map to a source clause with no new number range, actor, condition
           or qualifier (deslop_claims.py: claims, not tokens; no word floor).

  Exit 0 clean, 1 a new fact, a wrong claim or an added claim, 3 usage error. Fix each flag, trace it to a source
  and pass that source too, or write [NEED SPECIFIC: what is missing]. Rerun until exit 0.

LOST FACTS (verify). Proves a tightening pass removed words and lost no facts. A model does the
cutting; this decides whether the cut was legitimate.
  1. Facts survived: every number, percent, date, ticket id, name, URL, file path, code identifier
     and quoted string in BEFORE is still in AFTER (AGENTS.md: facts, numbers, names, tickets are
     never cut). One-directional on purpose: a split bullet may repeat its subject.
  2. It shrank: the floor is PERSONAL.md § Tightening strength (config writing.floorPercent), 10%
     when unset; --floor overrides it for one run. Measured on prose only: > lines and quoted spans
     are verbatim and left out of the count.
  3. The owner's words (*"italic quotes"*) survive byte for byte.
  --allow-drop TEXT lets one named fact go on purpose (exact text, repeatable, listed in the output).
  --grew "<the owner's ask>" accepts a text that grew on the owner's ask: no floor.
  --draft: a draft someone else wrote. The floor is 100 minus the draft target (PERSONAL.md § Tightening
  strength, Draft target; config writing.draftTargetPercent, 40 when unset), so a 60% cut by default.

WEEKDAYS. Both directions flag a weekday named with a date that is not that date's weekday ("Tuesday the
6th" when the 6th is a Wednesday). A note, not a failure: the run keeps the text and asks the owner which
is right in one line under the final text. The exit code does not change.

BUDGET. deslop_facts.py budget <file> prints the input's word count and the most the rewrite may hold
(the draft target). Run it before writing: a model cannot count its own words, so the number comes from here.
  It writes no receipt: ship.py writes the receipt the gate mod reads, and uses prune_receipts().
  Exit 0 passed, 1 a fact was lost or the owner's words changed, 2 it did not shrink enough, 3 usage.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys
import time
import unicodedata
from decimal import Decimal, InvalidOperation

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deslop_claims  # noqa: E402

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


# --- weekdays: a weekday named with a date must be that date's weekday -----------------------

_WD = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
_WDAY = r"(Mon(?:day)?|Tue(?:s(?:day)?)?|Wed(?:nesday)?|Thu(?:r(?:s(?:day)?)?)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?)\.?"
# Monday the 29th / Monday 29 Dec / Monday, December 29, 2026 / Monday 2026-12-29
WD_DAY = re.compile(rf"\b{_WDAY},?[ \t]+(?:the[ \t]+)?(\d{{1,2}}){_ORD}\b(?:(?:[ \t]+of)?[ \t]+({_MON}))?"
                    rf"(?:,?[ \t]+(\d{{4}}))?(?![\d:/.-]\d)", re.I)
WD_MON = re.compile(rf"\b{_WDAY},?[ \t]+({_MON})[ \t]+(\d{{1,2}}){_ORD}\b(?:,?[ \t]+(\d{{4}}))?", re.I)
WD_ISO = re.compile(rf"\b{_WDAY},?[ \t]+(\d{{4}})-(\d{{1,2}})-(\d{{1,2}})\b", re.I)
MON_WORD = re.compile(rf"\b({_MON})(?![a-z])", re.I)
_WD_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _upcoming(month, day, today, year=None):
    """The date this month and day means: the given year, else the first one from 14 days ago on."""
    import datetime as _dt
    if year:
        try:
            return _dt.date(year, month, day)
        except ValueError:
            return None
    for y in (today.year - 1, today.year, today.year + 1, today.year + 2):
        try:
            d = _dt.date(y, month, day)
        except ValueError:
            continue
        if d >= today - _dt.timedelta(days=14):
            return d
    return None


def weekday_problems(text: str, today=None):
    """[(line_no, raw, said weekday, real weekday, date)] for every weekday named with a date that is not
    that date's weekday. A month missing from the phrase: every month named on the same line ("Tuesday the
    6th (January)") and the next two months that have that day are tried, and a flag needs all to miss.
    The year, when missing, is the first one from 14 days before today on. Copying a wrong weekday from
    the source is still a flag: the fact check passes it, the reader still gets a wrong date."""
    import datetime as _dt
    today = today or _dt.date.today()
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        seen = []
        hits = []
        for m in WD_ISO.finditer(line):
            hits.append((m.start(), m.end(), m.group(0), m.group(1), int(m.group(3)), int(m.group(4)), int(m.group(2))))
        for m in WD_MON.finditer(line):
            hits.append((m.start(), m.end(), m.group(0), m.group(1), MONTHS[m.group(2).rstrip(".").lower()],
                         int(m.group(3)), _year(m.group(4))))
        for m in WD_DAY.finditer(line):
            mo = MONTHS[m.group(3).rstrip(".").lower()] if m.group(3) else None
            hits.append((m.start(), m.end(), m.group(0), m.group(1), mo, int(m.group(2)), _year(m.group(4))))
        for (a, b, raw, wd, mo, day, year) in sorted(hits, key=lambda h: (h[0], -(h[1] - h[0]))):
            if any(a < e and b > s for s, e in seen) or not 1 <= day <= 31:
                continue
            seen.append((a, b))
            said = _WD[wd[:3].lower()]
            if mo:
                cands = [_upcoming(mo, day, today, year)]
            else:
                ms = [MONTHS[x.group(1).rstrip(".").lower()] for x in MON_WORD.finditer(line)
                      if x.group(1).lower() not in ("may", "mar", "sun", "sat", "wed")]
                # Any month on the line, or the next two months with that day: a flag needs every one to
                # miss, so "Wednesday the 6th ... muted since March" is not read as March 6.
                cands, d = [_upcoming(x, day, today, year) for x in ms], today - _dt.timedelta(days=14)
                n = 0
                while n < 2 and d < today + _dt.timedelta(days=400):
                    if d.day == day:
                        cands.append(d)
                        n += 1
                    d += _dt.timedelta(days=1)
            cands = [c for c in cands if c]
            if cands and all(c.weekday() != said for c in cands):
                c = cands[0]
                out.append((no, raw.strip(), _WD_NAMES[said], _WD_NAMES[c.weekday()], c))
    return out


def weekday_report(probs):
    if not probs:
        return []
    out = [f"WEEKDAY DOES NOT MATCH THE DATE ({len(probs)}):"]
    for (no, raw, said, real, d) in probs:
        out.append(f"  line {no}  \"{raw}\": {d.strftime('%B')} {d.day}, {d.year} is a {real}, not a {said}")
    out.append("Keep the text as the source has it; do not pick a side. Ask the owner in one line under the "
               "final text which is right, the weekday or the date.")
    return out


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

        self.qhay = norm(raw)

    def has_text(self, s: str) -> bool:
        s = fold(s).strip(" .,;:")
        if not s:
            return True
        return re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", self.hay) is not None

    def has_quote(self, q: str) -> bool:
        return locate(self.qhay, q)[0] is not None


def source_files(paths):
    """Each path, with a directory read as every .md and .txt file under it."""
    for p in paths:
        p = pathlib.Path(p)
        if p.is_dir():
            yield from (f for f in sorted(p.rglob("*")) if f.suffix.lower() in (".md", ".txt") and f.is_file())
        else:
            yield p


def read_sources(paths):
    return [f.read_text(encoding="utf-8", errors="replace") for f in source_files(paths)]


# --- quotes: the one locate both quote checks use -------------------------------------------

CUT = re.compile(r"\s*(?:\.\.\.|…|\[\.\.\.\])\s*")


def norm(s: str) -> str:
    """Lower case, apostrophes dropped, every other run of non-letters and non-digits one space."""
    s = unicodedata.normalize("NFKC", s).lower()
    s = re.sub(r"['’‘`]", "", s)
    return re.sub(r"[\W_]+", " ", s).strip()


def locate(hay: str, quote: str):
    """Find a quote in norm() text, whole words only. A "..." in the quote is a cut: each piece must
    appear, in order. (spans, None, 0) with each piece's (start, end) in hay, or (None, the first
    piece that is missing, how many of its leading words were found)."""
    padded = f" {hay} "
    spans, pos = [], 0
    for piece in CUT.split(quote):
        n = norm(piece)
        if not n:
            continue
        i = padded.find(f" {n} ", pos)
        if i < 0:
            words = n.split()
            lo, hi = 0, len(words)
            while lo < hi:  # the longest leading run of words found after pos
                mid = (lo + hi + 1) // 2
                if padded.find(" " + " ".join(words[:mid]) + " ", pos) >= 0:
                    lo = mid
                else:
                    hi = mid - 1
            return None, piece, lo
        spans.append((i, i + len(n)))
        pos = i + 1 + len(n)
    return spans, None, 0


# --- transcripts: who said what -------------------------------------------------------------

TRANSCRIPT_HEAD = re.compile(r"^#{1,6}[ \t]+.*transcript", re.I | re.M)
TS_LABEL = re.compile(r"^\[(?P<ts>[0-9:.]+)(?:\s+(?P<lab>[^\]]+))?\]\s*(?P<rest>.*)$")
TURN_LABEL = re.compile(r"^(?:\*\*)?(?P<lab>[A-Z][\w .'-]{0,40}?)(?:\s*\((?P<who>[^)]{1,60})\))?"
                        r"(?:\*\*)?:(?:\*\*)?\s+(?P<text>.*)$")
# Labels that name an audio channel, not a person: a quote in such a turn cannot show who spoke.
AUDIO_LABELS = {"microphone", "speaker", "system audio", "system", "mic", "unknown", "me", "them", ""}


def parse_turns(body: str):
    """[(speaker, text)]. A turn opens with "Dana Reyes: ", "[00:04:12] Dana Reyes: " or
    "[00:04 Dana Reyes] "; a line with no label continues the turn above it."""
    turns = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ">")):
            continue
        lab = None
        m = TS_LABEL.match(line)
        if m:
            lab, line = m.group("lab"), m.group("rest")
        m2 = TURN_LABEL.match(line) if lab is None else None
        if m2 and (m2.group("who") or len(m2.group("lab").split()) <= 3):
            # "Speaker 1 (Dana Reyes):" names the person in brackets; "Omer (Eng):" names a role there.
            head = m2.group("lab").strip()
            channel = head.lower() in AUDIO_LABELS or re.fullmatch(r"speaker [a-z0-9]{1,2}", head.lower())
            lab, line = ((m2.group("who") if channel and m2.group("who") else head) or head).strip(), m2.group("text")
        if lab is None and turns:
            turns[-1] = (turns[-1][0], turns[-1][1] + " " + line)
        else:
            turns.append(((lab or "").strip(), line))
    return turns


class Transcript:
    """A source file as speaker turns, plus one norm() string of all turns that locate() searches."""

    def __init__(self, name: str, text: str):
        self.name = name
        if text.startswith("---"):
            end = re.search(r"^(?:---|\.\.\.)[ \t]*$", text[3:], re.M)
            text = text[3 + end.end():] if end else text
        head = TRANSCRIPT_HEAD.search(text)
        if head:
            rest = text[head.end():]
            nxt = re.search(r"^#{1,2}\s", rest, re.M)  # a following top-level section ends it
            text = rest[:nxt.start()] if nxt else rest
        self.turns = [(sp, tx) for sp, tx in parse_turns(text) if tx.strip()]
        parts, pos, self.spans = [], 0, []
        for i, (_sp, tx) in enumerate(self.turns):
            n = norm(tx)
            if not n:
                continue
            if parts:
                parts.append(" ")
                pos += 1
            self.spans.append((pos, pos + len(n), i))
            parts.append(n)
            pos += len(n)
        self.text = "".join(parts)
        self.named = any(sp.lower() not in AUDIO_LABELS and not re.fullmatch(r"speaker [a-z0-9]{1,2}", sp.lower())
                         for sp, _ in self.turns)

    def owners(self, a: int, b: int):
        """{speaker: characters of [a, b) that sit in their turns}."""
        share = {}
        for s, e, i in self.spans:
            lo, hi = max(a, s), min(b, e)
            if lo < hi:
                sp = self.turns[i][0]
                share[sp] = share.get(sp, 0) + (hi - lo)
        return share


def name_tokens(s: str):
    return {t for t in norm(s).split() if len(t) >= 2}


def speaker_share(tr: Transcript, spans, speakers):
    """(at least half the quote is in the named speakers' turns, whose turns hold the most, that share)."""
    share = {}
    for a, b in spans:
        for sp, v in tr.owners(a, b).items():
            share[sp] = share.get(sp, 0) + v
    want = set().union(*(name_tokens(s) for s in speakers)) if speakers else set()
    mine = sum(v for sp, v in share.items() if name_tokens(sp) & want)
    frac = mine / (sum(share.values()) or 1)
    top = max(share.items(), key=lambda kv: kv[1])[0] if share else ""
    return frac >= 0.5, top, frac


# --- claims: attributed quotes and counts ---------------------------------------------------

DATE_FIELD = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEADING = re.compile(r"^#{1,6}\s")
BULLET = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
LINK = re.compile(r"\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"\n]*\")?\s*\)")
SOURCE_KEY = re.compile(r"\bsource:\s*`?([^\s`,;]+)`?", re.I)
SPEAKER_KEY = re.compile(r"\bspeaker:\s*([A-Z][\w'.-]*(?: [A-Z][\w'.-]*){0,2})")
SPEAKER_NAME = r"[A-Z][\w'.-]*(?: [A-Z][\w'.-]*){0,2}"
SAID_BEFORE = re.compile(r"(" + SPEAKER_NAME + r")(?:\s+(?:said|says|told us|wrote|asked))?:?\s*[\"“]$")
SAID_AFTER = re.compile(r"^\s*\((" + SPEAKER_NAME + r")(?:,[^)\n]*)?\)")
NOT_SPEAKER = {"the", "a", "an", "we", "they", "it", "this", "that", "source", "speaker", "quote",
               "transcript", "call", "calls", "note", "notes", "label", "microphone", "system", "unknown"}
MIN_QUOTE_WORDS = 2
# Count units: "items" counts the list, "distinct" counts distinct first comma fields.
COUNT_UNITS = {"call": "items", "interview": "items", "meeting": "items",
               "account": "distinct", "customer": "distinct"}
_ALT = "|".join(sorted(COUNT_UNITS, key=len, reverse=True))
COUNT_CLAIM = re.compile(r"(?<![\d\-/.:])\b(\d+)\s+(" + _ALT + r")s?\b", re.I)
_PARENS = r"\(([^()\n]*(?:\([^()\n]*\)[^()\n]*)*)\)"  # one level of nesting, unrolled: linear
COUNT_COLON = re.compile(r":\s*(\d+)(?:\s+(?:" + _ALT + r")s?)?\s*" + _PARENS + r"\s*\.?\s*$", re.I)
COUNT_COLON_ANY = re.compile(COUNT_COLON.pattern, re.I | re.M)
COUNT_INLINE = re.compile(r"(?<![\d\-/.:])\b(\d+)\s+(?:" + _ALT + r")s?\s*" + _PARENS, re.I)
QUOTE_SPAN = re.compile(r'"([^"\n]*)"|“([^”\n]*)”')


def has_claims(text: str, min_words: int = 4) -> bool:
    """A cheap test: a quoted span of min_words+ words, an "N calls" style count or a "Label: N (A, B)"
    list. Each quoted span is read once and no pattern backtracks, so no input makes it slow."""
    for m in QUOTE_SPAN.finditer(text):
        if len(re.findall(r"\w+", m.group(1) or m.group(2) or "")) >= min_words:
            return True
    return COUNT_CLAIM.search(text) is not None or COUNT_COLON_ANY.search(text) is not None


def split_outside_parens(s: str, sep: str = ","):
    out, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [x for x in out if x]


def looks_like_name(s: str) -> bool:
    words = s.split()
    return (1 <= len(words) <= 3 and not any(w.lower().strip(".,;:") in NOT_SPEAKER for w in words)
            and all(re.fullmatch(r"[A-Z][a-zA-Z'.-]*", w) for w in words))


def entry_speakers(line: str):
    """The speakers an entry line names: `speaker: Name`, "- Label, 2026-10-02, Name, [call](path)"
    or "- Name, [call](path)". None when it names none."""
    m = SPEAKER_KEY.search(line)
    if m:
        return [m.group(1).strip()]
    b = BULLET.match(line)
    body = LINK.sub("", b.group(2) if b else line)
    body = QUOTE_SPAN.sub("", re.sub(r"https?://\S+", "", body))
    body = re.sub(r"\bsource:\s*\S+", "", body, flags=re.I)
    fields = split_outside_parens(re.sub(r"[:;]\s*$", "", body.strip()).strip(" ,:;"))
    cand = fields[2] if len(fields) >= 3 and DATE_FIELD.match(fields[1]) else fields[0] if len(fields) == 1 else None
    if cand:
        names = [n.strip() for n in re.split(r"\s+and\s+|\s*&\s*", cand.split(";")[0].strip()) if n.strip()]
        if names and all(looks_like_name(n) for n in names):
            return names
    return None


def inline_speaker(line: str, start: int, end: int):
    """Dana Reyes said "...", Dana Reyes: "..." or "..." (Dana Reyes)."""
    m = SAID_BEFORE.search(line[max(0, start - 80):start + 1])
    if m and looks_like_name(m.group(1)):
        return [m.group(1)]
    m = SAID_AFTER.match(line[end:])
    if m and looks_like_name(m.group(1)):
        return [m.group(1)]
    return None


class Library:
    """The transcripts a rewrite may name: the sources given, plus a linked .md or .txt on disk."""

    def __init__(self, paths, base=None):
        self.base = pathlib.Path(base) if base else pathlib.Path.cwd()
        self.by_key, self.all = {}, []
        for f in source_files(paths):
            try:
                self._add(f, f.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass

    def _add(self, f: pathlib.Path, text: str):
        tr = Transcript(f.name, text)
        self.all.append(tr)
        self.by_key[os.path.normcase(str(f.resolve()))] = tr
        self.by_key.setdefault(f.stem.lower(), tr)
        return tr

    def refs(self, line: str):
        """The source refs a line names: markdown links to files and `source: <name>`, web links left out."""
        out = [m.group(1) for m in LINK.finditer(line)] + [m.group(1) for m in SOURCE_KEY.finditer(line)]
        return [r for r in out if not r.lower().startswith(("http://", "https://", "mailto:", "#"))]

    def get(self, ref: str):
        """(transcript or None, readable): a ref that names a file that cannot be read is (None, False);
        one that names nothing file-like is (None, True) and the line is not an entry."""
        p = pathlib.Path(ref.split("#")[0])
        p = p if p.is_absolute() else self.base / p
        try:
            key = os.path.normcase(str(p.resolve()))
        except OSError:
            key = ""
        if key in self.by_key:
            return self.by_key[key], True
        if pathlib.Path(ref).stem.lower() in self.by_key:
            return self.by_key[pathlib.Path(ref).stem.lower()], True
        if p.suffix.lower() in (".md", ".txt"):
            try:
                return self._add(p, p.read_text(encoding="utf-8", errors="replace")), True
            except OSError:
                return None, False
        return None, True


def attributed_quotes(lines, lib: Library):
    """[(line_no, quote, ref or None, speakers or None)]: each quote tied to a speaker or to a source.
    An entry line that names a source covers the quotes on it and the `>` lines under it."""
    out, ref, speakers, fence = [], None, None, False
    for no, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence:
            continue
        if HEADING.match(s):
            ref, speakers = None, None
            continue
        if s.startswith(">"):
            body = s.lstrip(">").strip()
            for q in QUOTE_SPAN.finditer(body):
                text = q.group(1) or q.group(2)
                sp = inline_speaker(body, q.start(), q.end()) or speakers
                if (ref is not None or sp) and len(norm(text).split()) >= MIN_QUOTE_WORDS:
                    out.append((no, text, ref, sp))
            continue
        refs = lib.refs(s)
        if refs:
            ref, speakers = refs[0], entry_speakers(s)
        elif BULLET.match(s):  # a new list item with no source ends the entry
            ref, speakers = None, None
        for q in QUOTE_SPAN.finditer(s):
            text = q.group(1) or q.group(2)
            if len(norm(text).split()) < MIN_QUOTE_WORDS:
                continue
            sp = inline_speaker(s, q.start(), q.end())
            if refs or sp:
                out.append((no, text, refs[0] if refs else None, sp or (speakers if refs else None)))
    return out


def check_quote(lib: Library, quote: str, ref, speakers):
    """(kind, message) when the quote is not in the named transcript or not in that speaker's turns;
    ("note", message) when the transcript has no speaker labels to check against; None when it holds."""
    q = f'"{quote[:60]}"'
    who = " and ".join(speakers or [])
    if ref is not None:
        tr, readable = lib.get(ref)
        if tr is None:
            return ("quote", f"{q}: source {ref} cannot be read") if not readable else None
        cands = [tr]
    else:
        cands = lib.all
    found, miss = [], None
    for tr in cands:
        spans, piece, got = locate(tr.text, quote)
        if spans is None:
            if miss is None or got > miss[2]:
                miss = (tr, piece, got)
        else:
            found.append((tr, spans))
    if not found:
        if ref is None or miss is None:
            return None  # no named source: the added-facts check already says whether any source holds it
        hint = f" (first {miss[2]} words match)" if miss[2] else ""
        return "quote", f'{q} is not in {miss[0].name}: "{miss[1][:60]}"{hint}'
    if not speakers:
        return None
    problem = None
    for tr, spans in found:
        if not tr.named:
            problem = problem or ("note", f"{q}: {tr.name} has no speaker names, so it cannot show {who} said it")
            continue
        ok, top, frac = speaker_share(tr, spans, speakers)
        if ok:
            return None
        problem = ("speaker", f"{q} is in {top or 'an unlabelled'}'s turns in {tr.name}, not {who}'s ({frac:.0%} theirs)")
    return problem


def unit_mode(word: str) -> str:
    return COUNT_UNITS.get(word.lower().rstrip("s"), "items")


def count_problems(lines):
    """[(line_no, item, message)]: "N calls (A, B)" or "Label: N (A, B)" must list N items with no
    repeats; "N calls" with bullets right under it must match the bullets (distinct first fields for
    accounts and customers). Sub-bullets are detail, not items."""
    out, fence = [], False
    for idx, line in enumerate(lines):
        no, s = idx + 1, line.strip()
        if s.startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence or not s or s.startswith(">") or HEADING.match(s):
            continue
        b = BULLET.match(line)
        text = b.group(2) if b else s
        m = COUNT_COLON.search(text) or COUNT_INLINE.search(text)
        if m:
            n, inner = int(m.group(1)), m.group(2)
            items = [i for i in split_outside_parens(inner) if not re.match(r"[a-z]", i)]  # lower case: a note
            if len(items) != n:
                out.append((no, m.group(0).strip(), f"says {n}, the list in parentheses has {len(items)}"))
            low = [norm(i) for i in items]
            dups = sorted({i for i in items if low.count(norm(i)) > 1})
            if dups:
                out.append((no, m.group(0).strip(), f"the list repeats {', '.join(dups)}"))
            continue
        claims = COUNT_CLAIM.findall(text.split(";")[0])
        if not claims:
            continue
        under, depth0, indent = [], None, len(b.group(1)) if b else -1
        for nxt in lines[idx + 1:]:
            if not nxt.strip():
                continue
            bj = BULLET.match(nxt)
            if not bj or len(bj.group(1)) <= indent or (depth0 is not None and len(bj.group(1)) < depth0):
                break
            depth0 = len(bj.group(1)) if depth0 is None else depth0
            if len(bj.group(1)) == depth0:
                under.append(bj.group(2))
        if not under:
            continue
        for num, word in claims:
            n = int(num)
            if unit_mode(word) == "distinct":
                got = len({norm(LINK.sub("", (split_outside_parens(u) or [u])[0])) for u in under})
            else:
                got = len(under)
            if got != n:
                out.append((no, f"{num} {word}", f"says {n}, the list under it has {got}"))
    return out


def claim_problems(text: str, lib: Library):
    """[(line_no, kind, item, message, line)]: kind is quote, speaker, count or note (note: could not
    be checked, never a failure)."""
    if not has_claims(text, MIN_QUOTE_WORDS):
        return []
    lines = text.splitlines()
    out = []
    for no, quote, ref, speakers in attributed_quotes(lines, lib):
        p = check_quote(lib, quote, ref, speakers)
        if p:
            out.append((no, p[0], quote, p[1], lines[no - 1]))
    out += [(no, "count", item, msg, lines[no - 1]) for no, item, msg in count_problems(lines)]
    return sorted(out, key=lambda r: r[0])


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
        elif kind == "quote":
            ok = srcs.has_quote(key)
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
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["verify"]:
        return verify_main(argv[1:])
    if argv[:1] == ["budget"]:
        return budget_main(argv[1:])
    ap = argparse.ArgumentParser(description="Flag facts in a rewrite that no source holds, quotes not in "
                                 "the named speaker's turns and counts that do not match their list. "
                                 "`deslop_facts.py verify <before> <after>` checks the other direction.")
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
    claims = claim_problems(text, Library(a.sources, pathlib.Path(a.rewrite).resolve().parent))
    # Claims, not tokens: each clause must map to a source clause with no new range, actor,
    # condition or qualifier (deslop_claims.py). No word floor: short text gets it too.
    added = deslop_claims.check(text, texts)
    print("\n".join(report(new, a.rewrite, len(texts)) + claim_report(claims)
                    + deslop_claims.report(added, a.rewrite) + weekday_report(weekday_problems(text))))
    return 1 if new or added or any(c[1] != "note" for c in claims) else 0


def claim_report(claims):
    out = []
    bad = [c for c in claims if c[1] != "note"]
    if bad:
        out.append(f"WRONG ({len(bad)}):")
        for no, kind, _item, msg, line in bad:
            out.append(f"  line {no}  {kind}  {msg}")
            out.append(f"      | {line.strip()[:160]}")
    out += [f"  note: line {no}  {msg}" for no, kind, _i, msg, _l in claims if kind == "note"]
    return out


# --- lost facts: the tightening guard (`deslop_facts.py verify`) ---------------------------------

DEFAULT_FLOOR = 10.0

WORD = re.compile(r"\S+")

# Each pattern names a class of thing that must never disappear in a tightening pass. Ordered
# most-specific first, because a ticket id would otherwise be shredded into bare numbers.
FACTS = [
    # Ticket ids: ACME-123, SYNC-412, OPS-45.
    ("ticket", re.compile(r"\b[A-Z]{2,5}-[0-9]{1,6}\b")),
    # ISO dates and partial dates. Every dated claim in the brain uses this form.
    ("date", re.compile(r"\b[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?\b")),
    # Percentages and decimals, with or without a thousands separator.
    # [ \t] not \s: a number ending one line must not join a "%" that starts the next.
    ("pct", re.compile(r"\b[0-9][0-9,]*(?:\.[0-9]+)?[ \t]?%")),
    # URLs and file paths. A pointer is a fact.
    ("url", re.compile(r"https?://[^\s\)\"'<>]+")),
    ("path", re.compile(r"(?:\.{0,2}/)?(?:[\w.-]+/){1,}[\w.-]+\.[A-Za-z0-9]{1,5}\b")),
    # Code identifiers and column names, the thing a PM doc most often carries verbatim.
    # Must contain a non-space. Without that guard it matched the GAP between two adjacent code
    # spans in a markdown table, capturing a run of alignment padding as an "identifier", and then
    # reported a loss when deslop legitimately collapsed that padding. Whitespace is not a fact.
    ("ident", re.compile(r"`[^`\n]*[^\s`][^`\n]*`")),
    # Bare numbers with a magnitude worth keeping. Single digits are excluded deliberately: they
    # are usually "one bullet, one idea" prose, and demanding their survival would block every
    # legitimate rewrite. Four figures and up, or anything with a separator or decimal.
    ("number", re.compile(r"\b(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{4,}|[0-9]+\.[0-9]+)\b")),
    # Capitalised multi-word names: products, vendors, teams, people. Words join on spaces or
    # tabs only, never a newline (same as MULTI). With \s+, "Globex Sync" ending
    # one line and "Acme Bank" opening a later one made the fake name
    # "Globex Sync\n\nAcme Bank", reported LOST whenever either line was edited.
    ("name", re.compile(r"\b(?:[A-Z][a-zA-Z0-9]+(?:[ \t]+[A-Z][a-zA-Z0-9]+)+)\b")),
]

# The brain's convention for quoting the owner. These are frozen by rule, not merely preserved.
OWNER_QUOTE = re.compile(r'\*"(.+?)"\*', re.S)


def words(t: str) -> int:
    return len(WORD.findall(t))


# Verbatim text a tightening pass may not cut: blockquote lines and double-quoted spans (straight
# or curly, one line). They are frozen, so counting them in the floor made a quote-heavy file
# unable to reach 15% without --floor, however hard its own prose was cut.
BLOCKQUOTE = re.compile(r"(?m)^[ \t]*>.*$")
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”')


def prose_words(t: str) -> int:
    """Words outside > lines and double-quoted spans: the part a pass is allowed to cut."""
    return words(QUOTED.sub(" ", BLOCKQUOTE.sub(" ", t)))


NAME_RX = dict(FACTS)["name"]


def name_set(text: str, known=None):
    """Multi-word capitalised names, minus a first word capitalised for position.

    "Platform Teams want..." opening a bullet, or "15 KB Name" after a number, is not a name: the
    first word is capitalised because it starts the sentence, or it is the number's unit. Same
    rule as not_a_name above. A known name (knowledge/org/team.md) at a sentence start still counts.

    A run that sits only in a Title Case title line (a hype title, "Group By Is Here!"; not a heading) is the
    line's case, not a name, unless the same run also appears outside such lines. Without this, cutting
    a hype title failed the fact check on "By Is Here" and the run wrote a lesson about it. The run is skipped
    only when each of its words is an ordinary one (written in lower case elsewhere in the text, or a common
    title word such as "is", "here", "today"): a real name in a
    cut title ("Welcome Maren Holt Today!") still counts (the pm-deslop port, E1, 2026-12-18).
    """
    if known is None:
        known = known_names()
    out = set()
    lines = text.split("\n")
    body = "\n".join(l for l in lines if not _title_case_line(l))
    lowers = set(re.findall(r"\b[a-z][a-z'’]*\b", text)) | LEAD | NOT_UNIT | TITLE_WORDS
    for m in NAME_RX.finditer(text):
        start = text.rfind("\n", 0, m.start()) + 1
        prefix = text[start:m.start()]
        end = text.find("\n", m.end())
        line = text[start:end if end >= 0 else len(text)]
        run = m.group(0).strip()
        first = run.split()[0]
        if not_a_name(prefix, prefix, first, known):
            run = re.sub(r"^\S+\s+", "", run, count=1)
        if len(run.split()) >= 2:
            if _title_case_line(line) and run not in body and all(w.lower() in lowers for w in run.split()):
                continue
            out.add(run)
    return out


# Ordinary words a hype title capitalises ("Group By Is Here!", "Welcome ... Today!"): never a name there.
TITLE_WORDS = {"is", "are", "here", "now", "new", "live", "today", "big", "news", "welcome", "meet", "say",
               "hello", "launch", "launches", "launched", "launching", "coming", "soon", "back", "update",
               "updates", "exciting", "introducing", "announcing", "ready", "available", "finally", "first"}


def _title_case_line(line: str) -> bool:
    """A title line whose every word starts with a capital, 3 words or more. Not a markdown heading: a
    heading is structure and may carry the only mention of a name, so its runs still count."""
    if re.match(r"\s*#", line):
        return False
    words = re.findall(r"[A-Za-z][A-Za-z'’]*", line)
    return len(words) >= 3 and all(w[0].isupper() for w in words)


# Punctuation the mechanical pass is SUPPOSED to rewrite. Folding it on both sides before
# comparing stops the verifier reading deslop.py's own sanctioned edit as a deletion. Example:
# `## Archived \u2014 notes\u2192trash` is a backticked span with an em
# dash in it, the em dash rule correctly replaced it, and the identifier then looked lost. Two of
# two rules colliding, and the em dash rule wins because the character is banned outright.
_FOLD = [
    (re.compile(r"\s*(?:\u2014|&mdash;|&#8212;)\s*"), ", "),
    (re.compile(r"[\u201c\u201d]"), '"'),
    (re.compile(r"[\u2018\u2019]"), "'"),
]


def _norm(t: str) -> str:
    """Whitespace-collapsed and punctuation-folded, for comparison only.

    A pass reflows lines, collapses runs of spaces and rewrites banned punctuation, all of which
    are legitimate, so comparing raw strings reports losses that did not happen. The fact is the
    tokens, not the spacing or the dash style between them.

    This only ever makes the check more permissive about FORM. It never makes it permissive about
    CONTENT: a number, name or ticket that actually disappeared still fails, because folding a
    dash does not conjure back a deleted digit.
    """
    t = re.sub(r"\s+", " ", t)
    for rx, repl in _FOLD:
        t = rx.sub(repl, t)
    return re.sub(r"\s+", " ", t)


def fact_set(text: str):
    """{kind: {value, ...}}, each pattern read against the ORIGINAL text.

    An earlier version blanked each match as it was consumed, to stop a ticket id also being
    counted as a bare number. That was wrong and it produced a false rejection on the first real
    file: `2025-03-14-notes-trash-archived.md` is one filename, the date pattern ran first and ate
    the date out of the middle of it, and the identifier pattern then matched the mangled remnant
    `\u0060    -notes-trash-archived.md\u0060`, which of course appears in no rewrite.

    Overlap is harmless. A ticket id counted as both a ticket and a name just means both have to
    survive, and both do, because they are the same characters. Destroying a composite fact to
    avoid double-counting trades a harmless duplicate for a false alarm, and a guard that cries
    wolf gets switched off.
    """
    out = {}
    for kind, rx in FACTS:
        if kind == "name":
            found = name_set(text)
        else:
            found = {m.group(0).strip() for m in rx.finditer(text)}
        if found:
            out[kind] = found
    return out


def _allowed(value: str, allow):
    """The --allow-drop text that covers this lost fact, if any. Exact match only."""
    v = _norm(value).strip("`").strip()
    for tok in allow:
        if v == _norm(tok).strip("`").strip():
            return tok
    return None


def verify(before: str, after: str, floor: float = DEFAULT_FLOOR, allow_drop=(), grew: str = "", today=None):
    """(ok, rc, report lines). allow_drop: facts cut on purpose; listed, never silent.
    grew: the owner's ask to add content; the floor does not apply, the facts check does."""
    lines, rc = [], 0
    dropped, used = [], set()
    wb, wa = words(before), words(after)
    tcut = (wb - wa) / wb * 100 if wb else 0.0
    pb, pa = prose_words(before), prose_words(after)
    lines.append(f"words {wb} -> {wa}, cut {tcut:.1f}% (all text)")
    if pb:
        # The floor is measured on the prose: quotes and > lines are frozen, so they can't count.
        cut = (pb - pa) / pb * 100
        lines.append(f"prose words {pb} -> {pa}, cut {cut:.1f}% (excluding > lines and "
                     f"\"quoted\" spans; floor {floor:.0f}% applies here)")
    else:
        cut = tcut
        lines.append(f"prose words 0, nothing outside quotes; floor {floor:.0f}% applies to all text")

    fb = fact_set(before)
    after_n = _norm(after)
    lost_total = 0
    for kind in sorted(fb):
        lost = sorted(v for v in fb[kind] if _norm(v) not in after_n)
        kept = []
        for v in lost:
            tok = _allowed(v, allow_drop)
            if tok is None:
                kept.append(v)
            else:
                used.add(tok)
                dropped.append((kind, v))
        lost = kept
        if lost:
            lost_total += len(lost)
            lines.append(f"LOST {kind} ({len(lost)}):")
            for v in lost[:12]:
                lines.append(f"    {v}")
            if len(lost) > 12:
                lines.append(f"    ... {len(lost) - 12} more")

    qb = {m.group(1).strip() for m in OWNER_QUOTE.finditer(before)}
    qlost = sorted(q for q in qb if _norm(q) not in after_n)
    if qlost:
        lines.append(f"THE OWNER'S WORDS CHANGED ({len(qlost)}). These are frozen by rule:")
        for q in qlost[:6]:
            lines.append(f"    {q[:100]}")

    if dropped:
        lines.append(f"DROPPED ON PURPOSE (--allow-drop, {len(dropped)}):")
        for kind, v in dropped:
            lines.append(f"    {kind}: {v}")
    for tok in allow_drop:
        if tok not in used:
            lines.append(f"note: --allow-drop {tok!r} matched no lost fact, so it did nothing")

    lines.extend(weekday_report(weekday_problems(after, today)))

    if lost_total or qlost:
        rc = 1
        lines.append("REJECTED: the cut deleted something it may not delete. Restore it and cut "
                     "elsewhere. The floor is facts, numbers, names, tickets and the owner's own words.")
    elif grew:
        kept = (f"every other fact still present, {len(dropped)} dropped on purpose (listed above)"
                if dropped else "every fact still present")
        lines.append(f"PASSED: grew on the owner's ask ({grew}), so no floor; {kept}, the owner's words untouched.")
    elif cut < floor:
        rc = 2
        lines.append(f"REJECTED: only {cut:.1f}% came out, floor is {floor:.0f}%. AGENTS.md: if "
                     f"another pass can still cut {floor:.0f}% without losing a fact, it was not tightened.")
    else:
        kept = (f"every other fact still present, {len(dropped)} dropped on purpose (listed above)"
                if dropped else "every fact still present")
        lines.append(f"PASSED: {cut:.1f}% out, {kept}, the owner's words untouched.")
    return rc == 0, rc, lines


def configured_floor(after_path=None, config_arg=None) -> float:
    """PERSONAL.md § Tightening strength's floor, via config writing.floorPercent; DEFAULT_FLOOR when unset."""
    import deslop as D  # finds brain.config.json the same way for the writing settings
    w = D.config_writing(D.find_config(after_path, config_arg))
    try:
        v = float(w.get("floorPercent"))
        return v if v >= 0 else DEFAULT_FLOOR
    except (TypeError, ValueError):
        return DEFAULT_FLOOR


DEFAULT_DRAFT_TARGET = 40.0


def configured_target(path=None, config_arg=None) -> float:
    """PERSONAL.md § Tightening strength's draft target, via config writing.draftTargetPercent: the most a
    draft someone else wrote may keep, as a percent of its words. DEFAULT_DRAFT_TARGET when unset."""
    import deslop as D
    w = D.config_writing(D.find_config(path, config_arg))
    try:
        v = float(w.get("draftTargetPercent"))
        return v if 0 < v <= 100 else DEFAULT_DRAFT_TARGET
    except (TypeError, ValueError):
        return DEFAULT_DRAFT_TARGET


def budget(text: str, target: float):
    """(input words, the most the rewrite may hold). Counted on the whole text, quotes and frozen lines
    included, as a reader or a word counter sees it: frozen text is part of the length the reader gets,
    so the prose around it has to give the room."""
    n = words(text)
    return n, int(n * target / 100)


WORDS_PER_FACT = 8  # the working brain owner's lines have a median of 11 words, and a line often holds two facts


def fact_count(arg):
    """--facts: a number, or a file with one fact per non-empty line (the stage 0c fact list)."""
    if arg is None:
        return None
    if str(arg).strip().isdigit():
        return int(arg)
    try:
        lines = pathlib.Path(arg).read_text("utf-8").splitlines()
    except OSError as e:
        raise SystemExit(f"deslop-budget: --facts {arg}: {e}")
    return sum(1 for ln in lines if ln.strip() and not ln.lstrip().startswith("#"))


def budget_k(n, k, cap=None, facts=None):
    """The budget K and why. The draft target k and the kind's cap set the length; a fact list sets a
    floor of WORDS_PER_FACT words a fact, since a cap made for a short message cannot hold a long one's
    facts (r7: a 55-word cap on a 12-fact email dropped facts in every run). Never above the input."""
    base, why = k, "the draft target"
    if cap and cap < k:
        base, why = cap, "the cap for this kind"
    if facts:
        need = min(facts * WORDS_PER_FACT, n)
        if need > base:
            return need, f"{facts} facts at {WORDS_PER_FACT} words each; {why} was {base}"
    return base, why


def budget_main(argv=None):
    ap = argparse.ArgumentParser(prog="deslop_facts.py budget",
                                 description="The word budget for a rewrite of a draft: count it before you write. "
                                             "Models cannot count their own words, so the number comes from here.")
    ap.add_argument("file")
    ap.add_argument("--target", type=float, default=None,
                    help="percent of the input's words the rewrite may keep (default: config "
                         "writing.draftTargetPercent, else 40)")
    ap.add_argument("--config")
    ap.add_argument("--cap", type=int, default=None,
                    help="the most words this kind of text holds (a message or email: the owner's sent-message length "
                         "in the voice profile); the budget is the lower of the two")
    ap.add_argument("--facts", default=None, metavar="N|FILE",
                    help="the fact list (stage 0c), a count or a file with one fact per line: the budget is never "
                         f"under {WORDS_PER_FACT} words a fact, so a cap cannot force a fact out")
    a = ap.parse_args(argv)
    try:
        text = pathlib.Path(a.file).read_text("utf-8")
    except OSError as e:
        print(f"deslop-budget: {e}", file=sys.stderr)
        return 3
    target = configured_target(a.file, a.config) if a.target is None else a.target
    n, k = budget(text, target)
    kk, why = budget_k(n, k, a.cap, fact_count(a.facts))
    if kk != k:
        print(f"Input: {n} words. Write at most {kk} words ({why}; {target:g}% of {n} is {k}); cut at least {n - kk}.")
    else:
        print(f"Input: {n} words. Write at most {kk} words ({target:g}% of {n}); cut at least {n - kk}.")
    print(f"Then: deslop_facts.py verify <before> <after> --draft --cap {kk} (fails over {kk} words, "
          f"and a cut under {100 - target:g}% of the prose).")
    return 0


def verify_main(argv=None):
    ap = argparse.ArgumentParser(prog="deslop_facts.py verify", description="Verify a tightening pass kept every fact.")
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--floor", type=float, default=None,
                    help="minimum percent of words that must come out (default: config writing.floorPercent, "
                         "else 10)")
    ap.add_argument("--config", help="the brain.config.json to read the floor from (default: found as deslop.py finds it)")
    ap.add_argument("--quiet", action="store_true", help="print only the verdict line")
    ap.add_argument("--allow-drop", action="append", default=[], metavar="TEXT",
                    help="a fact cut on purpose, exact text; repeatable. Listed in the output. "
                         "Never covers the owner's quoted words")
    ap.add_argument("--reason", help="why --floor is under the configured floor (clarity over the floor)")
    ap.add_argument("--grew", default="", metavar="ASK",
                    help="the owner asked to add content: the owner's ask, in the owner's words. Skips the floor")
    ap.add_argument("--cap", type=int, default=None,
                    help="the budget's K: fails (exit 2) when AFTER holds over K words (the whole text), whatever "
                         "the floor, so a 'facts left' floor cannot carry a text past its length")
    ap.add_argument("--draft", action="store_true",
                    help="a draft someone else wrote (an AI draft, a template): the floor is 100 minus the draft "
                         "target (config writing.draftTargetPercent, else 40), so 60%% by default, chat text too")
    a = ap.parse_args(argv)
    try:
        b = pathlib.Path(a.before).read_text("utf-8")
        f = pathlib.Path(a.after).read_text("utf-8")
    except OSError as e:
        print(f"deslop-verify: {e}", file=sys.stderr)
        return 3
    set_floor = (100 - configured_target(a.after, a.config)) if a.draft else configured_floor(a.after, a.config)
    floor = set_floor if a.floor is None else a.floor
    ok, rc, lines = verify(b, f, floor, tuple(a.allow_drop), a.grew.strip())
    if rc == 0 and a.cap and words(f) > a.cap:
        rc = 2
        lines.append(f"REJECTED: {words(f)} words, the cap is {a.cap}, counted on the whole text as a reader sees it. "
                     "Cut a frame or a repeated word, never a fact: write it again from the fact list, one plain "
                     "sentence per fact.")
    print(lines[-1] if a.quiet else "\n".join(lines))
    if rc != 0:
        return rc
    if a.grew.strip():
        print(f"grew on the owner's ask: {a.grew.strip()}. Say this in your reply.")
    elif floor < set_floor:
        print(f"floor lowered to {floor:g}: {(a.reason or '').strip() or 'no reason given'}. Say this in your reply.")
    return 0


RECEIPT_NAME = re.compile(r"^[0-9a-f]{64}\.json$")


def prune_receipts(store, days: int, keep=None, now: float | None = None) -> int:
    """Delete receipts (<sha256>.json) and worklist marks in store older than days, by mtime.
    Never the keep file, never anything else in the folder. Returns how many went."""
    if days <= 0:
        return 0
    cutoff = (time.time() if now is None else now) - days * 86400
    store = pathlib.Path(store)
    keep = pathlib.Path(keep).resolve() if keep else None
    gone = 0
    for folder, pat in ((store, RECEIPT_NAME), (store / "worklist", re.compile(r"\.json$"))):
        if not folder.is_dir():
            continue
        for f in folder.iterdir():
            if not (f.is_file() and pat.search(f.name)) or (keep and f.resolve() == keep):
                continue
            try:
                if f.stat().st_mtime < cutoff:
                    f.unlink()
                    gone += 1
            except OSError:
                pass
    return gone


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
