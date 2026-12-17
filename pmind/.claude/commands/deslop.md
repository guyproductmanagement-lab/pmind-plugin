---
description: "Cut a file hard and strip the AI voice without losing a fact. Use for de-slop, deslop, tighten, \"make it shorter\", \"was this deslopped?\", and on drafts/ files a skill or subagent writes when PERSONAL.md § Writing taste sets De-slop to always."
---
# /deslop

Make it shorter and make it sound like the owner. Both, always, without losing a fact.

Brain root: see [`load.md`](./load.md). Python: `python3` on Mac and Linux, `py -3` on Windows (`python3` there is often a stub that runs nothing).

## How to cut

- Words and missing facts: [`AGENTS.md`](../../AGENTS.md) § Output style; no audit or template terms either
- Tighten, keep the context: every line still makes sense alone to its reader
- Keep the input's form ([`AGENTS.md`](../../AGENTS.md) § Output style: match the format of a source document): prose stays prose, a list stays a list, a table stays a table, unless the owner asks otherwise. Strip the scaffolding (bold lead-in labels, headed blocks of fragments, a summary closer) and write what it held in the input's own form: labelled fragments in a chat message become sentences, never new bullets. Never turn sentences into bullets or bullets into a table to save words
- Clarity beats the floor when they conflict: pass `--floor N --reason "<why>"` and say why in the reply
- Chat and ticket text uses PERSONAL.md § Tightening strength, the chat and ticket floor row (default any cut: fewer words than before; 0: may cut nothing). The fact check still runs
- List every `[NEED SPECIFIC: ...]` for the owner before the final version; fill or cut each

## When the file is the owner's own text

Frozen text (PERSONAL.md § Frozen text) stays byte for byte. Only part of a file may change when the rest is frozen: cut that section alone, measure the floor on it, and run the fact check on the whole file (stage 4, section only).

If the owner asks you to edit their own document:

1. List their stock phrases from the original and count them; reuse them wherever one does the job
2. Match their formatting exactly: bold labels, bullet form, closers
3. Measure each wording change against their original, not an outside spec
4. Lines they wrote and did not ask to change stay as they are; spec-driven findings go to them as options

## The stages

**0. Their voice.** Read `personal/voice-examples.md` and, when one exists, the last text the owner sent of the same kind. Match register and sentence shape; never copy content or phrases. Run this again on the final text after every later rewrite of yours.

**1. Mechanical.** Keep the original first, one copy per file, then apply the meaning-safe rewrites (curly quotes, "in order to", chatbot tails; em dashes, bullet markers and bullet periods only as PERSONAL.md § Writing taste sets them, read from brain.config.json):

```bash
cp <file> /tmp/deslop-before-$(basename <file>)
python3 <brain>/core/scripts/deslop.py --write <file>
```

**2. Judged.** `python3 <brain>/core/scripts/deslop.py --worklist <file>` prints one record per item. Work it item by item:
- `long-bullet`: over the bullet ceiling. Split or cut
- `compound-bullet`: joined with ", and", ", so", ", which", ", because". Two bullets
- `multi-sentence-bullet`: one bullet, one sentence
- `vague-quantifier`, `vague-subject`: name the number or the thing, or write `[NEED SPECIFIC:...]`
- `bold-leadins` over five: a template is doing the thinking. Cut it

Then the fat pass. List every line that repeats another line, belongs to an option already dropped, explains what any company would know, or asks a question with guessed answers in it. Show cut or keep for each before cutting, per PERSONAL.md § Tightening strength, the `Fat pass:` row: `show the list first` (default, or no row) as written; `cut and name`: cut them and name only the lines cut. Lines the owner wrote need their yes either way.

Then cut what no rule sees: two sections on the same ground are one; a table and prose saying the same thing are the table.

**3. Read as the reader.** Name who reads it. Read every line as that person, first time. List each term they have not seen; fix it or gloss it once. Show the list.

**4. Verify.**

```bash
python3 <brain>/core/scripts/deslop_facts.py verify /tmp/deslop-before-$(basename <file>) <file>
```

- Exit 0: report per the `Report the cut:` row (AGENTS.md § Tightening is measured); 4b's result lines still go to the caller
- Exit 1: a fact or quoted line went missing. Restore it and cut elsewhere
- Exit 2: under the floor (PERSONAL.md § Tightening strength). Go again
- The owner asked to add content: `--grew "<the ask, in their words>"`
- The owner cut a fact on purpose: `--allow-drop "<exact text>"` for each one
- Chat or ticket text: add `--floor 0 --reason "chat or ticket text"`. No floor, no section call; the fact check still runs

**4a. Section only.** Frozen text (the owner's lines, a live ticket's before block, a finished section) drags a well-cut section under the floor, because the verifier measures the whole file. Measure the floor on the section, run the fact check on the whole file:

