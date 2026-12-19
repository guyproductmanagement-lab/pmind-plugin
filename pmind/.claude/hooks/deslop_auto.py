#!/usr/bin/env python3
"""Automatic de-slop: the owner never has to ask for /deslop.

Two hook events, one file. Python 3, standard library only. Silent unless PERSONAL.md § Writing taste
sets De-slop to always (read through brain.config.json `writing.deslop`, else the PERSONAL.md row;
the default is always, as in core/scripts/make_config.py DEFAULT_WRITING).

  deslop_auto.py prompt   UserPromptSubmit. An ask that makes text to send (write, draft or update a
                          post, message, email, PRD, doc, deck, status ...) gets one line of context:
                          write it to a file, run /deslop on it, show the final text only. Any other
                          prompt gets one line on reply style (his voice, short), never the full pass.
                          A prompt that names deslop, or asks for code or data, gets nothing; nor does
                          an ask for a message to an agent (a subagent, a stream, the coordinator).
  deslop_auto.py stop     Stop. Reads this turn from the transcript. When the turn wrote a prose file
                          that leaves the chat, or the prompt was a send ask, and no de-slop script ran
                          after the first such write, it blocks the stop once with the reason. A
                          second stop in the same turn (stop_hook_active) always passes: no loops.
                          A plain question (has "?", 60 words or fewer, no ask for length, code or a send)
                          whose last reply runs past 60 words is blocked once too, to send it shorter.

Scope of "leaves the chat": .md, .txt and .markdown files outside a brain's own folders (this brain, or
any folder above the file that holds AGENTS.md and core/, such as a worktree) (core/,
.claude/, personal/, knowledge/ except knowledge/product/specs/, decisions/, docs/, templates/,
local/, self/, source/, notes/, archive/) and outside any .claude/ or .git/ folder; drafts/ is in
scope. Code, data and config files are exempt. Files under 25 words are skipped.

Not outbound: text sent to another agent (SendMessage, an Agent or Task brief) and the lines the harness
injects as user entries (task notifications, system reminders). A turn that wrote no file and handed its
text to agents is never held.

Evidence that the pass ran: a Bash call that runs deslop.py or deslop_facts.py, or the deslop skill
or command, after the first in-scope write of the turn (for a send ask with no file: anywhere in
the turn).

Lengths in the two lines: the voice profile's measured sent texts (48 and 55 words) and line median (11 words)
when the brain has one; the fallback caps (80 words a message, 90 a doc section, 60 a reply) are set near them.

Exit 0 always; a block is JSON on stdout ({"decision": "block", "reason": ...}).
"""
import json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABEL = "[deslop-auto]"
MIN_WORDS = 25
PROSE_EXT = {".md", ".txt", ".markdown"}
SKIP_DIRS = ("core/", ".claude/", "personal/", "decisions/", "docs/", "templates/", "local/", "self/",
             "source/", "notes/", "archive/", ".pm-brain/")
SKIP_NAMES = {"INDEX.md", "README.md", "CHANGELOG.md", "CLAUDE.md", "AGENTS.md", "SKILL.md", "MEMORY.md"}

VERB = re.compile(r"\b(write|writ(e|ing)|draft|compose|prepare|create|make|update|rewrite|redo|reply|respond|"
                  r"answer|announce|send|turn)\b", re.I)
NOUN = re.compile(r"\b(post|posts|message|messages|msg|dm|e-?mail|emails|mail|note to|reply|response|"
                  r"announcement|status|prd|spec|section|doc|docs|document|brief|one-pager|memo|deck|slides?|"
                  r"ticket|issue text|changelog|release notes|newsletter|blurb|copy|linkedin|tweet|"
                  r"cover letter|recap|agenda|proposal|faq|description|summary|update)\b", re.I)
STRONG = re.compile(r"\b(post|message|e-?mail|dm|prd|deck|announcement|status|linkedin|newsletter|memo|"
                    r"release notes|changelog|cover letter)\b", re.I)
CODE = re.compile(r"\b(code|script|function|test|tests|regex|sql|query|json|yaml|config|class|bug|hook|"
                  r"commit|refactor|\w+\.(py|ts|js|sh|json|ya?ml|sql|toml|ps1))\b", re.I)
NAMED = re.compile(r"de-?slop|humani[sz]e", re.I)
SCRIPT = re.compile(r"deslop(_facts)?\.py")
LONG_ASK = re.compile(r"\b(explain|in detail|detailed|walk me through|step by step|in full|full list|list (all|every)|"
                      r"compare|pros and cons|plan|report|review|audit|summari[sz]e|elaborate|deep dive)\b", re.I)
REPLY_MAX = 60
# Text an agent writes to another agent (a brief, a SendMessage note) stays inside the session: never outbound.
AGENT_TOOLS = {"SendMessage", "Agent", "Task"}
AGENT_ASK = re.compile(r"\b(sub-?agents?|agents?|streams?|coordinator|forks?|workers?)\b", re.I)
# Lines the harness injects as user entries (a background task's notice, a reminder): not the owner's prompt.
INJECTED = re.compile(r"^\s*<(task-notification|system-reminder)\b")

