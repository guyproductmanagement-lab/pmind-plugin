---
name: stress
description: >-
  Stress-test and adversarially review an artifact before it goes out, then fix what it finds. One loop for every artifact type, one checks file per type (prd, deck, changelog, analysis; add more), and the checks learn from every run and every owner correction. Use for "stress test", "adversarial" (any spelling), "devil's advocate", "check this PRD", "check the deck", "check the changelog", "check this analysis", "check the readout before I share it", "fix the holes", "work through the holes", and before any ticket-tool create or push of project text. Not for: auditing the whole brain (use brain-audit); checking decisions against the strategy (use strategy-check); checking that a KPI measures the right thing (use metrics).
---

# Stress test

Checks one thing: can the reader of this artifact act on it without coming back to the owner, and is every line true?

Worked example: [`examples.md`](./examples.md).

| Type | Reader | Checks file |
| --- | --- | --- |
| prd | the team lead who gets it, with nobody to ask | [`checks/prd.md`](./checks/prd.md) |
| deck | the person it is presented to, reading at a glance | [`checks/deck.md`](./checks/deck.md) |
| changelog | customer-facing teams first, then customers | [`checks/changelog.md`](./checks/changelog.md) |
| analysis | the person deciding on the number | [`checks/analysis.md`](./checks/analysis.md) |

