#!/usr/bin/env python3
"""Added claims: does every clause of a rewrite map to a clause of its source?

  deslop_claims.py <rewrite> <source> [<source>...]
  deslop_facts.py <rewrite> <source>...   runs this too, after the token check

The token check (deslop_facts.py) asks whether each number, name and date of the rewrite is in
some source. A rewrite can pass it and still say something new: "over 500 recipients" passes when
"500 emails per hour" is in the source. This check compares claims, clause by clause:

  1. Split both texts into clauses (sentences, bullets, table cells, and ; or : breaks).
  2. Map each rewrite clause to the source clauses that share the most content words with it.
  3. Inside that mapped source text, every one of these in the rewrite clause must be there too:
       number     the number, the comparator before it (over, under, at least, up to, more than)
                  and the noun after it: "over 500 recipients" needs "over 500 ... recipients"
       actor      I, me, my (a first person singular the source clause does not have), and we, us,
                  our when no source says we or team at all
       condition  if, unless, assuming, provided, when, until, once, as long as, in case
       qualifier  all, every, each, always, never, only, none, any, entire, everyone
     A rewrite clause that shares no content word with any source clause is unmapped.

No word floor: it runs on a two-line chat message as on a long doc. Each flag is an added claim to
cut, or to trace to a source line and pass that source too. Exit 0 clean, 1 an added claim, 3 usage.
"""
from __future__ import annotations

import pathlib
import re
import sys

STOP = set("""a an the and or but if of to in on at for by with from as is are was were be been being it its
this that these those there here then than so not no yes do does did done has have had will would can
could should may might must shall also just very really about into over under up down out off per via
which who whom whose what when where why how all any each every some most more less few many much such
only own same other both either neither nor too again further once our we us you your they them their
he she his her i me my mine ours yours theirs one two three four hey hi hello thanks everyone folks""".split())

CONDITION = {"if", "unless", "assuming", "provided", "when", "whenever", "until", "once", "as long as", "in case"}
COND_EQUIV = CONDITION  # any condition word in the mapped source covers a rewrite condition
QUALIFIER_GROUPS = [{"all", "every", "each", "entire", "everything"}, {"always"},
                    {"never", "none", "nobody", "nothing"}, {"only", "solely", "just"}, {"any", "anyone", "anything"}]
COMPARATORS = {"over", "under", "above", "below", "more than", "less than", "fewer than", "at least",
               "at most", "up to", "exceeding", "max", "maximum", "min", "minimum", "upto", "beyond", ">", "<",
               ">=", "<=", "around", "about", "approximately", "roughly", "nearly", "almost"}
I_WORDS = {"i", "me", "my", "mine", "i'm", "i've", "i'll", "i'd", "myself"}
WE_WORDS = {"we", "us", "our", "ours", "we're", "we've", "we'll", "we'd", "ourselves", "team"}

# Not claims: ticket ids, ISO dates, links and paths carry digits that are not numbers of a claim.
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
NOISE = re.compile(r"https?://\S+|\b[A-Z]{2,5}-\d{1,6}\b|\b\d{4}-\d{2}(?:-\d{2})?\b|(?:[\w.-]+/)+[\w-]+\.\w{1,5}\b"
                   r"|\b" + MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?\b(?:,?\s+\d{4})?", re.I)
TOKEN = re.compile(r"[<>]=?|\d[\d,]*(?:\.\d+)?|[a-z][a-z'’]*")
SPLIT = re.compile(r"(?<=[.!?;])\s+|\s+[\u2014\u2013]\s+|\s+-\s+|:\s+|\|")
MARKER = re.compile(r"^\s*(?:#{1,6}\s+|[-*+>]\s+|\d+[.)]\s+)*")


def tokens(text: str):
    text = NOISE.sub(" ", text).lower().replace("’", "'")
    return [t.replace(",", "") if t[0].isdigit() else t for t in TOKEN.findall(text)]


def stem(w: str) -> str:
    return w if w[0].isdigit() else w[:5]


def content(toks):
    return {stem(t) for t in toks if t[0].isdigit() or (len(t) >= 3 and t not in STOP)}


def clauses(text: str):
    """[(line_no, clause text, tokens)] with markdown markers and emphasis gone."""
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"[*_`]", "", MARKER.sub("", line))
        if set(line.strip()) <= set("-|: "):
            continue
        for part in SPLIT.split(line):
            toks = tokens(part)
            if toks:
                out.append((no, part.strip(), toks))
    return out