SEND_LINE = (f"{LABEL} De-slop is always (PERSONAL.md § Writing taste): this ask makes text that leaves the chat. "
             "Write it to a file (the one named, else drafts/<date>-<slug>.md), then run /deslop on it "
             "(.claude/commands/deslop.md) in the owner's voice (personal/voice-profile.md when it exists) "
             "before you show it. Much shorter than your first draft, at the length of the owner's sent texts in the "
             "voice profile (else a message, post or status under 80 words, a doc section under 90), passed to the "
             "budget as --cap; keep every "
             "fact the reader needs, cut what they already know. "
             "Reply with the final text and at most one line after it (where it is saved, or a question only the "
             "owner can answer); no cut report, no check results, no list of what was left out. "
             "Pass the fact list to the budget too (--facts), so the cap never pushes a fact out.")
REPLY_LINE = (f"{LABEL} Reply in the owner's voice: the answer in the first sentence, then at most 2 short sentences "
              "of reason with the key facts, at most 45 words (a reply runs past what it feels like, so aim low) "
              "unless asked for more. Plain sentences, no headers, "
              "no bold, no closer.")


def mode():
    """always or on ask. An explicit PM_BRAIN_CONFIG or BRAIN_CONFIG file wins; then the PERSONAL.md row (the source
    of truth, which brain.config.json is generated from); then brain.config.json writing.deslop; else always.
    The row comes before the generated file because the file can be stale until make_config.py reruns
    (seen 2026-12-18: the row said always, the file still said on ask, and the hook stayed silent)."""
    def from_cfg(cfg):
        if cfg and Path(cfg).is_file():
            try:
                v = (json.loads(Path(cfg).read_text("utf-8")).get("writing") or {}).get("deslop")
            except (OSError, ValueError):
                v = None
            if v:
                return "on ask" if str(v).lower().startswith("on ask") else "always"
        return None
    for cfg in (os.environ.get("PM_BRAIN_CONFIG"), os.environ.get("BRAIN_CONFIG")):
        v = from_cfg(cfg)
        if v:
            return v
    try:
        for line in (ROOT / "personal" / "PERSONAL.md").read_text("utf-8").splitlines():
            if line.startswith("- De-slop:"):
                return "on ask" if line[len("- De-slop:"):].strip().lower().startswith("on ask") else "always"
    except OSError:
        pass
    return from_cfg(ROOT / "brain.config.json") or "always"


def is_send_ask(prompt):
    """An ask that makes text for someone else to read. Never one that names deslop or asks for code."""
    p = prompt or ""
    if NAMED.search(p) or not VERB.search(p) or not NOUN.search(p) or AGENT_ASK.search(p):
        return False
    return not CODE.search(p) or bool(STRONG.search(p))


def _brain_of(p):
    """The nearest folder above p that holds AGENTS.md and core/: the brain the file belongs to."""
    try:
        for d in Path(p).resolve().parents:
            if (d / "AGENTS.md").is_file() and (d / "core").is_dir():
                return d
    except OSError:
        pass
    return None


def in_scope(path, root=ROOT):
    """A prose file that leaves the chat: not code or data, not a brain engine or record file."""
    p = Path(path)
    if p.suffix.lower() not in PROSE_EXT or p.name in SKIP_NAMES or p.name.lower().startswith("lessons"):
        return False
    posix = p.as_posix()
    if "/.claude/" in posix or "/.git/" in posix:
        return False
    root = _brain_of(p) or root  # a brain copy or worktree elsewhere gets the same skips
    try:
        rel = p.resolve().relative_to(Path(root).resolve()).as_posix()
    except (ValueError, OSError):
        return True
    if rel.startswith("knowledge/"):
        return rel.startswith("knowledge/product/specs/")
    return not rel.startswith(SKIP_DIRS)


def _content(entry):
    m = entry.get("message") or {}
    c = m.get("content")
    return c if isinstance(c, list) else ([{"type": "text", "text": c}] if isinstance(c, str) else [])


def _prompt_text(entry):
    """The text of a real user prompt, or None for a tool result or meta line."""
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return None
    parts = _content(entry)
    if any(b.get("type") == "tool_result" for b in parts if isinstance(b, dict)):
        return None
    text = " ".join(b.get("text", "") for b in parts if isinstance(b, dict) and b.get("type") == "text")
    return None if INJECTED.match(text) else text


COMMAND = re.compile(r"<command-name>\s*(/?[^<\s]+)\s*</command-name>")
ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def typed(text):
    """What the owner typed. A slash command reaches the transcript wrapped in <command-message>,
    <command-name> and <command-args> tags, and the wrapper's own words ("message") read as a send ask
    (a /notes dictation was held for de-slop, r7-night open/item2); unwrapped it is "/name args", the
    prompt the UserPromptSubmit event saw."""
    m = COMMAND.search(text or "")
    if not m:
        return text
    a = ARGS.search(text)
    name = m.group(1) if m.group(1).startswith("/") else "/" + m.group(1)
    return f"{name} {a.group(1).strip() if a else ''}".strip()


