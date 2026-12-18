---
description: "Prepare for an upcoming conversation: what to raise, ask and watch for with one person or one meeting, from their stakeholder file, recent decisions and digests. Read-only; /brief runs it a day before each 1:1 when set. Use for /prep, \"prep my 1:1 with X\", \"prep the exec review\", \"what should I raise with X\", \"before I meet X\"."
---
# /prep: brief before a conversation

Read-only, except its own draft in § Draft mode. After the meeting, run [`/ingest`](./ingest.md) on the notes. Brain root: see [`load.md`](./load.md).

Input: a person (`/prep <first-last>`), a meeting name, or a meeting type (`/prep 1:1 <name>`). Several attendees: list them or give the meeting name.

## Steps

1. **Load.** Read this command's lessons file if it exists (its Skill rules row, else `<brain>/.claude/commands/lessons/prep.md`). Per attendee: `knowledge/org/stakeholders/<first-last>.md` and their line in `knowledge/org/team.md`. A 1:1: also read [`core/templates/one-on-one.md`](../../core/templates/one-on-one.md) now, since its prep lines set what steps 2 to 4 pull. No stakeholder file: say so and offer one from [`core/templates/stakeholder.md`](../../core/templates/stakeholder.md); in draft mode, note it in the draft and go on.
2. **Last touch.** Find the latest digest with them: `grep -ril "<name>" knowledge/org/meetings/ knowledge/users/voc/calls/`. Note its date.
3. **What changed since.** Decisions in `decisions/INDEX.md` dated after the last touch that touch their area or concerns. Hypotheses where their judgment matters. `knowledge/strategy.md` § Open tensions that cross their concerns.
4. **What is owed.** Items in `knowledge/org/waiting-on-owner.md` that they asked for, or that need them.
   - A meeting with a customer or partner: their rows in [`knowledge/gtm/accounts.md`](../../knowledge/gtm/accounts.md) (tier, value, stage) and every open row for their account in [`knowledge/gtm/promises.md`](../../knowledge/gtm/promises.md) § Open, quote and due date as written. No company: skip
5. **Draft the prep.** The meeting's goal is what the owner says they want from it, never pieced together from the invite, the asker's message or past decisions; none given: ask once (draft mode: a "goal: not given" line). For a 1:1, use the [`core/templates/one-on-one.md`](../../core/templates/one-on-one.md) shape. Otherwise, in this order:
   - What they are still waiting on, and the worry they raised last that nobody answered, with dates
   - What the owner owes them, with a date or an explicit drop; for a customer, each open promise to their account, past due first
   - Decisions since the last touch that affect them
   - 3 to 5 questions or talking points, each tied to a file and naming it. Drop any already asked where it would be asked ([`core/rules/how-to-work.md`](../../core/rules/how-to-work.md) § Look before you ask). The template's standing talking points (feedback, what the team needs) are not among them: leave them out unless the owner asks for the full agenda
   - One flag if a high-influence person's stakeholder file shows `## Last contact` 3+ weeks ago
6. **Hand it over** in the chat. Save it to `drafts/YYYY-MM-DD-prep-<slug>.md` only if the owner asks, or in draft mode.

## Draft mode

[`/brief`](./brief.md) runs `/prep 1:1 <name>` for each of tomorrow's 1:1s when PERSONAL.md § Cadence settings says `1:1 prep: day before`. Then:
- Save to `drafts/YYYY-MM-DD-prep-<first-last>.md`, dated the day of the 1:1, and return its path; `/brief` links it
- That file exists already: return its path and stop
- Ask nothing; a gap is a line in the draft, such as "no stakeholder file"
- Unattended (a scheduled run): the same; nobody reads the chat, so the file is the output

## Limits

- Motives and style are interpretations: say so and link the source
- Career and personal talks: warm talking points only; never a file of evidence about a person
- Never send an agenda, invite or message (COMPANY.md § Write gates)
- Never read `self/` unless the owner asks: search only the folders the steps name, never `grep -r` or `ls -R` from the brain root, which reads `self/`

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/prep.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
