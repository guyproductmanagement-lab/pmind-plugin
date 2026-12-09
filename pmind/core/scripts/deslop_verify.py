#!/usr/bin/env python3
"""Guard for a tightening pass: prove the cut removed words and lost no facts.

Written after deslop.py was shown to cut 0.1% of a real file: the tightening has to
actually happen. The mechanical pass cannot do it, because shortening real prose means splitting a
bullet, dropping a restated subject, merging two sections. A regex that tries loses a number.

So a model does the cutting and THIS decides whether the cut was legitimate. That is the whole
design. The model has judgement and no discipline; this has discipline and no judgement.

WHAT IT CHECKS

1. FACTS SURVIVED. Every number, percentage, date, ticket id, proper name, URL, file path, code
   identifier and quoted string in the BEFORE text must still be in the AFTER text. This is the
   floor from AGENTS.md: "facts, numbers, names, tickets, meaning-changing caveats" are never cut.
   It is the same invariant that made the AGENTS.md banlist merge safe: extract the set before,
   diff it after, refuse on any loss.

2. IT ACTUALLY SHRANK. "A pass that does not shrink the text did not run." The floor is the owner's
   setting, PERSONAL.md § Tightening strength (config writing.floorPercent), 10% when unset: if another
   pass can still cut that share it was not tightened. --floor overrides it for one run. Measured on
   the prose only: > lines and double-quoted spans are verbatim and may not be cut, so they are
   left out of the count. Both counts print.

3. THE OWNER'S WORDS ARE UNTOUCHED. Any italic-quoted span, the brain's convention for quoting the owner, must
   survive byte for byte. "keep my text, always".

WHY A FACT SET AND NOT A DIFF
A diff says what changed. It cannot say whether what changed mattered. Dropping "in order to"
and dropping "1,204,318" are the same edit to a diff and opposite edits to this.

The check is deliberately one-directional. Facts may not LEAVE. New text is allowed, because a
split bullet repeats its subject. That asymmetry is why this cannot be a checksum.

RECEIPTS
This script writes none. core/scripts/ship.py writes the receipt the gate mod reads, after its own checks;
prune_receipts() below is the pruning it uses.

--allow-drop TEXT lets one fact go on purpose. Exact text, repeatable, listed in the output.
Use it for a name or fact the owner cut ("take out X"): the before file stays the text as it was, and
the cut passes by name. The default is unchanged: every other lost fact still rejects, and the owner's
quoted words never pass.

--grew "<the owner's ask>" accepts a text that grew because the owner asked for more ("add a line on X"): no
floor, the owner's ask goes in the output. Never pad the before file to fake a cut.

Exit: 0 passed, 1 a fact was lost or the owner's words changed, 2 it did not shrink enough, 3 usage error.
"""

from __future__ import annotations

import argparse, pathlib, re, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deslop_facts as F  # noqa: E402  - one rule for "is this capitalised word a name"
import deslop as D  # noqa: E402  - finds brain.config.json the same way for the writing settings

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
    # tabs only, never a newline (same as deslop_facts.MULTI). With \s+, "Globex Sync" ending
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
    rule as deslop_facts.py. A known name (knowledge/org/team.md) at a sentence start still counts.
    """
    if known is None:
        known = F.known_names()
    out = set()
    for m in NAME_RX.finditer(text):
        prefix = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
        run = m.group(0).strip()
        first = run.split()[0]
        if F.not_a_name(prefix, prefix, first, known):
            run = re.sub(r"^\S+\s+", "", run, count=1)
        if len(run.split()) >= 2:
            out.add(run)
    return out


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


def verify(before: str, after: str, floor: float = DEFAULT_FLOOR, allow_drop=(), grew: str = ""):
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
    w = D.config_writing(D.find_config(after_path, config_arg))
    try:
        v = float(w.get("floorPercent"))
        return v if v >= 0 else DEFAULT_FLOOR
    except (TypeError, ValueError):
        return DEFAULT_FLOOR


def main(argv=None):
    ap = argparse.ArgumentParser(description="Verify a tightening pass kept every fact.")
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
    a = ap.parse_args(argv)
    try:
        b = pathlib.Path(a.before).read_text("utf-8")
        f = pathlib.Path(a.after).read_text("utf-8")
    except OSError as e:
        print(f"deslop-verify: {e}", file=sys.stderr)
        return 3
    set_floor = configured_floor(a.after, a.config)
    floor = set_floor if a.floor is None else a.floor
    ok, rc, lines = verify(b, f, floor, tuple(a.allow_drop), a.grew.strip())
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
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