def turn(entries):
    """(prompt, tool calls) of the last turn: the last real user prompt (as typed) and the calls after it."""
    start, prompt = 0, ""
    for i, e in enumerate(entries):
        t = _prompt_text(e)
        if t is not None:
            start, prompt = i, typed(t)
    calls = []
    for e in entries[start + 1:]:
        if e.get("type") != "assistant" or e.get("isSidechain"):
            continue
        for b in _content(e):
            if isinstance(b, dict) and b.get("type") == "tool_use":
                calls.append((b.get("name") or "", b.get("input") or {}))
    return prompt, calls


def _words(path):
    try:
        return len(Path(path).read_text("utf-8", errors="replace").split())
    except OSError:
        return 0


def _ran(name, inp):
    if name == "Bash" or name == "PowerShell":
        return bool(SCRIPT.search(str(inp.get("command", ""))))
    if name in ("Skill", "SlashCommand"):
        return "deslop" in json.dumps(inp).lower()
    return False


def last_reply(entries):
    """The text of the turn's last assistant message after its last tool call: what the owner reads."""
    text = []
    for e in entries:
        if _prompt_text(e) is not None:
            text = []
            continue
        if e.get("type") != "assistant" or e.get("isSidechain"):
            continue
        for b in _content(e):
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use":
                text = []
            elif b.get("type") == "text":
                text.append(b.get("text", ""))
    return "\n".join(text)


def reply_mode():
    """The reply-length check's Mode row in PERSONAL.md (| reply-length | Mode | `block` |); log when unset.
    Only block holds a long answer: a hook cannot replace a reply already shown, so a hold makes the owner read
    the long answer and then the short one (research R5; seen in the D3 live run)."""
    try:
        for line in (ROOT / "personal" / "PERSONAL.md").read_text("utf-8").splitlines():
            cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
            if len(cells) == 3 and cells[0] == "reply-length" and cells[1] == "Mode":
                return cells[2].lower()
    except OSError:
        pass
    return "log"


def reply_reason(prompt, entries):
    """A plain question answered past REPLY_MAX words: block once to cut it, only when reply-length Mode is block.
    Not for asks that want length."""
    if reply_mode() != "block":
        return None
    p = prompt or ""
    if "?" not in p or len(p.split()) > 60 or LONG_ASK.search(p) or CODE.search(p) or is_send_ask(p):
        return None
    n = len(last_reply(entries).split())
    if n <= REPLY_MAX:
        return None
    return (f"{LABEL} This answer is {n} words; a reply to a plain question stays under {REPLY_MAX} "
            "(AGENTS.md § De-slop, the banlist: every reply gets the baseline). Send it again shorter: the answer "
            "in the first sentence, at most 2 short sentences of reason with the key facts, no second paragraph, "
            "no follow-up suggestion or question. Nothing about this rewrite in the reply.")


def stop_reason(entries, root=ROOT):
    """Why this turn may not end yet, or None."""
    prompt, calls = turn(entries)
    if NAMED.search(prompt or ""):
        return None  # the owner asked for the pass by name: /deslop runs it, this hook stays out
    first, files = None, []
    for i, (name, inp) in enumerate(calls):
        path = inp.get("file_path") if name in ("Write", "Edit", "MultiEdit") else None
        if path and in_scope(path, root) and _words(path) >= MIN_WORDS:
            first = i if first is None else first
            if path not in files:
                files.append(path)
    # A slash command runs its own steps, as on the prompt event: its words are no send ask; a file it
    # writes still needs the pass.
    send = is_send_ask(prompt) and not prompt.lstrip().startswith("/")
    if first is None and not send:
        return reply_reason(prompt, entries)
    after = calls[first:] if first is not None else calls
    if any(_ran(n, i) for n, i in after):
        return None
    if first is None and any(n in AGENT_TOOLS for n, _ in calls):
        return None  # the turn's drafted text went to agents (a brief, a SendMessage note), not out of the chat
    if files:
        what = ", ".join(files)
        return (f"{LABEL} De-slop is always (PERSONAL.md § Writing taste): {what} leaves the chat and has not had "
                "the pass. Run /deslop on it now (.claude/commands/deslop.md), then show the final text only.")
    return (f"{LABEL} De-slop is always (PERSONAL.md § Writing taste): this turn drafted text to send with no "
            "de-slop pass. Save the final draft to drafts/<date>-<slug>.md, run /deslop on it "
            "(.claude/commands/deslop.md), then show the final text only.")


def read_jsonl(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def main(argv):
    event = argv[1] if len(argv) > 1 else ""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        payload = {}
    if mode() != "always":
        return 0
    if event == "prompt":
        prompt = payload.get("prompt") or ""
        if NAMED.search(prompt) or prompt.lstrip().startswith("/") or INJECTED.match(prompt):
            return 0
        if is_send_ask(prompt):
            line = SEND_LINE
        elif CODE.search(prompt):
            return 0
        else:
            line = REPLY_LINE
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": line}}))
        return 0
    if event == "stop":
        if payload.get("stop_hook_active"):
            return 0
        reason = stop_reason(read_jsonl(payload.get("transcript_path") or ""))
        if reason:
            print(json.dumps({"decision": "block", "reason": reason}))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
