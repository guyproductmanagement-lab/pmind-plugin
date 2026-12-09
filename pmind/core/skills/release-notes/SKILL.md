---
name: release-notes
description: >-
  Weekly changelog for customer-facing teams first, then customers. Turns a week of launch posts, merged-change lists and tickets into the sections a configurable scope names (default preset: new features and new integrations only), saved as a brain draft with a review list of what was left out. Never posts. Opens a launch watch for each shipped item, gathers evidence in its window and drafts the post-launch review at its check date. Use for "changelog", "weekly changelog", "release notes", "what changed in the product", "tighten the changelog", "X launched", "check the launch", "post-launch review", or when the recurring read is due. Not for: a single announcement or roll-up post (use slack-post); checking a written changelog for holes (use stress).
---

# Release notes

Reads a week of product chat channels and the ticket tool and writes a changelog in the sections its scope names. Also writes a review list of changes that shipped but were not announced, or were left out and why. It never posts: the owner decides where it goes.

Worked example: [`examples.md`](./examples.md).

## Scope

Read the scope from COMPANY.md § Channels, the `Changelog scope:` line. No line, or a name not below: the default preset.

| Preset | Sections, in order | Leaves out |
| --- | --- | --- |
| features-and-integrations (default) | New features, Integration improvements | fixes, other improvements |
| features | New features, Improvements | fixes, integrations as their own section |
| all-customer-visible | New features, Improvements, Integration improvements, Fixes | backend and internal changes |
| custom | the sections the line lists, in its order, with an In and Out rule for each | what the line leaves out |

- "The scope's sections" below means this list; every step uses it
- Changing the scope is the owner's call; a run never widens it on its own
- An item outside the scope goes to the review list with "out of scope" as the reason

## When it runs

- Read PERSONAL.md § Cadence settings, the `Weekly changelog:` line
- A weekday: the recurring read runs it on that day
- `none`, or no line: the skill is idle. It runs only when the owner asks, never at session start and never on a schedule.

## Sources

| What | Where |
| --- | --- |
| Launch posts, customer wording, pictures | COMPANY.md § Channels, "Product launches and updates" |
| Raw list of merged changes | COMPANY.md § Channels, "Raw list of merged changes" |
| Extra chat channels: rollout per customer, connected integrations, plain-word change summaries, customer-reported bugs | COMPANY.md § Channels, every other row that is set (§ Step 2) |
| Ticket state, labels, flags in descriptions | ticket tool, COMPANY.md § Work tools |
| Which ticket states count as shipped | COMPANY.md § Ticket prefixes, the `Shipped states:` line |
| Merged code, for flag and gate checks | COMPANY.md § Work tools, row Code repo; read by the code merges agent or the optional `code-read` agent |
| Names of pages, columns, fields | the product terms file, COMPANY.md § Company |
| Writing guide for each item | COMPANY.md § Templates, row Product update |
| Short post title | COMPANY.md § Channels, the `Changelog post title:` line |
| Major features not yet open to all | the watch file, COMPANY.md § Paths, row Release notes watch file |
| Launch watches, one per shipped item | `knowledge/product/launches/<slug>.md`, format in `knowledge/product/launches/_SCHEMA.md`; COMPANY.md § Paths, row Launch watches, moves the folder |
| Output | `knowledge/product/release-notes/<end date>.md`, plus `<end date>-post.md` and `<end date>-review.md`; COMPANY.md § Paths, row Release notes output, moves the folder |

A shipped state is the ticket tool's done state, plus each state the `Shipped states:` line names for the teams it names. No line: done only. A ticket in a named state counts as shipped from the day it entered that state (state history), since those teams may leave the completed date empty.

## Step 0. Learn from the last runs

1. Read the ask. "Tighten the changelog" means cut the posts already sent, not a new week. For that ask skip to Step 4 and cut. "X launched", "check the launch" or "post-launch review" skips to § Launch watch. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
2. Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
3. Find the owner's edits to the last changelog: `git log -p -- knowledge/product/release-notes/<last>.md`. Each cut, added or rewritten item is a lesson
4. Check what the last run missed: launch posts inside its window that are not in it. Read every reply to the last posted changelog; each note is feedback.

## Step 1. Set the window