The table lists the shipped types. Any `checks/<type>.md` is a type, and so is a Skill rules row for this skill whose Kind names the type and whose Checks file cell gives its checks file (an owner type kept outside `checks/`): a new type is a new checks file with the same sections (Reader checks, Fact checks, Owner's rulings, Proposed, Not checks) naming its reader at the top, with no edit to this file (`checks/` is the owner's; this file is the engine's). Run log for every type: the run log in its Skill rules row, else [`runs.md`](./runs.md).

Never test whether the work is worth building or whether customers want it.

## Steps

1. **Load.** Read the Skill rules row for the type ([`../_learn.md`](../_learn.md) § Where a skill's files live): its rules folder, its lessons file, then its checks file in full. No row: `lessons.md` next to this file and `checks/<type>.md`. Readers come from COMPANY.md § People and roles ("Reader of"). A rules-folder line that refines a step here applies on top of the step; one that contradicts a step goes to the owner as an owner call, in the form PERSONAL.md § Replies sets.
2. **New sources first.** If the checks file names a source of checks (retros, past corrections), read anything new since its "Last read" date and fold it in under `## Proposed` (step 9).
3. **Get the artifact live.** Ticket tool: the project or epic, its documents, milestones, issues or stories. Slides: the text of every slide. File: read it. The live text beats any brain draft.
4. **Two agents, one message, both background.** Paste the checks into each.
   - Reader agent (`audit`): the artifact text only. Brief below.
   - Fact agent (`research`): the artifact plus every source it cites. Brief below.
   - Quotes: when the artifact quotes a customer or participant, run `py -3 core/scripts/quote_check.py <artifact file> [--source <transcript>]` (`python3` on Mac and Linux; live text to a scratch file first) and give the fact agent its table. Every NOT FOUND, and every PARAPHRASE not marked "paraphrase" on its line, is a fact hole
5. **Filter.** Re-read every quoted line against the live text; drop holes whose quote does not match. Drop every hole on a line in an Open questions section (any heading named Open questions, any case): that section holds open questions by design. Drop every hole on a line that matches a line of a cited source or a source the run was given word for word (case and punctuation aside): the line says what the source says, so a reader or fact agent's wish for more detail there is not a hole. Get both lists with `py -3 core/scripts/stress_exempt.py <artifact file> <each source file>` (`python3` on Mac and Linux; save live text to a scratch file first) and drop every hole whose quoted line it prints. List both kinds of drop in the report's dropped list. Drop holes that break a ruling in the checks file. Drop holes the owner already ruled on for this artifact: `grep -n "<artifact id>" <run log>`. For a prd, drop holes about how the team builds something; that is the team's call. For a deck, drop every hole in a section owned by others (deck.md § Owned by others, the rows whose Kinds cell is `all`, the default, or names this deck's kind).
6. **Report the gaps first**, one line each in plain words (bullets per PERSONAL.md § Writing taste, Bare lines), ranked by how long each would block the reader. Check numbers and the dropped list come after, short. Two artifacts in one run are two threads: report and ask each on its own, never hold one behind the other.
7. **Fix**, once the owner says fix, or at once for the brain's own lines when PERSONAL.md § Autonomy setting is act and tell; the reply then names that row and its value
   - Sort every hole: the owner's to decide, or fixable from a source
   - Every fix answers a hole by its check number or id; a new format is not a fix. Under act and tell too: a problem seen while fixing goes in the report as a new hole, not an edit
   - A hole that conflicts with a done ticket gets "match what is built" as an option, marked as needing no code change
   - Rate every proposed change: does it make the artifact clearer for the reader, yes or no, and why. Drop the no's before asking or applying
   - Lines the brain wrote: fix from a source. A fix that needs a fact nobody has is a cut, never a guess.
   - Lines the owner or a teammate wrote: never edit. Flag it as an owner call, in the form PERSONAL.md § Replies sets.
   - A fix never makes an item longer, unless the reader cannot act without the added words
   - A too-wide claim is narrowed to the true scope its source holds ("two-way sync with Google Calendar; Outlook sync is one-way"), never fixed by cutting the item that makes it untrue. A fix never removes a true fact to make a line pass
   - Before proposing a replaced line, read the lines around it, so two sentences in a row do not open the same way
   - Do all work that needs no answer first. Ask the decisions as owner calls in the timing and form PERSONAL.md § Replies sets (default all together at the end; core/rules/writing.md § Output style), each option shown as the exact line it puts in the artifact.
   - Compare the fixed text line by line with the live text; put back any fact, reason or example the rewrite lost
   - Claims check: a fresh `audit` agent that did not write the text traces every kept claim to a source, carried lines as well as new ones. Unbacked lines go to a "cut, confirm?" list; unbacked lines the owner wrote are flagged, never cut.
   - Run `/deslop` on the fixed text when PERSONAL.md § Writing taste sets De-slop to always (the default); on ask: only when the owner asks. It never undoes a fix made for the reader (a restated line, an added setup step): when a cut and the reader's understanding clash, the reader wins.
   - More than 3 lines changed: re-run the fact agent, then the reader agent, on the changed lines. Stop after 3 rounds; list what is left.
8. **Receipt and push.** Before any write to a gated system (COMPANY.md § Write gates), the exact final text needs its own run with result `pass`. Every run logs one receipt line in the run log, format in [`runs.md`](./runs.md) § Line format: `<date> | <type> | <id> | sha256 <first 12> | <pass or holes open n> | <outcome> | checks <n>:<kept or dropped>,...`, the last field listing every check that found something and whether its finding was kept or dropped (step 9 reads it); get the hash with `sha256sum` (macOS: `shasum -a 256`) on the file. Result `pass` only when no hole is left open on that text; one hole open is `holes open 1`, and the write waits.
   - Issue text cut from a PRD that passed (`/tickets`) needs no run of its own: it carries the PRD's pass, and gets `/deslop` (when the De-slop row says always) and `core/scripts/ship.py --kind ticket` instead. An issue that adds a line the PRD does not hold goes back here first
   - A `prd` run with result `pass` on a `drafts/` file: `git mv` it to `knowledge/product/specs/<slug>.md`, bytes unchanged, and point the feature file's PRD line at it (`knowledge/product/specs/_SCHEMA.md`)
   - Show the full final text with changed lines marked. Write only on the owner's yes, then re-read the live artifact. Ticket fields (bullet marker, priority, team, labels) come from COMPANY.md § Ticket defaults, with the bullet marker falling back to PERSONAL.md § Writing taste; a field set nowhere is left unset, never filled with the tool's default or a guess. Only the re-read counts as proof. After 2 failed saves, stop and tell the owner.
9. **Learn, same turn.**
   - A hole the owner accepts: log it as kept
   - A hole the owner rejects: log it as dropped with their words. If they reject the check itself, move it to `## Not checks` with their words and date.
   - A check the owner names, or a miss the owner caught: add it under `## Reader checks` or `## Fact checks` (prd: `## Template checks (T)` for a template rule) with their words and date as its source
   - A ruling the owner states about this kind of artifact: add it to `## Owner's rulings` so the agents stop flagging it
   - Checks from a retro or other new source wait under `## Proposed` until the owner keeps them
   - A check dropped in 3 runs in a row, or that found nothing in 5, read from the `checks` fields of the run log or from `knowledge/org/scores.md` as it stands (never rerun `core/scripts/scores.py` for it): ask the owner once whether to keep it
   - How-the-skill-runs lessons go to the lessons file, per [`../_learn.md`](../_learn.md)
10. **Commit the brain.**

## Reader brief

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write nothing.

You are <reader from the type table, or the reader its checks file names>. You got this <type> with no briefing and nobody to ask. Read only the text below.
For each check, answer pass, partial or fail, and quote the exact line that shows it (or "missing").
Then list every question you would have to ask before you could act on it.
Do not judge whether the work is worth doing. Do not flag anything listed under Owner's rulings.
Skip these sections, owned by others: <deck.md § Owned by others rows whose Kinds cell is all or this deck's kind, for a deck, else none>.

Checks:
<paste the checks file § Reader checks and § Owner's rulings>

Text:
<paste the artifact>

Output: check | pass/partial/fail | quote or "missing" | what you need instead (max 20 words)
Then: questions, one line each. Every hole, worst first; past 12, list the rest under "More", one line each.
```

## Fact brief

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write and post nothing. In any repo never stash, checkout, restore, reset or clean; read the remote default branch and name the commit.

Try to prove each line of the text wrong. Sources: <paths, ticket ids, channels, repo from COMPANY.md>.
Run every fact check below on every item. Do not flag anything listed under Owner's rulings.
Skip these sections, owned by others: <deck.md § Owned by others rows whose Kinds cell is all or this deck's kind, for a deck, else none>.

Checks:
<paste the checks file § Fact checks and § Owner's rulings>

Text:
<paste the artifact>

Output: check | item | what is wrong | evidence (quote and source) | fix. Every finding, worst first; past 12, list the rest under "More", one line each.
Then one line: items that passed every check.
```

## Type notes

### prd

- Template: [`../../templates/prd.md`](../../templates/prd.md), or the PRD row in COMPANY.md § Templates. The T checks in `checks/prd.md` run as a second set of rows after the reader checks. Text the owner already sent (a post, a handoff) goes in verbatim, with no template and no T checks.
- Loose mode, for a project built from the owner's own code or prototype, when the owner says so: no owner calls. Read the newest code first (the branch or worktree the owner names; repo in COMPANY.md § Work tools), answer every hole from the code and prototype, and apply each fix with a code cite. Holes the code cannot answer (a target number, a check with another team) stay open, one line each. Then a fresh `audit` agent that did not write the fixes checks each new line against the code (read the remote default branch, name the commit, cite path:line) before anything is shown. A push still needs the owner's yes.
- Batch or subagent runs write holes to the brain, not to chat: one findings file per artifact at `drafts/<date>-<topic>-stress/<id>-<slug>.md`, plus a `README.md` table (artifact, reader, hole count). Run `/deslop` on each file before the run reports done when PERSONAL.md § Writing taste sets De-slop to always (the default); on ask: only when the owner asks. The report names any file that did not pass.
- Before drafting any fix: search the ticket tool across every team, never one, for the project name and its short forms, plus every issue inside the project. Build on what is there, in its text and format; never start a parallel draft. Saying "no ticket" names every place searched.
- Open engineering or product questions go in an Open questions section at the end. A task moved there says which step it blocks. When the owner answers one, remove it in the same edit. Propose issues only when the owner asks; use [`/tickets`](../../../.claude/commands/tickets.md).
- Mark the hole decided in the run log. When COMPANY.md § Paths has a Recommendation log row, also log the call there: date, question, the brain's pick, the owner's pick, match yes or no, the owner's words.

### deck

- Two forms. A slides-tool deck (Google Slides): read it masked, text fields only (slide ids, element ids, text runs); a full read is too large. A markdown deck (`core/templates/kinds/deck.md` § The markdown deck, for PowerPoint, Keynote or no slides tool): read the file; a slide is its `## ` heading, cited by number and title.
- Any deck shown to a reader, including the review deck held once per planning period (period length in COMPANY.md § Quarter dates; none means no recurring deck).
- Skip every section in deck.md § Owned by others whose Kinds cell is `all` (the default) or names this deck's kind: no fixes, no flags, no sync to the ticket tool.
- Before rewriting a slide line, read its ticket-tool project and the brain notes on it. Rewrite a flagged line in place; never rename the slide or move the content instead.
- Slides-tool deck: re-read the slide live right before each replace, and scope every replace to its slide ids. A replace that changes 0 means the owner edited the slide: re-read and report, never force. Markdown deck: edit the line in the file; a file changed since the read is re-read first.
- Slides-tool deck: after any text growth, render a thumbnail and check for overlap; fix by moving elements, never by cutting facts. Markdown deck: no thumbnail; the layout check is `core/scripts/ship.py` (slide count), and overlap is checked after the owner pastes it.
- One slide type gets one look: a background or style change on one slide of a type (cover, section divider) goes on every slide of that type in the same pass, copied from the model deck's slide of that type (deck.md § Kinds).
- A deck line that disagrees with the ticket tool gets one BEFORE and AFTER per item for the owner to approve.
- A deck change that changes a ticket-tool project changes the project in the same turn, to the same scope, and the other way round; each side's write still waits on the owner's yes (step 8).
- Recurring review decks only: after the change table, one line per line you are not sure of (slide, line, why: no source, ticket tool against the owner's word, guessed). Other decks get no doubt list.

### changelog

- Runs after the `release-notes` skill. The fact agent also gets the release-notes review file.
- A fix never makes an item longer: cut a false claim instead of qualifying it, and keep each line's conditions and scope words. Two exceptions: a setup step a customer cannot follow without the added words, and a too-wide claim, which is narrowed to what shipped ("Outlook sync is one-way"), never fixed by dropping the item that made it too wide.
- Any line changed: re-run the fact agent, then the reader agent. After the first full round, re-test only the changed lines.
- Owner's-voice pass on the final post, after the last round: compare it with the voice examples (PERSONAL.md § Writing taste) and the last post the owner sent; keep their sent words where they still work, rewrite agent wording into theirs, and list each line changed for voice.

### analysis

- A data pull, KPI readout, experiment or flag readout, or the story under a dashboard. Runs after `data-pull` (or the `metrics` readout); the fact agent also gets the pull folder (README, query or request files, raw output) and the KPI file in `knowledge/metrics/`
- Never edit a number by hand. A number that fails a fact check goes back to `data-pull` and is pulled again; the fix here is the text around it, or a cut
- The report ends on the verdict line in `checks/analysis.md` § Verdict: Ready to share, Share with caveats, or Needs revision

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Listed every hole and asked "which first" | Step 7: work first, then ask in the timing PERSONAL.md § Replies sets (default all together at the end) |
| Retro checks went straight into Checks; the owner dropped a third of them | Step 9: they wait under Proposed |
| A push went out on a run of an older draft | Step 8: sha receipt per tested text |
| "A passing run" had no meaning: the run log held no result | Step 8 and `runs.md` § Line format: a result field, `pass` or `holes open <n>` |
| Step 8 asked for a run on every final text, but `/tickets` only de-slopped issue text | Step 8: issue text from a passing PRD gets `/deslop` and the ticket ship check, not a new run |
| A rerun listed holes the owner ruled on the day before | Step 5: grep the run log first |
| Hard cuts made lines false | Step 7: every changed line goes back to the fact agent |
| Review rounds kept finding new nitpicks | Step 7: stop after 3 rounds |
| Fixes the owner did not need went to them as asks | Step 7: rate each change for clarity, drop the no's |
| A replace overwrote a slide the owner had just edited | Type notes, deck: re-read before each replace; 0 changes means stop |
| Fix rounds made changelog items longer | Type notes, changelog: a fix never adds words, except a setup step |
| A changelog fix cut Outlook from "all calendars sync both ways", dropping the shipped one-way limit | Step 7 and Type notes, changelog: narrow a too-wide claim to its true scope; never remove a fact to make a line pass |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). Step 9 owns what the checks say; the loop covers how the skill runs.