```bash
B=$(basename <file>); H="## <exact heading of the section that may change>"
section(){ awk -v h="$H" 'index($0,h)==1{on=1;print;next} on&&/^##? /{on=0} on' "$1"; }
section /tmp/deslop-before-$B > /tmp/deslop-section-before-$B
section <file> > /tmp/deslop-section-after-$B
python3 <brain>/core/scripts/deslop_facts.py verify /tmp/deslop-section-before-$B /tmp/deslop-section-after-$B
python3 <brain>/core/scripts/deslop_facts.py verify /tmp/deslop-before-$B <file> --floor 0 --reason "only $H may change; section cut <N>%"
```

- The section call must exit 0; its percent goes in `--reason` and in the reply
- Several sections may change: one section call each
- Never `--floor 0` without a passing section call, except chat or ticket text

**4b. Run by a subagent, or by a skill on its own output:** when the De-slop row (PERSONAL.md § Writing taste) is always, or the text is feature or marketing copy: stages 1 to 5 on every `drafts/` file the run wrote. The report ends with one result line per file: the path, the sha256 of its final bytes, the verifier's `words before -> after` line, and `CLEAN`, the rejects left, or "review skipped: under the short-text limit". No result line means the run is not done. A subagent that cannot spawn the stage 5 reviewer says so in that line, and the main session runs stage 5 before it shows or commits the file.

**5. Fresh review, on the final version.** Placeholders filled first. The added-fact check runs on every text, however short: it has no word floor. Under the short-text limit (PERSONAL.md § Tightening strength, the fresh-review row; 150 words when the row is missing), skip only the review agent.

Added-fact check: `python3 <brain>/core/scripts/deslop_facts.py <final file> /tmp/deslop-before-<basename> <each source the text cites>`. It compares claims, not tokens:
- Facts: every number, date, name, quote or link no source holds is listed
- Claims (`ADDED CLAIMS`, from `deslop_claims.py`): each clause of the final text must map to a clause of the original. A new qualifier ("all", "only"), number range ("over 500"), a number moved onto another noun, a new actor ("Omar and I"), a new condition ("if") or a clause with no source clause is an added claim, even when every token of it is in the original
- Then read the final text clause by clause against the original yourself: for each clause, name the original clause it says. A clause that says more than its original (a new verb or effect such as "delay sends", a new who, when or scope) is an added claim too. Cut the added part; a cut never adds meaning
- Fix each flag: cut it, trace it to a source and add that file, or turn it into `[NEED SPECIFIC:...]`. Rerun until exit 0

Then spawn an `audit` agent on the model PERSONAL.md § Tightening strength, the `Fresh review model:` row, names (default, or no row: any model other than the writer's). Give it three things only: the final text in full, the path to `<brain>/AGENTS.md` § De-slop, the path to `<brain>/personal/voice-examples.md`. No drafting history.

```text
Read <brain>/AGENTS.md, section "De-slop, the banlist". Then review the text below against it.
Read <brain>/personal/voice-examples.md. For each line, ask: does it sound like the owner wrote it? Flag each line that does not, with the exact quote and a few words on why.
Only flag. Never write replacement text. No praise.
For each problem return: the exact quote, and the rule it breaks.
Flag any fact, number, name or example that looks invented or unsourced.
Flag any line any company could have written, with nothing specific to this case.
Flag filler: would anything be lost if this line were deleted?
If nothing breaks a rule, return exactly: CLEAN

<the final text>
```

- Fix every flag yourself; the reviewer's words never go in
- A flag on a sourced fact, on a line the owner wrote, or on wording an earlier round's fix put there is a reject, not a fix
- Fixed flags: rerun stages 1 to 4 on the new text, then a new review agent. Stop at `CLEAN`, or when every flag left is a reject; list those
- Run stage 0 on the fixed text and list the lines changed for voice, before and after

**6. Before a send:** `py -3 core/scripts/ship.py <draft>` (`python3` on Mac and Linux). It runs the check library on the final text and writes the receipt the gate mod reads; exit 1 is a block to fix first.

## Edits to a text that already passed

The full cycle runs once, on a new draft. After it passed:
- Text the owner dictates goes in as written: no stages
- Any other changed line gets stage 2's rules and the stage 5 fact check on that line only
- Six or more changed lines that are not the owner's: run the full cycle again

## What the verifier refuses

Every number, percentage, date, ticket id, URL, path, backticked identifier and multi-word proper name in the original must still be present. Any span in `*"..."*` (the brain's form for quoting the owner) must survive byte for byte. A fact cut on purpose passes only by name with `--allow-drop`.

## Scope

Markdown and text. HTML is report-only: fix the source or the generator, then rebuild. Code, JSON, SQL and config are exempt.

The gate mod blocks a send, ticket write or clipboard copy of draft text until a ship receipt names the exact text: [`docs/mods.md`](../../docs/mods.md).

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/deslop.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
