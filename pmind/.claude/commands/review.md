---
description: "Weekly brain sweep: nine checks for stale knowledge, stale evidence, hypothesis and decision hygiene, stakeholder cadence, patterns ready to promote, archive candidates, customer promises due or done, launch watches due, and old drafts. Writes a dated report to drafts/ and fixes what is safe. Use for /review, \"weekly review\", \"weekly sweep\", \"what's gone stale\", \"anything I should know before deciding X\"."
---
# /review: the periodic sweep

The light weekly sweep. Not the whole-brain cleanup ([`brain-audit`](../../core/skills/brain-audit/SKILL.md)) and not the drift check against strategy ([`strategy-check`](../../core/skills/strategy-check/SKILL.md)). Brain root: see [`load.md`](./load.md).

Input: none, one check (`/review hypotheses`), or a decision in flight (`/review before the X decision`).

## Steps

1. **Load.** Read `lessons/review.md`, [the drift guide](../../docs/system-evolution.md) § Failure modes, `INDEX.md`, and the last report: `ls drafts/*-review.md | tail -1`.
2. **Run the checks.** Per check: the count, then the top item with its file.
   1. **Stale knowledge:** files linked from INDEX untouched 6+ weeks (`git log -1 --format=%cs -- <file>`)
   2. **Stale evidence:** a competitor file older than 60 days, an interview older than 90, a strategy assumption nobody rechecked this quarter
   3. **Hypotheses and decisions:** open hypotheses with no new evidence in 30+ days; promoted ones with no decision; pending decisions; any decision whose Reopen if condition has now happened
   4. **Stakeholder cadence:** high-influence people in `knowledge/org/stakeholders/` whose `## Last contact` date (written by `/ingest`) is 3+ weeks ago
   5. **Ready to promote:** a theme in 2+ digests in `knowledge/users/voc/calls/` not yet in `knowledge/users/insights.md`; two files saying the same thing
   6. **Archive candidates:** features shipped 90+ days ago, resolved hypotheses, old market notes
   7. **Promises to customers** (`knowledge/gtm/promises.md` § Open; no company: skip): open rows past due or due within 7 days (the same window as `/brief` and `whats-open`), with account, quote and due date; A row in State `shipped, still owed` is still owed whatever its due date: list it with "tell note to send" and the note's path, `drafts/YYYY-MM-DD-tell-<account>.md`, when the `release-notes` skill drafted one; rows whose linked ticket is done, each with a proposed close. Close a row only on a quoted source line; a done ticket alone is a proposal
   8. **Launch watches due:** files in `knowledge/product/launches/` (not `_SCHEMA.md`, not the post-launch reviews `*-review.md`) whose `Check on:` date is today or past and whose State is not checked; set State due and list it. Per file: the feature, the check date, the evidence count. /review does not draft the review: the item waits on the owner in `whats-open` as A (draft it now, `release-notes` § Launch watch, step W3) or B (extend the window). No company: skip
   9. **Old drafts:** files in `drafts/` (not `README.md`) 14+ days old (`git log -1 --format=%cs -- <file>`) with no inbound link from outside `drafts/` (`grep -rl <file name> --include=*.md . | grep -v '^./drafts/'`). Propose each for archive to `archive/drafts/` per [`.claude/rules/drafts-and-archiving.md`](../rules/drafts-and-archiving.md); promote what a draft alone holds first
   10. **Fix shipped:** `py -3 core/scripts/fix_shipped.py .` (`python3` on Mac and Linux) lists open themes in `knowledge/users/insights.md` that a feature at Stage rolling out, live or measuring links, heard on or before its Updated date. Per item: the theme, the feature, the date. Nothing closes on its own: the owner answers Closed (Status: retired), Still open or Wrong (a `- Checked YYYY-MM-DD:` line under the theme)
3. **Decision in flight.** When the owner names a decision, check 4 lists only people whose stakeholder file shows a stake in it, each with their `## Last contact` date. Other stale people go in a separate "not blocking this decision" list, or are left out.
4. **Drift on a promoted hypothesis or a decided decision:** name each contradicting signal, with its date and source link. Say both: the record was right on its evidence then, and the claim no longer matches now. Add an Evidence against row; never change the status or write a new decision this turn.
5. **Fix what is safe** per AGENTS.md § Ask vs act: links, last-touched dates, merging duplicate rows. Archiving a feature, deleting history and strategy edits wait for the owner's yes.
6. **Write the report** to `drafts/YYYY-MM-DD-review.md`: one section per check, counts, the top items, what was fixed, what changed since the last report.
7. **Report** in the chat: one line per check with its count and top item, then the owner's calls (AGENTS.md § Output style, owner calls).

## Limits

- Compression keeps dissent: a minority signal stays as its own row
- Archive moves files verbatim ([`core/rules/archiving.md`](../../core/rules/archiving.md)); nothing is deleted
- Skip `self/`
- A long report nobody reads is a failure mode: keep it to what needs a call

## Learn and improve

Lessons: `<brain>/.claude/commands/lessons/review.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md).
