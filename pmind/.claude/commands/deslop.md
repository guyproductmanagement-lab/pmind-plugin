---
description: "Cut a file hard and strip the AI voice without losing a fact. Use for de-slop, deslop, tighten, \"make it shorter\", \"was this deslopped?\", and on drafts/ files a skill or subagent writes when PERSONAL.md § Writing taste sets De-slop to always."
---
# /deslop

Make it much shorter and make it sound like the owner. Both, always, without losing a fact the reader needs.

A draft someone else wrote (an AI draft, text you or a skill wrote in this session, a template, a teammate's text the owner hands over to cut) keeps at most the draft target of its words: PERSONAL.md § Tightening strength, the `Draft target:` row (40% when there is no row). Chat, email and ticket text too: there is no short-text exception for a draft. The owner's ask to deslop a file is the ask to change it: only lines they wrote and did not hand over are frozen (§ When the file is the owner's own text).

An ask that names its cut ("cut the filler", "fix the tone", "just the opener") is that cut only: no budget, no rewrite, no new form. Every line that does work stays as it is, the owner's bold lead-ins and closing lines too; each change is a phrase cut, whole (a trend cut leaves no stray adjective behind). Filler is a phrase the reader already has (a number a chart, a table or an earlier line of the same document shows), a trend or aside that does not change the point ("up every quarter", "our most-used plan"), a repeat. Verify with `--floor 0 --reason "named cut: <the ask>"` and `--allow-drop` for each number the cut took.

Brain root: see [`load.md`](./load.md). Python: `python3` on Mac and Linux, `py -3` on Windows (`python3` there is often a stub that runs nothing).

## How to cut

- Words and missing facts: [`core/rules/writing.md`](../../core/rules/writing.md) § De-slop, the banlist; no audit or template terms either
- Tighten, keep the context: every line still makes sense alone to its reader
- What the reader already knows or never needed is not a fact to keep, it is a frame around one. Cut it whole: who asked for the work, who approved, found, reviewed or helped with it ("legal signed off", "the on-call engineer spotted it", "with Dan from the backend team" in a list of what the owner did), how a tool or setting works, where it lives or the role it needs, told to a reader who uses it (say what to change, not how it works), a pointer to where a fact is recorded ("as announced in", "per the ticket", "as noted in the tracker": the reader can find it, the fact stands without it), a recap of what the reader saw, did or asked for (a status's done list to the manager who watched it ship), a sender's self-introduction and credentials in a first note (unless the ask is a cover letter or a CV), stakeholder history, scene-setting, why the work is important. A coined label becomes the plain words for what it is. Each name or number that goes with a frame is named in stage 4 with `--allow-drop`. A number, date, name, link, owner or ask the reader acts on is never a frame, and neither is the evidence a claim rests on: "3 accounts asked on calls" keeps "on calls", because it says how we know. A quote's attribution is evidence too: who said it with their role, where and when (a channel, a call, a date) stays with the quote
- A number is the point or the proof. The point stays: a date, a deadline, a target, a price, a count the reader plans with, a result the reader asked for. A number that only proves a claim, in a summary, an overview, or the opening of an answer, proposal or strategy doc whose data sits in charts, tables or a later section, becomes the claim it proves in plain words ("renewals keep slipping" for "renewed on time: 64% in Q1, 41% in Q3"). A count in words ("half the sample", "most of our tenants") or a dollar figure is still a number: the claim says what it shows ("our own sample contradicts itself"). Name each with `--allow-drop`. Posts, emails, statuses, PRD metrics and speaker notes carry no charts: their numbers are the point
- A summary box (Summary, TL;DR, overview at the top of a longer doc) is the problem, the decision and how, in that order, in a few plain sentences. No numbers or dates, no example cases, no list of what waits, no success target: the sections under it hold those. A doc that had one keeps one, and the sections under it stop repeating it
- A side note (how AI was used, a method or credits line, a disclaimer) is one general line per point. A disagreement or a caveat names only the kind of thing that went wrong ("its first pricing model"), never how it went wrong, who held which view or which cases. Every item of a list of uses or sources stays, merged at most. For an outside reader, internal names of files and artifacts (a PRD, a JSON export, the tracker) become what they are to that reader: "built from my requirements"
- For a reader outside the company (a customer, release notes, a partner email), internal ticket ids, internal channels, tools and file names, and other customers' names are frames: the reader cannot open or should not see them. Cut them with `--allow-drop`
- What the reader must do before a date (a breaking change, an action on their side) comes first or is marked as such, ahead of news they only read
- A title or banner says in concrete words what happened to the reader's things, with the count ("We moved 3 of your 5 invoices to March"), never a principle or a slogan ("Billing that adapts", "What we can't see, we ask"). The lines under it are full sentences, never a fragment list ("dates kept, amounts kept"). A property of a rule or a system ("respects each plan's scope and purpose", "aligned with intent") becomes what the reader gets, in the reader's terms ("set up for each customer's billing cycle"): swapping only the verb ("keeps its scope") is still abstract
- A narrative for a reader outside the team (a hiring panel, a board, a customer's executive), when the voice profile has no format of its own for it: short paragraphs of short sentences that each make one point and stop. No bullet lists and no bold lead-ins, whatever the input's form. The line that carries the argument is the first thing kept, and the decision is said in the first person
- The opener is the one the voice profile names for this kind of text. A why section (a PRD, a ticket, a pitch) with none named starts with the outcome we want for the customer, then the evidence for it; never with the problem alone or who asked. This holds when the input opens on an incident, a count or the history: its first sentence becomes what the customer should get ("every invoice goes out once"), and the incident follows as the evidence
- Stock courtesy lines are frames too: offers to fit the reader's schedule, thanks for their time, "looking forward", a sign-off line beyond the name. An ask keeps its who: "questions to me or <name>" keeps the name
- A title or opener that echoes the draft's hype title ("X is here!") is cut, even when the house format has a title: open on the news
- A line that must fit a slot the input names ("one table row each", a banner, a button, a slide title) fits it: one short sentence, at most about 12 words, however long the input line was
- Short means fewer points, never clipped fragments: every line keeps its subject and verb ("Snoozed findings reopen when the snooze ends", not "no closing and reopening"; "I wrote the access review requirements", not "Access review requirements"). When K is met only with fragments, drop a point the reader does not need; when none can go, stay over K and pass `--cap <words reached>`. A few words over K is not a fail, a fragment is
- An item that needs the reader to act (connect, sign in, turn on, ask support) says what to do and where, from the sources given; a workaround says it is one, and until whose fix
- Cut whole sentences before words: under a 40% budget, trimming words from every sentence does not get there, and leaves clipped fragments. Fewer points, each a plain sentence
- The house format for this kind of text (PERSONAL.md § Chat posts, § Writing taste such as PRD headers, and the owner's rules files for the kind) wins over the input's form and is applied in the cut: a header case, a greeting, a bullet marker. A house element that only repeats the body (a summary line over a three-line post) goes when the budget is tight
- Keep the input's form ([`core/rules/writing.md`](../../core/rules/writing.md) § Output style: match the format of a source document): prose stays prose, a list stays a list, a table stays a table, unless the owner asks otherwise. Strip the scaffolding (bold lead-in labels, headed blocks of fragments, a summary closer) and write what it held in the input's own form: labelled fragments in a chat message become sentences, never new bullets. Never turn sentences into bullets or bullets into a table to save words. A table keeps every row and column: cut the prose that repeats it, never its cells
- Clarity beats the floor when they conflict: pass `--floor N --reason "<why>"` and say why in the reply
- The owner's own chat and ticket text (not a draft handed over) uses PERSONAL.md § Tightening strength, the chat and ticket floor row (default any cut: fewer words than before; 0: may cut nothing). The fact check still runs
- List every `[NEED SPECIFIC: ...]` for the owner before the final version; fill or cut each

## When the file is the owner's own text

Frozen text (PERSONAL.md § Frozen text) stays byte for byte. That includes a teammate's words quoted in the draft with their name ("as Sam put it: \"...\""): the quote stays word for word and names them, never paraphrased or dropped to save words; only the lead-in around it is cut. Only part of a file may change when the rest is frozen: cut that section alone, measure the floor on it, and run the fact check on the whole file (stage 4, section only).

If the owner asks you to edit their own document:

1. List their stock phrases from the original and count them; reuse them wherever one does the job
2. Match their formatting exactly: bold labels, bullet form, closers
3. Measure each wording change against their original, not an outside spec
4. Lines they wrote and did not ask to change stay as they are; spec-driven findings go to them as options

## The stages

**0. Their voice.** Read the owner's voice profile (PERSONAL.md § Writing taste, the `Voice profile:` row; none: skip it) and, from `personal/voice-examples.md`, 3 to 5 texts the owner sent of the same kind (a chat post, an email, a status, a PRD section), picked by kind, never by topic; with fewer, the last text the owner sent of that kind. Never the owner's quick chat lines to an assistant: they are not the register they send in. Note the profile's opener, closer, sentence shape, the words they use and never use, and its checks list. Match register and sentence shape; never copy content or phrases. Run the profile's checks again on the final text after every later rewrite of yours.

**0b. The budget.** Count before writing; a model cannot count its own words. Write the stage 0c fact list first (step 1) and pass it with `--facts`, so the budget holds every fact:

```bash
python3 <brain>/core/scripts/deslop_facts.py budget <file> --facts /tmp/deslop-facts-<basename>.txt
```

It prints the input's words N and the most the new text may hold, K, counted on the whole text as a reader sees it (quotes and frozen lines included: they are part of what the reader gets, so the prose around them gives the room). A message or email: add `--cap` with the longest sent message in the voice profile (§ Measured); a post, status or doc section: `--cap` with the profile's length for the kind, else the length the caller named. Write to K, not near it. The owner's own text (not a draft handed over) has no budget, only the floor. Count it once, on the first full draft; never budget a rewrite again (40% of 40% drops facts). K caps frames and filler, never facts: when every frame is out and the text is still over K, keep the facts, first cut words, not facts: a noun or name said twice, "please", a qualifier the reader assumes, a title that repeats the first line; then pass `--floor <the cut you reached> --reason "facts left" --cap K`, and stop. `verify --cap K` fails a text over K: there is no slack, so write to K minus a tenth. The fact list already lifted K to fit the facts, so facts left is no reason to run long

**0c. Write fresh from the facts.** Editing a draft line by line keeps its voice. Instead:
1. List every fact the reader needs: numbers, dates, names, links, owners, asks, risks. One line each, at the finest grain: each item of a list (each use, each owner's action, each risk) is its own line, so the budget's count holds them all. In a narrative or an argument the points are the facts too: the claim that carries it, the decision, each gap or risk, what is set aside. Its evidence numbers that become claims (§ How to cut, a number is the point or the proof) are frames, not lines here, so they do not raise the budget's floor: one line per point, never one per proof. Lines go in `/tmp/deslop-facts-<basename>.txt`. The facts no verifier sees go on it too, and are the ones a cut loses first: limits and negatives (only for X, not Y, no new work, nothing lost, not blocked), what is the same as what ("on the same schedule"), who does the work, and the reason the owner gives for an ask or a position ("since you own the budget"). Each fact line keeps the source's own words for its specifics, which no verifier checks: a date as the source writes it (weekday included, never abbreviated), the name of a place in the product the reader goes to (a menu path, a filter, a tab), the scope word (all accounts, every Monday), the means (by email, in one click). A rewrite that loses one of them has lost a fact. Each fact is written whole: a cause keeps its mechanism ("an expired certificate blocked the gateway", not "a certificate issue"), a change keeps its before and after ("moved from the 1st to the 15th"). An instruction in the owner's notes about the text ("dont mention the price", "dont pitch X") is a rule for you, never a fact: it does not appear in the text, not even as a reminder. Never add what the source does not say: no month, year or weekday it left out, no "one" or "all" it did not count. For a status, the done items the reader missed (they were out, or not in the room) are facts; the ones they saw are frames. Missed done items keep their own label or line (what happened while they were out), never under Next, which would say done work is still to come
2. List the frames (§ How to cut): each one, and the names or numbers that go with it. `--allow-drop` takes only names and numbers on this list. A fact from the owner's notes or sources the reader acts on or places them by (a number, a customer name, where you met the reader) is never added to it later to pass verify: restore it
3. Close the draft. Write the text from the fact list alone, in the owner's voice and house format for this kind, at most K words: their opener, the point first, sentences joined the way they join them, end on the ask or the next step and stop; a link, docs line or contact detail goes before the ask, never under it
4. Count again with `budget` on the new text against K (a second count: `python3 -c "import sys;print(len(open(sys.argv[1],encoding='utf-8').read().split()))" <file>`). Over K: cut a whole sentence, then rerun. Stages 1 to 5 run on this new text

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

- Exit 0: report per the `Report the cut:` row (core/rules/writing.md § Tightening is measured); 4b's result lines still go to the caller. `final text only` means the reply is the final text and nothing under it: no checks run, no lines or frames cut, no word counts, no options. A file edited in place gets one line naming the file, then the text
- `WEEKDAY DOES NOT MATCH THE DATE` (verify and the added-fact check): keep the weekday and date as the source has them and ask the owner which is right, in one line under the final text. This and the unsourced-fact line (stage 5) are the only lines `final text only` allows. Only this flag raises a date: a weekday with an ordinal and no month ("Wednesday the 20th") means the next month where that day is that weekday, so a date the script passed is never asked about
- `final text only` never lists what was left out or why, and never names a check, a cap or a cut share: a fact that did not fit is a sign the cut is wrong, not a note for the owner
- Exit 1: a fact or quoted line went missing. Restore it and cut elsewhere
- Exit 2: under the floor (PERSONAL.md § Tightening strength). Go again: cut a whole sentence first. Two more passes at most, then report the count
- Text you wrote this session from the owner's notes or sources: verify against those notes too (`verify <notes> <file> --floor 0 --reason "facts from the notes"` plus the frame list's `--allow-drop`s), so a fact the first draft already lost still shows
- A draft someone else wrote, chat and ticket text included: add `--draft` (the floor becomes 100 minus the draft target, 60% by default), and `--allow-drop "<exact text>"` for each name or number that went with a frame in stage 0c
- The owner asked to add content: `--grew "<the ask, in their words>"`
- The owner cut a fact on purpose: `--allow-drop "<exact text>"` for each one
- The owner's own chat or ticket text: add `--floor 0 --reason "chat or ticket text"`. No floor, no section call; the fact check still runs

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

**5. Fresh review, on the final version.** Placeholders filled first. At every length, run the voice profile's checks list (stage 0) on the final text yourself and fix each miss before the review. The `semicolon` and `exclamation` worklist items (PERSONAL.md § Writing taste, Semicolons and Exclamation marks) are fixed, not argued: two sentences or a comma; "!" only where the setting allows it. The added-fact check runs on every text, however short: it has no word floor. Under the short-text limit (PERSONAL.md § Tightening strength, the fresh-review row; 150 words when the row is missing), skip only the review agent.

Added-fact check: `python3 <brain>/core/scripts/deslop_facts.py <final file> /tmp/deslop-before-<basename> <each source the text cites>`. It compares claims, not tokens:
- Facts: every number, date, name, quote or link no source holds is listed
- Claims (`ADDED CLAIMS`, from `deslop_claims.py`): each clause of the final text must map to a clause of the original. A new qualifier ("all", "only"), number range ("over 500"), a number moved onto another noun, a new actor ("Omar and I"), a new condition ("if") or a clause with no source clause is an added claim, even when every token of it is in the original
- Then read the final text clause by clause against the original yourself: for each clause, name the original clause it says. A clause that says more than its original (a new verb or effect such as "delay sends", a new who, when or scope) is an added claim too. Cut the added part; a cut never adds meaning
- Fix each flag: cut it, trace it to a source and add that file, or turn it into `[NEED SPECIFIC:...]`. Rerun until exit 0
- A draft that answers or retells sources the owner named (a reply to a thread, a recap of notes, a summary of a doc) is not a source itself: its own numbers, names and dates can be made up. Run the check once more without the before file: `deslop_facts.py <final file> <each source>`. Each fact it lists that came from the draft alone is cut when the sentence stands without it ("the contracts that list features by name"); when the sentence needs it, keep it and ask in one line under the final text: "Unsourced: <fact>, which no message holds"

Then spawn an `audit` agent on the model PERSONAL.md § Tightening strength, the `Fresh review model:` row, names (default, or no row: any model other than the writer's). Give it four things only: the final text in full, the path to `<brain>/core/rules/writing.md` § De-slop, the banlist, the path to `<brain>/personal/voice-examples.md`, and the voice profile's path when there is one. No drafting history.

```text
Read <brain>/AGENTS.md, section "De-slop, the banlist". Then review the text below against it.
Read <brain>/personal/voice-examples.md and the voice profile, if one is named. For each line, ask: does it sound like the owner wrote it? Flag each line that does not, with the exact quote and a few words on why.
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

**6. Before a send:** `py -3 core/scripts/ship.py <draft>` (`python3` on Mac and Linux); with `--before`, pass the same `--allow-drop` flags stage 4 used. It runs the check library on the final text and writes the receipt the gate mod reads; exit 1 is a block to fix first.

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

Write a lesson only for the causes the loop's § After each run names: the owner corrected the cut, or `deslop_facts.py` or `ship.py` exited 1 and the run could not fix it. An exit 1 fixed in the same run, by restoring the fact or naming a frame with `--allow-drop`, is the cycle working, not a lesson. A worklist item, a reviewer flag fixed in the cycle, or a quote the banlist matched is the cycle working, not a lesson. No cause: no lessons-file edit.