def phrases(toks, i, back=2):
    """The one- and two-word phrases ending right before position i."""
    out = set()
    for k in range(1, back + 1):
        if i - k >= 0:
            out.add(" ".join(toks[i - k:i]))
    return out


def numbers(toks):
    """[(value, comparator or None, unit or None)] for each number in a clause."""
    out = []
    for i, t in enumerate(toks):
        if not t[0].isdigit():
            continue
        comp = next((p for p in phrases(toks, i) if p in COMPARATORS), None)
        unit = toks[i + 1] if i + 1 < len(toks) and toks[i + 1][0].isalpha() and toks[i + 1] not in STOP else None
        out.append((t, comp, unit))
    return out


def has_number(src_toks, value, comp, unit):
    """(value found, comparator found, unit found) in the mapped source tokens."""
    found = comp_ok = unit_ok = False
    for i, t in enumerate(src_toks):
        if t != value:
            continue
        found = True
        if comp is None or any(p in COMPARATORS for p in phrases(src_toks, i, 3)):
            comp_ok = True
        if unit is None or stem(unit) in {stem(w) for w in src_toks[i + 1:i + 6]}:
            unit_ok = True
    return found, comp_ok, unit_ok


def multiword(toks, vocab):
    joined = " " + " ".join(toks) + " "
    return {w for w in vocab if f" {w} " in joined}


def check(rewrite: str, sources):
    """[(line_no, kind, item, clause)] for every added claim."""
    src = [c for s in sources for c in clauses(s)]
    src_content = [content(c[2]) for c in src]
    all_src = {t for c in src for t in c[2]}
    we_anywhere = bool(all_src & WE_WORDS)
    out = []
    for no, text, toks in clauses(rewrite):
        mine = content(toks)
        if not mine:
            continue
        overlaps = [len(mine & sc) for sc in src_content]
        best = max(overlaps, default=0)
        if best == 0 and len(mine) >= 2:
            out.append((no, "unmapped", text, text))
            continue
        if best == 0:
            continue
        mapped = [t for c, n in zip(src, overlaps) if n >= max(1, best / 2) for t in c[2]]
        mset = set(mapped)
        for value, comp, unit in numbers(toks):
            found, comp_ok, unit_ok = has_number(mapped, value, comp, unit)
            if not found:
                out.append((no, "number", value, text))
            elif not comp_ok:
                out.append((no, "range", f"{comp} {value}", text))
            elif not unit_ok:
                out.append((no, "number", f"{value} {unit}", text))
        mine_set = set(toks)
        for w in sorted(mine_set & I_WORDS):
            if not mset & I_WORDS:
                out.append((no, "actor", w, text))
                break
        if mine_set & (WE_WORDS - {"team"}) and not we_anywhere:
            out.append((no, "actor", sorted(mine_set & WE_WORDS)[0], text))
        conds = multiword(toks, CONDITION)
        if conds and not multiword(mapped, COND_EQUIV):
            out.append((no, "condition", sorted(conds)[0], text))
        for group in QUALIFIER_GROUPS:
            hit = mine_set & group
            if hit and not mset & group:
                out.append((no, "qualifier", sorted(hit)[0], text))
    return out


def report(rows, name: str):
    if not rows:
        return [f"CLAIMS CLEAN: every clause of {name} maps to a source clause, with no new number, range, "
                f"actor, condition or qualifier."]
    out = [f"ADDED CLAIMS in {name} ({len(rows)}):"]
    for no, kind, item, clause in rows:
        out.append(f"  line {no}  {kind}  \"{item}\"")
        out.append(f"      | {clause[:160]}")
    out.append("Fix each: cut the added part, or trace it to a source line and pass that source too. Then rerun.")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) < 2:
        print(__doc__)
        return 3
    try:
        rewrite = pathlib.Path(argv[0]).read_text("utf-8", "replace")
        srcs = [pathlib.Path(p).read_text("utf-8", "replace") for p in argv[1:]]
    except OSError as e:
        print(f"deslop_claims: {e}", file=sys.stderr)
        return 3
    rows = check(rewrite, srcs)
    print("\n".join(report(rows, argv[0])))
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