- One week, both end days included, starting on the end date of the last changelog. An item in the last changelog is removed from this one.

## Step 2. Fan out, one background `research` agent per source

All reads in one message; each writes a CSV to the scratchpad and reports in under 8 lines. Every agent below that applies is required and covers the whole window; a run that skips one says so at the top of the review list.

- Never build a week from a fork. A fork cannot spawn agents, so it skips sources and ships wrong claims. Run this step from the main session, or from an agent that can spawn agents.
- Agents 1 and 2 always run
- Agent 3 runs once per extra Channels row: every row of COMPANY.md § Channels other than launches, merged changes and competitor news whose value is set (not `none`, blank or a `<...>` placeholder)
- Agent 4 runs when COMPANY.md § Work tools, row Code repo, is set
- Agent 5, tickets, runs last on the ids the others found

```text
Agent 1, launch posts
Read every top-level post in <launch channel> in the window, then every thread in full.
One row per launch post: date, permalink, poster, title, customers named or "all",
rollout state with its date (latest from the thread), where in the product, picture yes/no,
customer action, ticket ids.

Agent 2, merged changes
Read <merged-changes channel> in the window. One row per item: date, ticket id, line text.
Mark rows with flag words (flag, beta, opt-in, behind, staging, demo, region).
List days with no post; for those days take shipped work from the ticket tool: tickets that
reached a shipped state (<shipped states>) in the window, by completed date or state history.

Agent 3, one per extra channel row
Read <channel> (purpose: <the row's Purpose cell>) in the window, threads in full.
Keep only: rollout state per customer ("turned on", "enabled for", "opened to"), who connected
an integration, a plain-word summary of a merged change, a customer-reported bug and its fix ticket.
One row per signal: channel, date, permalink, ticket id or feature name, customer, state.
A channel with none of these in the window returns no rows and says so.

Agent 4, code merges
Read only <code repo> at origin/<default branch>: git log and git show, nothing else; name the
commit read. Never stash, checkout, restore, reset, pull or write in that repo.
Walk first-parent merges in the window. Keep changes customers can see: screens, pages, columns,
records, settings, integration actions, data an integration adds to a page.
Gate check per kept merge: feature flag files, allowlists, plan or tier limits, per-user switches.
One row per merge: date, commit, ticket id, what customers see, gate found (name) or "none".

Agent 5, tickets
For every ticket id the other agents found: status, state history, labels, project,
customers named, bug label, flag names in the description. Mark "shipped" per <shipped states>.
```

## Step 3. Join and sort

1. Start from the launch posts. Match each to its merged changes and tickets by id, then by title. The launch post is the source of record; merge every post and ticket for one feature into one item.
2. Fill gaps from threads and tickets. A later dated state beats an earlier one.
3. Merged changes and code merges with no launch post go to the review list unless they name a screen or data customers see, have no flag or gate in code, and reached a shipped state inside the window
4. Keep only changes every customer can get, live in production, that fit the scope. With the default preset:
   - In: new or improved screens, pages, settings or behavior for every customer
   - In: integrations: a new one, a new action in one, or new data from one, open to every customer who connects it
   - Out: fixes of any kind (a bug label or fix wording makes it a fix), unless the scope has a Fixes section
   - Out: anything for named customers only, behind a flag, staging, demo or one region only, docs-only
   - In: a change one customer asked for, once it is open to everyone
5. Leave out backend and internal changes
6. Sort into the scope's sections, in order, each ranked by how many customers notice it day to day. No cap. A major feature live for everyone this week goes first. Fewer qualify: write what qualifies and say so; never pad.
7. Read the watch file (§ Sources) every run. A major feature is a new page or product area with its own project.
   - Still for named customers only or behind a flag: one line in the watch file with its state, date and source link
   - Enters the changelog this week: remove its line
   - No watch file row: keep these lines at the top of the review list instead

## Step 4. Write each item

```text
<Area>: <what you can now do, as an action>
You can now <what the customer can do and why it helps>. [To turn on: <exact step and place>.] (link)
[screenshot]
```

