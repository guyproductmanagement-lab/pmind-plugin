"""The check library's Python reader: checks.json rows in, hits out (core/scripts/checks/SCHEMA.md).

core/mods/shared/checks.ts is the TS twin; core/scripts/checks/parity.py proves both give the same hits.
Every value comes from the rows and brain.config.json; this file holds no pattern of its own.
Python 3.9+, standard library only.
"""
from __future__ import annotations

import json, pathlib, re

PLACES = {"reply": {"block", "warn"}, "ask": {"warn"}, "ship": {"block", "warn", "report"},
          "send": {"block", "ask", "warn"}}
MATCHES = {"pattern", "words", "absent", "logic", "code"}
SCOPES = {"text", "nocode", "prose", "plain", "bullets"}
LOGIC_NAMES = {"bulletWords"}
REGEX_FIELDS = ("unlessLine", "whenPrompt", "unlessPrompt", "whenTool", "unlessTool")
MATCH_CUT = 80

FENCE_OPEN = re.compile(r"^[ \t]*(```|~~~)", re.A)
INLINE_CODE = re.compile(r"`[^`\n]*`", re.A)
QUOTE_LINE = re.compile(r"^[ \t]*>", re.A)
DOUBLE_QUOTED = re.compile("\"[^\"\\n]*\"|\u201c[^\u201d\\n]*\u201d", re.A)
SINGLE_QUOTED = re.compile(r"(^|[ \t\r\f\v(])'[^'\n]+'(?=[ \t\r\f\v.,;:!?)]|$)", re.A)
BULLET = re.compile(r"^[ \t]*(?:[*+-]|[0-9]+[.)])[ \t]+", re.A)
WORD = re.compile(r"[^ \t\n\r\f\v]+")
ESCAPE = re.compile(r"([\\^$.|?*+()\[\]{}])")


class RowError(ValueError):
    pass


def compile_rx(src: str, flags: str = "") -> re.Pattern:
    f = re.A
    if "i" in flags:
        f |= re.I
    return re.compile(src, f)


def escape(word: str) -> str:
    return ESCAPE.sub(r"\\\1", word)


def word_pattern(word: str) -> str:
    return f"(?<![A-Za-z0-9]){escape(word)}(?![A-Za-z0-9])"


