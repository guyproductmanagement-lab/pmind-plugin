#!/usr/bin/env python3
"""The brain's scoreboard of rules, checks and lessons, and the monthly prune list.

Usage:
  scores.py score [--brain DIR] [--out PATH] [--json] [--months 3] [--today YYYY-MM-DD]
  scores.py score --check [--brain DIR] [--out PATH] [--today YYYY-MM-DD]
  scores.py prune [--brain DIR] [--out PATH] [--months 3] [--today YYYY-MM-DD]

score writes the scoreboard, default knowledge/org/scores.md: a summary of counts per verdict, then
one table per kind (item | uses | helpful | harmful | last used | verdict), worst first:
  Pattern checks   each check id of the merged check library (checks.json next to brain.config.json,
                   else built from the layers): fires in the fire logs, last fire, answers
  Rule files       every .md under core/rules/, .claude/rules/, <person layer>/rules/ and config
                   rulesRoots: loads, the context mod's `loader` fire lines whose detail is the file
  Rule items       each `## ` item with a `Recurred:` line: its correction dates
  Lessons          every lessons file (§ Skill rules Lessons file cells in COMPANY.md and PERSONAL.md,
                   core/skills/*/lessons.md, <layer>/skills/*/lessons.md, .claude/commands/lessons/*.md):
                   `<date> | <step> | <what> | <rule> | count N [helpful H harmful M] [last D] [in skill]`;
                   a line with only `count N` has helpful and harmful unknown (blank); a file of free
                   bullets is listed as "unscored format, N bullets"
  Stress checks    the stress run logs (§ Skill rules Run log cells of the stress rows, and
                   core/skills/stress/runs.md): runs per type; per check, the optional trailing field
                   `checks <n>:kept|dropped,...` (kept is helpful, dropped is harmful)
--check writes nothing: exit 1 when the scoreboard is missing or its Generated date is older than
CHECK_MAX_DAYS days. --json also prints the scores as JSON.

prune runs score (so it writes the scoreboard too), then drafts/<today>-prune.md: one ranked list,
harmful, stale, unused, near-duplicate rule lines (near_dup.py), dead cites (check_cites.py), ready to
promote; each line is what | evidence | proposed action. It moves, archives and deletes nothing: the
owner picks, and archiving follows .claude/rules/drafts-and-archiving.md.

Fire logs: the configured fires dir (config fires.dir, relative to the brain root, else
<brain>/.pm-brain/mod-fires; the same as ship.py resolve_fires) and <claude dir>/mod-fires (older
lines and other mods write there), the <YYYY-MM>.jsonl files of the last --months months. Identical
lines are counted once. Both line shapes are read: {date, mod, check, answer, ...} and the older
{ts, mod, check, result}.

Verdicts, worst first (thresholds are the constants below):
  harmful       a lesson with harmful >= 1 and harmful >= helpful; a stress check dropped in the
                last HARMFUL_STREAK runs that name it
  stale         used, but not in the last N days (PERSONAL.md § Cadence settings `Prune stale after:
                <N> days`, default STALE_DAYS); a lesson at count 1, older than LESSON_STALE_DAYS
                days, not in skill
  unused        measurable, its tier running, no use in the window; a stress check named in none of
                the last UNUSED_RUNS runs that carry the checks field
  promote       a lesson at count 2 or more, harmful 0 or blank, not in skill
  healthy
  not measured  with the reason: tier not running (every tier's mod is off in enabledPlugins), the
                fire log covers fewer than MIN_COVERAGE_DAYS days, loads on index or judgment only,
                no checks field yet, mod state unknown (no readable settings.json)
Nothing is ever called dead. A malformed line is skipped and counted in the summary.

Exit 0 on success, 1 on --check failing, 2 on bad arguments. Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "checks"))

import startup  # noqa: E402  (section, field, front matter, rules roots: one reader of each)

STALE_DAYS = 60          # PERSONAL.md § Cadence settings "Prune stale after: <N> days" overrides
LESSON_STALE_DAYS = 90   # a count-1 lesson not in skill, older than this, is stale
MIN_COVERAGE_DAYS = 30   # zero uses count as unused only when the fire log covers this many days
HARMFUL_STREAK = 3       # a stress check dropped in this many runs in a row is harmful
UNUSED_RUNS = 5          # a stress check that found nothing in this many runs is unused
CHECK_MAX_DAYS = 35      # score --check fails on a scoreboard older than this
DEFAULT_MONTHS = 3
NEAR_DUP_MAX = 20        # near-duplicate pairs listed in the prune list; the rest are counted
SCORES_REL = "knowledge/org/scores.md"
FIRES_DEFAULT = ".pm-brain/mod-fires"
CONFIG_NAME = "brain.config.json"
VERDICTS = ("harmful", "stale", "unused", "promote", "healthy", "not measured")
# Where each check-library tier runs (core/scripts/checks/SCHEMA.md): None is a script, run on call.
TIER_MODS = {"ship": None, "send": "gate", "reply": "reply-check", "ask": "reply-check"}
CHECK_MODS = {"ship", "artifact-gate", "gate", "reply-check"}
LOADER = ("context", "loader")
ENDING = "Nothing moved. The owner picks; archiving follows .claude/rules/drafts-and-archiving.md."

DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
LESSON = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|")
RUN = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([^|]+?)\s*\|")
CHECKS_FIELD = re.compile(r"^checks\s+(.+)$", re.I)
CHECK_MARK = re.compile(r"^([A-Za-z]*\d+)\s*:\s*(kept|dropped)$", re.I)
NUMBERED = re.compile(r"^\s*(?:-\s*)?([A-Z]{0,3}\d+)\.\s+\S")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PLACEHOLDER = re.compile(r"^<[^>]*>$")
GENERATED = re.compile(r"Generated (\d{4}-\d{2}-\d{2})")


class Usage(Exception):
    pass


# ---------- small readers ----------

def read(p) -> str:
    try:
        return pathlib.Path(p).read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def day(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def rel(p: pathlib.Path, brain: pathlib.Path) -> str:
    try:
        return p.resolve().relative_to(brain.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def no_comments(text: str) -> str:
    """The text with HTML comments blanked, line numbers kept."""
    return COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text.replace("\r\n", "\n"))


def cell_path(cell: str):
    """The path in a table cell: the first backticked value, else the text before a space; None when blank,
    a placeholder or none."""
    c = (cell or "").strip()
    m = re.search(r"`([^`]+)`", c)
    v = (m.group(1) if m else c.split(" (")[0].split(", ")[0]).strip()
    if not v or PLACEHOLDER.match(v) or re.match(r"none\b", v, re.I) or "<" in v:
        return None
    return v


def table(body: str) -> list[dict]:
    """The rows of the first markdown table in a section body, keyed by lower-case header."""
    rows, head = [], None
    for line in body.split("\n"):
        s = line.strip()
        if not s.startswith("|"):
            if head is not None and rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if head is None:
            head = [c.lower() for c in cells]
        elif all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        else:
            rows.append(dict(zip(head, cells)))
    return rows


def cut(s: str, n: int = 80) -> str:
    s = " ".join(str(s).split()).replace("\u2014", ",")
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


# ---------- the brain ----------

class Brain:
    def __init__(self, root: pathlib.Path, today: dt.date, months: int, claude_dir: pathlib.Path):
        self.root, self.today, self.months, self.claude_dir = root, today, months, claude_dir
        self.skips: dict[str, int] = {}
        self.notes: list[str] = []
        self.config_path = root / CONFIG_NAME if (root / CONFIG_NAME).is_file() else None
        try:
            self.config = json.loads(read(self.config_path)) if self.config_path else {}
        except ValueError:
            self.config, self.config_path = {}, None
            self.notes.append(f"{CONFIG_NAME} is not valid JSON: read as empty")
        layers = self.config.get("layers") if isinstance(self.config.get("layers"), dict) else {}
        self.person = str(layers.get("person") or "personal").strip("/")
        self.company = str(layers.get("company") or "company").strip("/")
        self.personal_md = read(root / self.person / "PERSONAL.md")
        self.company_md = read(root / self.company / "COMPANY.md")
        self.stale_days = self.stale_setting()
        y, m = today.year, today.month - (months - 1)
        while m < 1:
            y, m = y - 1, m + 12
        self.start = dt.date(y, m, 1)

    def skip(self, what: str, n: int = 1) -> None:
        self.skips[what] = self.skips.get(what, 0) + n

    def stale_setting(self) -> int:
        v = startup.field(startup.section(self.personal_md, "Cadence settings"), "Prune stale after")
        m = re.match(r"\s*(\d+)", v)
        return int(m.group(1)) if m else STALE_DAYS

    def skill_rows(self) -> list[dict]:
        out = []
        for text in (self.company_md, self.personal_md):
            for r in table(startup.section(text, "Skill rules")):
                if cell_path(r.get("skill", "")) is None:
                    continue
                out.append(r)
        return out

    def age(self, d) -> int | None:
        return (self.today - d).days if d else None


# ---------- fire logs ----------

def fires_dirs(b: Brain) -> list[pathlib.Path]:
    d = str(((b.config.get("fires") or {}) if isinstance(b.config.get("fires"), dict) else {}).get("dir") or "")
    if d.startswith("~/") or d.startswith("~\\") or d == "~":
        import claude_config
        p = claude_config.home_folder() / d[2:]
    else:
        p = pathlib.Path(d) if d else b.root / FIRES_DEFAULT
        if not p.is_absolute():
            p = b.root / p
    out = []
    for q in (p, b.claude_dir / "mod-fires"):
        if q.resolve() not in [o.resolve() for o in out]:
            out.append(q)
    return out


def read_fires(b: Brain) -> tuple[list[dict], dict]:
    seen, out = set(), []
    stats = {"dirs": [], "files": 0, "lines": 0, "duplicates": 0}
    for d in fires_dirs(b):
        stats["dirs"].append(d.as_posix())
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.jsonl")):
            m = re.fullmatch(r"(\d{4})-(\d{2})\.jsonl", f.name)
            if not m or dt.date(int(m.group(1)), int(m.group(2)), 1) < b.start:
                continue
            stats["files"] += 1
            for line in read(f).split("\n"):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    if not isinstance(raw, dict):
                        raise ValueError
                    when = day(raw.get("date") or raw.get("ts"))
                    if when is None or not isinstance(raw.get("check"), str) or not isinstance(raw.get("mod"), str):
                        raise ValueError
                except ValueError:
                    b.skip("fire lines")
                    continue
                key = json.dumps(raw, sort_keys=True, ensure_ascii=False)
                if key in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(key)
                if when < b.start:
                    continue
                stats["lines"] += 1
                detail = str(raw.get("detail") or "").replace("\\", "/")
                out.append({"date": when, "mod": raw["mod"], "check": raw["check"],
                            "answer": str(raw.get("answer") or raw.get("result") or ""), "detail": detail})
    return out, stats


def first_line(fires, mod: str, check: str | None = None):
    ds = [f["date"] for f in fires if f["mod"] == mod and (check is None or f["check"] == check)]
    return min(ds) if ds else None


def plugins(b: Brain):
    """enabledPlugins from <claude dir>/settings.json, or None when there is none to read."""
    try:
        data = json.loads((b.claude_dir / "settings.json").read_text("utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    ep = data.get("enabledPlugins") if isinstance(data, dict) else None
    return ep if isinstance(ep, dict) else {}


def mod_on(ep, mod: str):
    """True or False for a mod in enabledPlugins (absent is off); None when the settings were unreadable."""
    if ep is None:
        return None
    return any(k.split("@")[0] == mod and v is True for k, v in ep.items())


# ---------- verdict helpers ----------

def item(section, name, uses="", helpful="", harmful="", last=None, verdict="healthy", where="", why="", action=""):
    return {"section": section, "item": name, "uses": uses, "helpful": helpful, "harmful": harmful,
            "last": last.isoformat() if isinstance(last, dt.date) else (last or ""), "verdict": verdict,
            "where": where, "why": why, "action": action}


def use_verdict(b: Brain, n: int, last, covered_from, on, what: str):
    """Verdict for an item measured by uses in the fire log."""
    if on is None:
        return "not measured (mod state unknown: no readable settings.json)"
    if on is False:
        return "not measured (tier not running)"
    if n:
        return "stale" if b.age(last) > b.stale_days else "healthy"
    days = b.age(covered_from) if covered_from else 0
    if days < MIN_COVERAGE_DAYS:
        return f"not measured ({what} log covers {days} days)"
    return "unused"


def base(verdict: str) -> str:
    return verdict.split(" (")[0]


# ---------- the five kinds ----------

def check_rows(b: Brain) -> list[dict]:
    if b.config_path is None:
        b.notes.append("no brain.config.json: no pattern checks read")
        return []
    import lib
    f = b.config_path.parent / "checks.json"
    try:
        if f.is_file():
            return lib.load_checks(f)
        import export
        _c, rows, _p, _b = export.build(b.config_path)
        return rows
    except Exception as err:  # noqa: BLE001
        b.notes.append(f"check library not read: {err}")
        return []


def score_checks(b: Brain, fires, ep) -> list[dict]:
    tiers: dict[str, set] = {}
    for r in check_rows(b):
        if isinstance(r, dict) and isinstance(r.get("id"), str):
            tiers.setdefault(r["id"], set()).update((r.get("tiers") or {}).keys())
    out = []
    for cid in sorted(tiers):
        hits = [f for f in fires if f["check"] == cid and f["mod"] in CHECK_MODS]
        answers: dict[str, int] = {}
        for h in hits:
            answers[h["answer"] or "?"] = answers.get(h["answer"] or "?", 0) + 1
        last = max((h["date"] for h in hits), default=None)
        states, starts = [], []
        for t in sorted(tiers[cid]):
            mod = TIER_MODS.get(t)
            states.append(True if mod is None else mod_on(ep, mod))
            if mod is None:
                starts.append(first_line(fires, "ship"))
            elif states[-1]:
                starts.append(first_line(fires, mod))
        on = True if True in states else (None if None in states else False)
        starts = [s for s in starts if s]
        verdict = use_verdict(b, len(hits), last, min(starts) if starts else None, on, "fire")
        uses = str(len(hits)) + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(answers.items())) + ")" if answers else "")
        out.append(item("Pattern checks", f"{cid} ({', '.join(sorted(tiers[cid]))})", uses, last=last,
                        verdict=verdict, where="checks.json",
                        why=f"{len(hits)} fires since {b.start}, last {last or 'none'}",
                        action="archive the row verbatim, or keep"))
    return out


def rules_files(b: Brain) -> list[pathlib.Path]:
    roots = ["core/rules", ".claude/rules", f"{b.person}/rules", *startup.rules_roots(b.config)]
    seen, out = set(), []
    for r in roots:
        d = b.root / r
        if not d.is_dir():
            continue
        for f in sorted(d.rglob("*.md")):
            parts = {p.lower() for p in f.relative_to(b.root).parts}
            if parts & {"archive", "node_modules", ".git"} or f.resolve() in seen:
                continue
            seen.add(f.resolve())
            out.append(f)
    return out


def score_rule_files(b: Brain, fires, ep) -> list[dict]:
    loaded_roots = startup.rules_roots(b.config)
    loads: dict[str, list] = {}
    for f in fires:
        if (f["mod"], f["check"]) == LOADER and f["detail"]:
            d = f["detail"]
            root = b.root.as_posix().rstrip("/") + "/"
            if d.lower().startswith(root.lower()):
                d = d[len(root):]
            loads.setdefault(d.lower(), []).append(f["date"])
    since = first_line(fires, *LOADER)
    on = mod_on(ep, LOADER[0])
    out = []
    for f in rules_files(b):
        r = rel(f, b.root)
        fm = startup.front_matter(read(f))
        globs = [g for g in ((fm[0].get("loads_on") or []) + (fm[0].get("paths") or [])) if g.lower() != "index"] if fm else []
        under = any(r == x or r.startswith(x.rstrip("/") + "/") for x in loaded_roots)
        ds = loads.get(r.lower(), [])
        last = max(ds, default=None)
        if not under:
            v = "not measured (outside the rules roots the loader reads)"
        elif not globs:
            v = "not measured by loads (loads on index or judgment only)"
        else:
            v = use_verdict(b, len(ds), last, since, on, "loader")
        out.append(item("Rule files", r, str(len(ds)) if under and globs else "", last=last, verdict=v, where=r,
                        why=f"{len(ds)} loads since {b.start}, last {last or 'none'}",
                        action="archive verbatim, or keep"))
    return out


def score_rule_items(b: Brain) -> list[dict]:
    out = []
    for f in rules_files(b):
        r = rel(f, b.root)
        heading, hline, found = "", 0, {}
        for n, line in enumerate(no_comments(read(f)).split("\n"), 1):
            h = re.match(r"^#{2,4}\s+(.+?)\s*$", line)
            if h:
                heading, hline = h.group(1), n
                continue
            if not line.startswith("Recurred:"):
                continue
            ds = {d for d in DATE.findall(line) if day(d)}
            if not ds:
                b.skip("Recurred lines")
                continue
            found.setdefault((heading or "(top)", hline or n), set()).update(ds)
        for (heading, hline), ds in found.items():
            ds = sorted(ds)
            word = "correction" if len(ds) == 1 else "corrections"
            out.append(item("Rule items", f"{r} § {heading}", f"{len(ds)} {word}", last=ds[-1],
                            verdict="not measured (corrections, not uses)", where=f"{r}:{hline}",
                            why=f"recurred {len(ds)} times, last {ds[-1]}"))
    return out


def lessons_files(b: Brain) -> list[pathlib.Path]:
    found = []
    for r in b.skill_rows():
        p = cell_path(r.get("lessons file", ""))
        if p:
            found.append(b.root / p)
    for pat in ("core/skills/*/lessons.md", f"{b.person}/skills/*/lessons.md",
                f"{b.company}/skills/*/lessons.md", ".claude/commands/lessons/*.md"):
        found += sorted(b.root.glob(pat))
    seen, out = set(), []
    for f in found:
        if f.is_file() and f.resolve() not in seen:
            seen.add(f.resolve())
            out.append(f)
    return out


def num(rx: str, s: str):
    m = re.search(rx, s, re.I)
    return int(m.group(1)) if m else None


def score_lessons(b: Brain) -> list[dict]:
    out = []
    for f in lessons_files(b):
        r = rel(f, b.root)
        lines = no_comments(read(f)).split("\n")
        scored, bullets = 0, 0
        for n, line in enumerate(lines, 1):
            if re.match(r"^\s*[-*]\s+\S", line):
                bullets += 1
            if not LESSON.match(line):
                continue
            cells = [c.strip() for c in line.split("|")]
            tail = cells[-1] if cells else ""
            count = num(r"\bcount\s+(\d+)", tail)
            if len(cells) < 5 or count is None:
                b.skip("lesson lines")
                continue
            scored += 1
            helpful, harmful = num(r"\bhelpful\s+(\d+)", tail), num(r"\bharmful\s+(\d+)", tail)
            lm = re.search(r"\blast\s+(\d{4}-\d{2}-\d{2})", tail, re.I)
            when, last = day(cells[0]), day(lm.group(1)) if lm else None
            in_skill = bool(re.search(r"\bin skill\b", tail, re.I))
            rule = cells[3] if len(cells) > 3 else ""
            ev = (f"count {count}, helpful {'?' if helpful is None else helpful}, harmful "
                  f"{'?' if harmful is None else harmful}, dated {cells[0]}" + (", in skill" if in_skill else ""))
            if harmful is not None and harmful >= 1 and harmful >= (helpful or 0):
                v, act = "harmful", "take it out of its step if promoted, or archive the lesson verbatim (owner's word)"
            elif last and (helpful or 0) > 0 and b.age(last) > b.stale_days:
                v, act = "stale", "archive verbatim, or keep"
            elif count == 1 and not in_skill and when and b.age(when) > LESSON_STALE_DAYS:
                v, act = "stale", "archive verbatim, or keep"
            elif count >= 2 and not harmful and not in_skill:
                v, act = "promote", f"promote into step {cut(cells[1], 30)}"
            else:
                v, act = "healthy", "keep"
            out.append(item("Lessons", f"{r}:{n} {cut(rule, 70)}", str(count),
                            "" if helpful is None else str(helpful), "" if harmful is None else str(harmful),
                            last or when, v, f"{r}:{n}", ev, act))
        if not scored:
            out.append(item("Lessons", r, verdict=f"not measured (unscored format, {bullets} bullets)", where=r,
                            why=f"no scored lesson line, {bullets} bullets"))
    return out


def stress_inputs(b: Brain):
    """(run log files, {type: checks file}) from the stress rows of § Skill rules and the engine defaults."""
    logs, files = [], {}
    for r in b.skill_rows():
        if cell_path(r.get("skill", "")) != "stress":
            continue
        kind = cell_path(r.get("kind", ""))
        log = cell_path(r.get("run log", ""))
        if log:
            logs.append(b.root / log)
        chk = cell_path(r.get("checks file", ""))
        if kind and chk:
            files[kind] = chk
    for f in sorted((b.root / "core/skills/stress/checks").glob("*.md")):
        files.setdefault(f.stem, None)
    for r in b.skill_rows():
        if cell_path(r.get("skill", "")) == "stress" and cell_path(r.get("kind", "")):
            files.setdefault(cell_path(r.get("kind", "")), None)
    logs.append(b.root / "core/skills/stress/runs.md")
    out, seen = [], set()
    for p in logs:
        if p.is_file() and p.resolve() not in seen:
            seen.add(p.resolve())
            out.append(p)
    return out, files


def check_ids(path: pathlib.Path) -> dict[str, str]:
    ids = {}
    for line in no_comments(read(path)).split("\n"):
        m = NUMBERED.match(line)
        if m and m.group(1) not in ids:
            ids[m.group(1)] = cut(line.split(".", 1)[1], 60)
    return ids


def score_stress(b: Brain) -> list[dict]:
    logs, files = stress_inputs(b)
    runs: dict[str, list] = {}
    seen = set()
    for log in logs:
        for line in no_comments(read(log)).split("\n"):
            m = RUN.match(line)
            if not m or line.count("|") < 5:
                continue
            if line.strip() in seen:
                continue
            seen.add(line.strip())
            marks = None
            last_cell = line.split("|")[-1].strip()
            cm = CHECKS_FIELD.match(last_cell)
            if cm:
                marks = {}
                for part in re.split(r"\s*,\s*", cm.group(1).strip()):
                    pm = CHECK_MARK.match(part.strip())
                    if not pm:
                        b.skip("stress checks fields")
                        marks = None
                        break
                    marks[pm.group(1)] = pm.group(2).lower()
            runs.setdefault(m.group(2), []).append((day(m.group(1)), marks))
    out = []
    for kind in sorted(set(runs) | set(files)):
        cf = files.get(kind) or f"core/skills/stress/checks/{kind}.md"
        ks = sorted(runs.get(kind, []), key=lambda x: x[0] or dt.date.min)
        marked = [x for x in ks if x[1] is not None]
        last_run = ks[-1][0] if ks else None
        if not marked:
            out.append(item("Stress checks", f"{cf} (type {kind}, all checks)", f"{len(ks)} runs", last=last_run,
                            verdict=f"not measured (no checks field in {len(ks)} runs)", where=cf,
                            why=f"{len(ks)} runs, none with a checks field"))
            continue
        ids = check_ids(b.root / cf)
        for x in marked:
            for k in x[1]:
                ids.setdefault(k, "")
        for cid, text in ids.items():
            seq = [(d, mk[cid]) for d, mk in marked if cid in mk]
            kept = sum(1 for _d, s in seq if s == "kept")
            dropped = len(seq) - kept
            last = seq[-1][0] if seq else None
            recent = [mk for _d, mk in marked[-UNUSED_RUNS:]]
            if len(seq) >= HARMFUL_STREAK and all(s == "dropped" for _d, s in seq[-HARMFUL_STREAK:]):
                v, act = "harmful", "archive the check verbatim, or rewrite it"
            elif len(marked) >= UNUSED_RUNS and not any(cid in mk for mk in recent):
                v, act = "unused", "archive the check verbatim, or keep (ask the owner once)"
            elif seq and b.age(last) > b.stale_days:
                v, act = "stale", "archive verbatim, or keep"
            elif not seq:
                v, act = f"not measured ({len(marked)} runs with the checks field)", ""
            else:
                v, act = "healthy", "keep"
            out.append(item("Stress checks", f"{cf} #{cid} {text}".rstrip(), str(len(seq)), str(kept), str(dropped),
                            last, v, cf, f"{len(marked)} of {len(ks)} {kind} runs carry the field; kept {kept}, "
                            f"dropped {dropped}, last {last or 'none'}", act))
    return out


# ---------- score ----------

SECTIONS = ("Pattern checks", "Rule files", "Rule items", "Lessons", "Stress checks")


def rank(it: dict) -> tuple:
    v = base(it["verdict"])
    order = VERDICTS.index(v) if v in VERDICTS else len(VERDICTS)
    try:
        uses = -int(str(it["uses"]).split()[0])
    except (ValueError, IndexError):
        uses = 0
    natural = [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", it["item"])]
    return (order, uses, natural)


def score(b: Brain) -> dict:
    fires, stats = read_fires(b)
    ep = plugins(b)
    if ep is None:
        b.notes.append(f"no readable {b.claude_dir.as_posix()}/settings.json: mod tiers not measured")
    items = (score_checks(b, fires, ep) + score_rule_files(b, fires, ep) + score_rule_items(b)
             + score_lessons(b) + score_stress(b))
    by = {s: sorted([i for i in items if i["section"] == s], key=rank) for s in SECTIONS}
    counts = {v: sum(1 for i in items if base(i["verdict"]) == v) for v in VERDICTS}
    return {"today": b.today.isoformat(), "since": b.start.isoformat(), "stale_days": b.stale_days,
            "fires": stats, "skips": dict(b.skips), "notes": list(b.notes), "counts": counts, "sections": by}


def esc(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render(res: dict) -> str:
    c, f = res["counts"], res["fires"]
    skips = ", ".join(f"{k} {v}" for k, v in sorted(res["skips"].items())) or "none"
    out = [f"# Scores", "",
           f"Generated {res['today']} by `core/scripts/scores.py score`. Do not edit by hand; run the script again.",
           f"Window: fire logs since {res['since']}; stale after {res['stale_days']} days. Verdicts and their "
           "rules: the script's docstring. Nothing here is ever called dead.", "",
           f"- Harmful {c['harmful']}, stale {c['stale']}",
           f"- Unused {c['unused']}, promote {c['promote']}",
           f"- Healthy {c['healthy']}, not measured {c['not measured']}",
           f"- Fire lines read {f['lines']} from {f['files']} files, {f['duplicates']} duplicates counted once",
           f"- Malformed lines skipped: {skips}"]
    for n in res["notes"]:
        out.append(f"- Note: {n}")
    for s in SECTIONS:
        rows = res["sections"][s]
        out += ["", f"## {s}", ""]
        if not rows:
            out.append("None found.")
            continue
        out += ["| Item | Uses | Helpful | Harmful | Last used | Verdict |", "| --- | --- | --- | --- | --- | --- |"]
        out += [f"| {esc(i['item'])} | {esc(i['uses'])} | {esc(i['helpful'])} | {esc(i['harmful'])} | "
                f"{esc(i['last'])} | {esc(i['verdict'])} |" for i in rows]
    return "\n".join(out) + "\n"


# ---------- prune ----------

def run_tool(args, cwd) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", *args], cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    return p.returncode, p.stdout


def near_dups(b: Brain) -> tuple[list, str]:
    try:
        code, text = run_tool([str(HERE / "near_dup.py"), str(b.root), "--exclude", "editions"], b.root)
    except Exception as err:  # noqa: BLE001
        return [], f"near_dup.py failed: {err}"
    if code != 0:
        return [], f"near_dup.py exited {code}"
    pairs = []
    for line in text.split("\n"):
        m = re.match(r"^\s*([0-9.]+)\s+(\S+?):(\d+)\s+(\S+?):(\d+)\s*$", line)
        if m:
            pairs.append((float(m.group(1)), m.group(2), int(m.group(3)), m.group(4), int(m.group(5))))
    return pairs, ""


def dead_cites(b: Brain) -> tuple[list, str]:
    runs = [(".", [b.root / "core/scripts/check_cites-ignore.txt", b.root / "check_cites-ignore.txt"], "")]
    for layer in (b.company, b.person):
        if (b.root / layer).is_dir():
            runs.append((layer, [b.root / "check_cites-ignore.txt", b.root / layer / "check_cites-ignore.txt"], layer + "/"))
    tool = HERE / "check_cites.py"
    if not tool.is_file():
        return [], "check_cites.py not found"
    out, notes = [], []
    for root, ignores, prefix in runs:
        args = [str(tool), root] + (["--repo-root", "."] if root != "." else [])
        for ig in ignores:
            if ig.is_file():
                args += ["--ignore", str(ig)]
        try:
            code, text = run_tool(args, b.root)
        except Exception as err:  # noqa: BLE001
            notes.append(f"check_cites.py on {root} failed: {err}")
            continue
        if code not in (0, 1, 4):
            notes.append(f"check_cites.py on {root} exited {code}")
            continue
        for line in text.split("\n"):
            m = re.match(r"^(\S+?):(\d+): (\w+): (.+)$", line)
            if m:
                out.append((prefix + m.group(1), int(m.group(2)), m.group(3), m.group(4).strip()))
    return out, "; ".join(notes)


def merge_target(a: str, c: str) -> tuple[str, str]:
    """(keep, point) for a near-duplicate pair: an engine file under core/ is canonical."""
    return (c, a) if c.startswith("core/") and not a.startswith("core/") else (a, c)


def prune_text(b: Brain, res: dict) -> str:
    lines = []

    def add(what, evidence, action):
        lines.append(f"{len(lines) + 1}. {what} | {evidence} | {action}")

    items = [i for s in SECTIONS for i in res["sections"][s]]
    for v in ("harmful", "stale", "unused"):
        for i in sorted([i for i in items if base(i["verdict"]) == v], key=rank):
            add(f"{v}: {i['section']}: {i['item']}", f"{i['why']}; {i['where']}", i["action"] or "keep")
    pairs, note1 = near_dups(b)
    for score_, fa, la, fc, lc in pairs[:NEAR_DUP_MAX]:
        keep, point = merge_target(fa, fc)
        add(f"near-duplicate: {fa}:{la} and {fc}:{lc}", f"Jaccard {score_:.2f}",
            f"merge into {keep}; {point} points to it")
    cites, note2 = dead_cites(b)
    for f, n, kind, target in cites:
        add(f"dead cite: {f}:{n}", f"{kind}: {cut(target, 80)}", "fix cite")
    for i in sorted([i for i in items if base(i["verdict"]) == "promote"], key=rank):
        add(f"promote: {i['item']}", f"{i['why']}; {i['where']}", i["action"])
    head = [f"# Prune candidates {b.today.isoformat()}", "",
            f"From `core/scripts/scores.py prune`, scoreboard {SCORES_REL} of the same run. Ranked: harmful, stale, "
            "unused, near-duplicates, dead cites, ready to promote. Each line: what | evidence | proposed action.", ""]
    extra = []
    if len(pairs) > NEAR_DUP_MAX:
        extra.append(f"{len(pairs) - NEAR_DUP_MAX} more near-duplicate pairs: run core/scripts/near_dup.py.")
    for n in (note1, note2):
        if n:
            extra.append(f"Not read: {n}.")
    body = lines or ["No candidates."]
    return "\n".join(head + body + ([""] + extra if extra else []) + ["", ENDING]) + "\n"


# ---------- main ----------

def write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def parse(argv):
    ap = argparse.ArgumentParser(prog="scores.py", description="The brain's rule and check scoreboard and prune list.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("score", "prune"):
        p = sub.add_parser(name)
        p.add_argument("--brain", default=str(HERE.parents[1]))
        p.add_argument("--out")
        p.add_argument("--months", type=int, default=DEFAULT_MONTHS)
        p.add_argument("--today")
        p.add_argument("--claude-dir", help="where settings.json and mod-fires live (default: the Claude config folder)")
        if name == "score":
            p.add_argument("--json", action="store_true")
            p.add_argument("--check", action="store_true")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    try:
        a = parse(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 2 if e.code not in (0, None) else 0
    try:
        brain = pathlib.Path(a.brain).expanduser().resolve()
        if not brain.is_dir():
            raise Usage(f"--brain {a.brain}: not a folder")
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
        if a.months < 1:
            raise Usage("--months must be 1 or more")
    except (Usage, ValueError) as err:
        print(f"scores.py: {err}", file=sys.stderr)
        return 2
    if a.claude_dir:
        cdir = pathlib.Path(a.claude_dir).expanduser()
    else:
        import claude_config
        cdir = claude_config.claude_dir()
    b = Brain(brain, today, a.months, cdir)
    scores_path = pathlib.Path(a.out) if (a.cmd == "score" and a.out) else brain / SCORES_REL
    if a.cmd == "score" and a.check:
        m = GENERATED.search(read(scores_path))
        d = day(m.group(1)) if m else None
        if d is None or (today - d).days > CHECK_MAX_DAYS:
            print(f"scores: {rel(scores_path, brain)} " + (f"is from {d}, over {CHECK_MAX_DAYS} days old" if d else "missing or has no Generated date")
                  + ": run core/scripts/scores.py score")
            return 1
        print(f"scores: {rel(scores_path, brain)} from {d}")
        return 0
    res = score(b)
    write(scores_path, render(res))
    c = res["counts"]
    summary = ", ".join(f"{v} {c[v]}" for v in VERDICTS)
    if a.cmd == "score":
        if a.json:
            print(json.dumps(res, indent=1, ensure_ascii=False))
        else:
            print(f"scores: {rel(scores_path, brain)}: {summary}")
        return 0
    prune_path = pathlib.Path(a.out) if a.out else brain / "drafts" / f"{today.isoformat()}-prune.md"
    text = prune_text(b, res)
    write(prune_path, text)
    n = sum(1 for line in text.split("\n") if re.match(r"^\d+\. ", line))
    print(f"scores: {rel(scores_path, brain)}: {summary}\nprune: {rel(prune_path, brain)}: {n} candidates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