- Title: the product area from the product terms file, a colon, the action in a few words
- Improvements to an existing feature: "<Area> improvements"
- The value is plain in every item, from the launch post or docs; never invented
- Never assume the reader knows a new feature: say the outcome and why it matters
- No note on what an existing feature is: the reader uses the product
- About 25 words per item; detail lives behind the link
- Customer action: end with "To turn on:" or, for integrations, "To connect:", then the exact step and place. No action: say nothing about it.
- A link only where one URL works for every customer; otherwise none
- Written to "you", the customer reading what is new in their own account
- Nothing that shows internals or past gaps
- One term per thing across title and description; nothing said twice
- Each new feature gets the launch post's picture as a "[screenshot]" line; no picture: no marker

## Step 5. Write the files

All three go in `knowledge/product/release-notes/`.

- Long version, `<end>.md`: "# Changelog, <start> to <end>", then the scope's sections in order, in the item format
- Short post, `<end>-post.md`: the title from the `Changelog post title:` line (§ Sources) with `<release date>` filled in, the release date only, never the window; no line: "Release notes, <release date>". Then every section as one bullet per item: bold "<Area>: <action>.", a few words on what the customer gets, the setup step, the link
- Review list, `<end>-review.md`, brain only: for each item its post link, live date and picture source; then one line each, with a source link, for what was left out and why

## Step 6. Check, save, report

1. Every item has a post link and a live date in the review file; missing either moves it to the review list. Compare every item with the last sent post: an item already sent stays out.
2. Meta scan: [`../../rules/published-artifact-gate.md`](../../rules/published-artifact-gate.md) on the changelog. Grep each customer name from the review file.
3. Run `/deslop` on the changelog
4. Run the `stress` skill, type changelog, on the post
5. Save the three files and the watch file. Test runs write to `drafts/` only and are not committed.
6. Open a launch watch for every item in the changelog: § Launch watch, step W1. List each watch opened, and each item with no watch and why, at the end of the review list.
7. Promises, when an item ships. No company: skip. Find the open rows in `knowledge/gtm/promises.md` whose Linked cell names the item's feature file or ticket. Read each row's Closes when before you touch it:
   - The launch post meets the Closes when (it says the thing the row waits for, on the platforms and for the accounts the row names): State `shipped`, Closes when becomes `Closed <live date>: "<quote from the launch post>" <post link>`, and the row moves verbatim to § Closed
   - It does not (the row waits on an email, a call, a date sent, or a platform or account the post leaves out): State `shipped, still owed`, keep the Closes when text and add `; shipped <live date> <post link>` after it. The row stays in § Open until its own evidence comes in, quoted
   - Never close a row on the launch quote alone
   - A tell note per account with a shipped or still-owed row: `drafts/YYYY-MM-DD-tell-<account slug>.md` with what shipped (the changelog item), each promise quoted with who made it and when, and the post link. Run `/deslop` on it. Never sent: it goes out through the `slack-post` skill or email only on the owner's yes, as COMPANY.md § Write gates says
   - List every row touched, its new state and its tell note at the end of the review list
8. Reply with the short post in a fence; one line on the review list. The post is formal and final: no process lines, no closing ask. Post nowhere.

## Launch watch

Closes the loop after a release: what the launch should change, what came in during its window, and whether the change happened. One file per launch in `knowledge/product/launches/` (§ Sources); format and rules in `knowledge/product/launches/_SCHEMA.md`. Not the same file as the watch file of Step 3.7, which tracks major features not yet open to all.

No company set: skip this section ([`../../rules/no-company.md`](../../rules/no-company.md)).

### W1. Open, when an item ships

Runs from Step 6.6, or when the owner says "X launched".

1. Find the feature file, `knowledge/product/features/<slug>.md`, by the item's name in the product terms file. A watch file already there: add the new rollout as an Evidence line and stop.
2. Launched: the live date and who can get it, from the launch post or the owner's words, with its source tag
3. Should change: copy each line of the feature file's What it should move section, linked by section. None there: the PRD's success criteria or success metric line, linked the same way. Neither: write "nothing written", add one ask to the waiting list, and say so in the reply. Never write a target no source gives.
4. How to read it: the metric and its system, the ticket query or label, where customer mentions come in. When connected, add the COMPANY.md § Work tools rows Feature flags and experiments (who has it on), Errors and monitoring (new errors in the window) and Code host (the merged change). A baseline only when a source gives one; none: one line under Unknowns.
5. Window: 4 weeks from the launch date, or the length the owner sets (mark it "set by owner"). Check on: the window's last day.
6. Write the watch with State watching. In the feature file: Stage measuring, and one § After it ships line: `- YYYY-MM-DD: launch check, [watch](../launches/<slug>.md)`.
7. An item with no feature file gets no watch; the review list says "no watch: no feature file". Offer to open one only for a new feature.
8. Opened from "X launched", outside a changelog run: run Step 6.7 for this item too