def parse_rows(data) -> list[dict]:
    """The rows of a layer or merged checks.json, checked against the schema. Raises RowError."""
    rows = data.get("checks") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise RowError("checks.json: no checks list")
    seen = set()
    for n, row in enumerate(rows):
        where = f"row {n} ({row.get('id') if isinstance(row, dict) else '?'})"
        if not isinstance(row, dict):
            raise RowError(f"{where}: not an object")
        cid = row.get("id")
        if not isinstance(cid, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cid):
            raise RowError(f"{where}: id must be lower-kebab")
        key = (cid, row.get("group", ""))
        if key in seen:
            raise RowError(f"{where}: id and group {key} twice")
        seen.add(key)
        tiers = row.get("tiers")
        if not isinstance(tiers, dict) or not tiers:
            raise RowError(f"{where}: tiers missing")
        for place, answer in tiers.items():
            if place not in PLACES or answer not in PLACES[place]:
                raise RowError(f"{where}: tier {place}: {answer} not allowed")
        match = row.get("match")
        if match not in MATCHES:
            raise RowError(f"{where}: match {match!r} not allowed")
        flags = row.get("flags", "")
        if not isinstance(flags, str) or set(flags) - {"i", "u"}:
            raise RowError(f"{where}: flags may be i and u only")
        if match in ("pattern", "absent"):
            pats = row.get("patterns")
            if not isinstance(pats, list) or not pats or not all(isinstance(p, str) and p for p in pats):
                raise RowError(f"{where}: patterns missing")
            for p in pats:
                try:
                    compile_rx(p, flags)
                except re.error as err:
                    raise RowError(f"{where}: pattern {p!r}: {err}") from None
        if match == "words":
            words = row.get("words")
            cw = row.get("configWords")
            if not (isinstance(words, list) and words) and not isinstance(cw, str):
                raise RowError(f"{where}: words or configWords missing")
        if match == "logic" and row.get("logic") not in LOGIC_NAMES:
            raise RowError(f"{where}: logic {row.get('logic')!r} unknown")
        if match == "code" and not isinstance(row.get("in"), str):
            raise RowError(f"{where}: code row names no mod or script in `in`")
        if row.get("scope", "prose") not in SCOPES:
            raise RowError(f"{where}: scope {row.get('scope')!r} not allowed")
        for field in REGEX_FIELDS:
            if field in row:
                try:
                    compile_rx(row[field], flags)
                except (re.error, TypeError) as err:
                    raise RowError(f"{where}: {field}: {err}") from None
        if "minWords" in row and not isinstance(row["minWords"], int):
            raise RowError(f"{where}: minWords must be an int")
        for field in ("whenConfig", "unlessConfig"):
            if field not in row:
                continue
            wc = row[field]
            if not isinstance(wc, dict) or not wc or not all(
                    isinstance(k, str) and k and isinstance(v, list) and v and all(isinstance(x, str) for x in v)
                    for k, v in wc.items()):
                raise RowError(f"{where}: {field} maps a dotted config key to a list of values")
        for field in ("message", "source"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise RowError(f"{where}: {field} missing")
        rule = row.get("rule")
        if rule is not None and not isinstance(rule, str):
            raise RowError(f"{where}: rule must be a string or null")
        if rule is None and not isinstance(row.get("noHome"), str):
            raise RowError(f"{where}: a row with no rule says why in noHome")
    return rows


def load_checks(path) -> list[dict]:
    p = pathlib.Path(path)
    return parse_rows(json.loads(p.read_text("utf-8-sig")))


def checks_for(rows, place: str) -> list[dict]:
    return [r for r in rows if place in r.get("tiers", {})]


def rule_of(row: dict, config: dict | None = None):
    c = ((config or {}).get("checks") or {}).get(row["id"]) or {}
    rule = c.get("rule") if isinstance(c, dict) else None
    if isinstance(rule, str) and rule.strip():
        return rule.strip()
    return row.get("rule")


def fire_answer(answer: str) -> str:
    return "allow" if answer == "report" else answer


def _blank_fences(lines: list[str]) -> list[str]:
    out, marker = [], None
    for line in lines:
        if marker is None:
            m = FENCE_OPEN.match(line)
            if m:
                marker = m.group(1)
                out.append("")
                continue
            out.append(line)
        else:
            if re.fullmatch(r"[ \t]*" + re.escape(marker) + r"[ \t]*", line):
                marker = None
            out.append("")
    return out


def scoped_lines(text: str, scope: str = "prose") -> list[str]:
    """The text's lines for a scope, one per original line; a removed line is ''."""
    lines = text.split("\n")
    if scope == "text":
        return lines
    lines = [INLINE_CODE.sub(" ", l) for l in _blank_fences(lines)]
    if scope == "nocode":
        return lines
    lines = ["" if QUOTE_LINE.match(l) else l for l in lines]
    if scope == "plain":
        lines = [SINGLE_QUOTED.sub(r"\1 ", DOUBLE_QUOTED.sub(" ", l)) for l in lines]
    if scope == "bullets":
        lines = [l if BULLET.match(l) else "" for l in lines]
    return lines


def word_count(lines) -> int:
    return sum(len(WORD.findall(l)) for l in lines)


def _any_line(rx: re.Pattern, lines) -> bool:
    return any(rx.search(l) for l in lines)


def _config_path(config: dict | None, dotted: str) -> list[str]:
    cur = [config or {}]
    for part in dotted.split("."):
        nxt = []
        for c in cur:
            if isinstance(c, list):
                nxt += [x.get(part) for x in c if isinstance(x, dict)]
            elif isinstance(c, dict):
                nxt.append(c.get(part))
        cur = nxt
    out = []
    for c in cur:
        if isinstance(c, list):
            out += [x for x in c if isinstance(x, str) and x]
        elif isinstance(c, str) and c:
            out.append(c)
    return out


def config_value(config: dict | None, dotted: str):
    """The config value at a dotted key as a lower-case string ("true"/"false" for a bool), or None."""
    cur = config or {}
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    if isinstance(cur, bool):
        return "true" if cur else "false"
    if isinstance(cur, (int, float)):
        return str(cur)
    return cur.strip().lower() if isinstance(cur, str) and cur.strip() else None


def config_allows(row: dict, config: dict | None) -> bool:
    """False when the row's whenConfig names a value the config does not hold (a missing value never
    matches), or its unlessConfig names one it does hold (a missing value never matches either)."""
    for key, values in (row.get("whenConfig") or {}).items():
        if config_value(config, key) not in {v.lower() for v in values}:
            return False
    for key, values in (row.get("unlessConfig") or {}).items():
        if config_value(config, key) in {v.lower() for v in values}:
            return False
    return True


def _patterns(row: dict, config: dict | None) -> list[re.Pattern]:
    flags = row.get("flags", "")
    if row["match"] == "words":
        words = list(row.get("words") or []) + (_config_path(config, row["configWords"]) if row.get("configWords") else [])
        return [compile_rx(word_pattern(w), "i") for w in words]
    return [compile_rx(p, flags) for p in row.get("patterns", [])]


def _cut(s: str) -> str:
    return s if len(s) <= MATCH_CUT else s[: MATCH_CUT - 3] + "..."


def _bullet_words(row, lines, config):
    ceiling = (row.get("params") or {}).get("ceiling")
    if not isinstance(ceiling, int):
        ceiling = ((config or {}).get("writing") or {}).get("bulletCeiling")
    if not isinstance(ceiling, int):
        ceiling = 40
    if ceiling <= 0:  # 0 turns the ceiling off (PERSONAL.md § Tightening strength)
        return []
    out = []
    for n, l in enumerate(lines, 1):
        if not BULLET.match(l):
            continue
        k = len(WORD.findall(BULLET.sub("", l, count=1)))
        if k > ceiling:
            out.append((n, f"{k} words"))
    return out


LOGIC = {"bulletWords": _bullet_words}


def run_checks(rows, text: str, place: str, prompt: str | None = None, tools=(), config: dict | None = None):
    """Hits for one text at one place, in row order, then line order (SCHEMA.md § Hit)."""
    hits = []
    prompt_lines = scoped_lines(prompt, "nocode") if prompt is not None else None
    tools = list(tools or [])
    for row in rows:
        answer = row.get("tiers", {}).get(place)
        if answer is None or row["match"] == "code":
            continue
        if not config_allows(row, config):
            continue
        flags = row.get("flags", "")
        if "whenPrompt" in row and (prompt_lines is None or not _any_line(compile_rx(row["whenPrompt"], flags), prompt_lines)):
            continue
        if "unlessPrompt" in row and prompt_lines is not None and _any_line(compile_rx(row["unlessPrompt"], flags), prompt_lines):
            continue
        if "whenTool" in row and not _any_line(compile_rx(row["whenTool"], flags), tools):
            continue
        if "unlessTool" in row and _any_line(compile_rx(row["unlessTool"], flags), tools):
            continue
        lines = scoped_lines(text, row.get("scope", "prose"))
        if "unlessLine" in row:
            skip = compile_rx(row["unlessLine"], flags)
            lines = ["" if skip.search(l) else l for l in lines]
        if "minWords" in row and word_count(lines) <= row["minWords"]:
            continue
        found = []
        if row["match"] == "logic":
            found = LOGIC[row["logic"]](row, lines, config)
        else:
            pats = _patterns(row, config)
            any_hit = False
            for n, l in enumerate(lines, 1):
                for rx in pats:
                    m = rx.search(l)
                    if m:
                        any_hit = True
                        if row["match"] != "absent":
                            found.append((n, m.group(0)))
                        break
            if row["match"] == "absent" and not any_hit:
                found = [(0, "")]
        for n, m in found:
            m = _cut(m)
            hits.append({"id": row["id"], "group": row.get("group", ""), "place": place, "answer": answer,
                         "line": n, "match": m, "message": row["message"].replace("{match}", m),
                         "rule": rule_of(row, config)})
    return hits


def receipt_for(receipts_dir, sha: str):
    """The ship.py receipt for a sha (SCHEMA.md § Logic), or None."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        return None
    p = pathlib.Path(str(receipts_dir)).expanduser() / f"{sha}.json"
    try:
        data = json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("sha") == sha else None