### W2. Add evidence, during the window

Any input about a watched feature, filed by `/ingest` or read in a later changelog run, adds one line under Evidence:

`- YYYY-MM-DD, <for | against | neutral>: <what it shows>  [src: ...]`

- The date is the input's date; the tag links its `source/` copy or a `[src: measured, ...]` reading
- For or against means against the Should change lines, not the feature in general
- An input after the check date waits for the check; one after the verdict goes to the feature file instead

### W3. Check, on the check date

Runs when the owner asks, or from a due watch that `/review` or `whats-open` lists. A watch whose check date passed with no review gets State due.

1. Read the metric again and count the tickets for the window. Each reading is a new Evidence line with `[src: measured, <system>, <date>]`.
   - A database or analytics metric goes through the `data-pull` skill: its pull folder, its review and its hard limits (read only, test accounts out, no PII). The Evidence line links the pull folder's query file after its tag
   - A reading `data-pull` cannot make (a dashboard view, a ticket-tool count): save the exact query, filters and window under the watch's § How to read it before reading, and name the test-account filter or say there is none. The Evidence line names that query
   - A number with neither a pull folder nor a saved query is not a reading: park it under Unknowns with the query that would answer it
2. Draft the review from `core/templates/post-launch-review.md` into `drafts/YYYY-MM-DD-post-launch-<slug>.md`, answering each question from the Evidence lines with their tags
3. Verdict per Should change line, then overall: yes, no or unclear, with the reason in one line
   - Yes: only with a measured number or a quoted source file that shows the change. A quiet window is not a yes.
   - No: the reading shows no change, or nothing was ever set up to read it
   - Unclear: mixed or thin evidence, or no baseline to compare with; name what would settle it
4. Write the Verdict section and set State checked. Move the review out of `drafts/` to `knowledge/product/launches/<slug>-review.md` (`git mv`, text unchanged); the Verdict's Review line links it there. In the feature file § After it ships: the verdict line and the review link; Stage per the review's next step, the owner's call.
5. Run `/hypothesize <slug>`, mode launch check: it carries the Evidence lines into the hypothesis file and moves each hypothesis only as its Moves when line allows
6. Reply with the verdict, the review path, and the owner's call on the next step. The review is posted nowhere; posting it goes through COMPANY.md § Write gates.

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Keyword sorting of the merged-change list was wrong on a fifth of items | The main list comes from launch posts; merge-only items go to review |
| First samples were far too long | About 25 words per item; detail behind the link |
| A flag note in the launch post was lost | Rollout state comes from the post and its thread |
| A run from a fork skipped sources and shipped wrong claims | Step 2: never build from a fork; all reads, whole window |
| Rollout turned on per customer in side channels was missed | Step 2: one agent per extra Channels row |
| Shipped work with no launch post or merged-list line was missed | Step 2: code merges agent; shipped states read from config |
| Teams that leave shipped work in a non-done state with no completed date were missed | § Sources: shipped states, by state history |
| A major feature open to a few customers was forgotten by the week it opened to all | Step 3.7: the watch file |
| "Tighten the changelog" started a new week | Step 0.1 |
| One product's "features and integrations only" rule cut what another company's readers needed | § Scope: presets, set per company |
| The post-launch review was a template run by hand, so launches went unchecked | § Launch watch: opened on ship, evidence through the window, review drafted at the check date |
| Every promise row on a shipped item closed on the launch quote, including "I'll email you the day it's live" | Step 6.7: close only when the post meets the row's Closes when; else `shipped, still owed` and a tell note |
| Launch readings were tagged measured with no saved query or review | W3.1: through `data-pull`, or the query saved in the watch first |
| Finished reviews stayed in `drafts/`, which is never canonical | W3.4: the review moves to `knowledge/product/launches/<slug>-review.md` |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). Also log run problems: a source that failed, a step that took too long.
