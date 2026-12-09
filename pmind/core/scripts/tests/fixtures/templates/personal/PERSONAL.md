# Personal config

Read at the start of every session, after AGENTS.md. "The owner" in every rule and skill means the person named here.

<!-- The installer interview fills this file. Each setting has a default and shows its options next to it; change any to your taste. -->

## Owner

- Name: <your first name>
- Role: <e.g. product lead for X>
- Chat handle: <@handle, used to find your own posts and mentions>
- Product area: <the part of the product you work on>
- Owns: <the outcomes, features or rituals that are yours>
- Reports to: <name; what they own>
- A good week: <what a good week looks like, e.g. two customer calls and one spec out for review>
<!-- Context the brain reads at session start: which work is yours, who you answer to, and what a good week means to you. -->

## Autonomy setting

Act and tell.

<!-- Options:
  Act and tell: do reversible work, then report what was done. Default.
  Propose and wait: show the plan or the edit, wait for a yes before writing anything.
  Either way, AGENTS.md § Ask vs act and COMPANY.md § Write gates still need a yes. -->

## Writing taste

<!-- Your taste, not a rule of the brain. Every default below is neutral; set what you like. core/scripts/make_config.py copies the settings to brain.config.json `writing`, where deslop.py, ship.py and the mods read them. -->

- Em dashes: allowed
<!-- allowed (default): the brain may use them.
  avoid: the brain avoids them; deslop.py and the em-dash check flag each one as a warning and never rewrite it.
  zero: none in anything the brain writes or shows you. deslop.py rewrites each to a comma, the em-dash check blocks a reply, a ship and a send, and a spaced hyphen swapped in for one is flagged. Old documents keep theirs. -->
- Bare lines: no
<!-- no (default): answers use normal bullets.
  yes: answers and copy-ready cells have no leading dash, even when you ask for bullets. -->
- Bullet periods: keep
<!-- keep (default): bullets end as written. drop: deslop.py takes the final period off a bullet that holds one sentence. -->
- Bold: as needed
<!-- as needed (default): bold where it helps scanning. title only: bold only a title line; none: never. -->
- Emoji: none
<!-- none (default): the meta scan blocks emoji in anything that leaves the chat. allowed: it does not. -->
- Exclamation marks: allowed
<!-- allowed (default) / none: never in a post, ticket or doc. -->
- Vocabulary: plain words
<!-- plain words (default): your words and the team's, or plain everyday ones; never a label the brain coined.
  my words only: never give you a word you have not used yourself; a coined label is replaced by your own word. -->
- Notes and short fields: plain sentences
<!-- plain sentences (default): short fields read as short sentences.
  telegraphic: notes and short fields drop articles and lead-ins, and "X = Y" pairs are fine. -->
- PRD headers: as in the template
<!-- as in the template (default): headers exactly as core/templates/prd.md writes them (Sentence case).
  ALL CAPS / Title Case: every PRD header in that case; the stress checks and the PRD header check match any case. -->
- Voice examples: [`voice-examples.md`](./voice-examples.md)
<!-- Real text you sent, verbatim. The slack-post skill and /deslop match their register and sentence shape. -->
- Words I never use: <list>
<!-- Your own banlist, comma separated: words you dislike beyond the AI-tell list in AGENTS.md § De-slop. The vocab-ruled-out check (company/checks.json) warns on each one in a reply, a ship and a send. -->
- Words I always use: <list, e.g. "connected" not "wired">
<!-- The bullet marker for tickets is a ticket-tool setting: COMPANY.md § Ticket defaults. -->

## Chat posts

<!-- The house style of your team-chat posts (core/rules/chat-posts.md, the slack-post skill). Your voice examples beat every row here. -->

- Greeting: none
<!-- none (default) / your own opener, e.g. "Hi team" or "Hey everyone" -->
- Title: bold
<!-- bold (default) / bold with "!" / none -->
- Summary line: plain
<!-- plain (default): one plain line with the link. bold italic TL;DR: "TL;DR:" in bold italic. none: no summary line. -->
- Sign-off: none
<!-- none (default): end on the last point. Or your own, e.g. "Thanks". -->
- Times: as the reader writes them
<!-- as the reader writes them (default) / 24-hour (14:30) / 12-hour (2:30 pm) -->
- Reply deadlines in announcements: allowed
<!-- allowed (default) / never -->

## Frozen text

- Text I wrote stays byte for byte, typos included: yes
- Text a teammate wrote stays byte for byte; raise only factual errors: yes
<!-- If your text reads wrong, the brain tells you; it never fixes it. -->

## Tightening strength

- Floor: 10%
<!-- A tighten pass must cut at least this share of words without losing a fact, or it goes again (deslop_verify.py). 0% turns it off; raise it, e.g. 15% or 25%, for a harder cut. -->
- Bullet ceiling: 30 words
<!-- The long-bullet flag and the bullet-words check fire over this. 0 turns them off; 20 is strict. -->
- Chat and ticket floor: <0 / a share of words>
<!-- The floor for chat posts and ticket text, which start short. 0 means a pass may cut nothing; the fact check still runs. -->
- Fresh review from: <150> words
<!-- Text shorter than this gets the added-fact check only, with no fresh review agent. -->

## Cadence settings

- Maintenance reviews (`/review`): weekly
<!-- weekly (default) / on demand only -->
- Recurring reads at session start: <none / daily chat mentions / daily meeting ingest / weekly open-items check / weekly release notes / monthly competitor refresh>
<!-- Each read is one row of knowledge/org/recurring-reads.md, by the same name; /load runs the rows named here when due. -->
- Weekly changelog: <none / Monday>
- Work week: Monday to Friday
<!-- The days a weekly post covers, such as the weekly status update (slack-post skill). Default Monday to Friday; e.g. Tuesday to Saturday. -->
- Daily brief: <on / off>
<!-- on: /load runs /brief once a day (or a scheduled job does, core/scripts/jobs/README.md): what changed, what is due today, what needs a reply, as a draft in drafts/. off (default): run /brief by hand. -->
- 1:1 prep: <day before / off>
<!-- day before: /brief lists tomorrow's 1:1s from the calendar and drafts a /prep agenda for each (core/templates/one-on-one.md). Needs a Calendar row in COMPANY.md § Work tools. off (default): /prep only when asked. -->
- Weekly customer touchpoint, run by the `discovery` skill § D: <none / a weekday>
- KPI review when a KPI file's next review date passes, run by the `metrics` skill § D: <yes / no>
- Done log: <by hand / built by a script: <script path and arguments>>
<!-- By hand: /save adds a row for each finished piece of work. By a script: /load runs it weekly and nobody adds rows. -->

## Replies

- Big answers with 3+ points: one-liners first, then I pick: no
<!-- no (default): the full answer at once. yes: one line per point first, then the one you pick in full. -->
- Questions to me as A or B with your pick: no
<!-- no (default): plain questions. yes: each question comes as two named options and the brain's pick. Every skill and command that asks you a call reads this row. -->
- Items in an open-items list: all
<!-- all (default): every open item, ranked. Or a number, e.g. 3: only the top ones, the rest on ask. The whats-open skill reads it. -->
- Paste-ready text also goes to the clipboard: no
<!-- no (default): text in a fence only. yes: also copied to the clipboard. The reply-check mod, if installed, flags paste-ready text with no clipboard copy either way. -->
- Approved reply examples: <path / none>
<!-- Replies the owner accepted as written, verbatim; the context mod shows them as examples. -->

## Skill rules

<!-- Rows for the owner's own rules folders and files, same columns as COMPANY.md § Skill rules. A skill with a row in both files reads both. -->

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| <skill> | <kind / none> | <folder / none> | <path / blank> | <path / blank> | <path / blank> |

## Skill triggers

<!-- The owner's own spellings and words that should start a skill, typos included. Company names go in COMPANY.md § Skill triggers. -->

| Skill | Extra trigger words |
| --- | --- |
| <skill> | <"word", "word"> |

## Agents

- Agent lines file: <path / none>
<!-- Lines every subagent gets at start, such as "no stash or reset in a shared repo". -->
- Denied agent types: <untyped, `general-purpose` / none>
<!-- Agent types the gate mod refuses. untyped is a call with no type; a trailing * matches a prefix. -->
- Fan-out threshold: 8
<!-- Main-thread tool calls with no agent before the context mod nudges to fan out; 0 turns it off. -->
- Fan-out deny at twice the threshold: <yes / no>
<!-- yes: the second nudge denies that one call (its retry passes); no: a second nudge only. -->

<!-- Pane colors for the brain's own agent types; color names the agents pane knows. -->

| Agent type | Color |
| --- | --- |
| <type> | <color / none> |

## Private paths

<!-- Paths the gate mod keeps private: reads denied unless the owner's prompt names them, deletes refused. Words match anywhere in a lower-cased path. -->

| What | Paths |
| --- | --- |
| Brain | `self/` |
| Personal data | <`path`, `path` / none> |
| Personal data words | <`word`, `word` / none> |

## Machines

<!-- One row per machine the owner works on, for what the gate mod denies there. Platform: the session platform (win32, darwin, linux). Instead: what the deny tells Claude to do. Why: the owner's words, with the date. "none" denies nothing. -->

| Machine | Platform | Denied agent types | Denied commands | Denied skills | Instead | Why |
| --- | --- | --- | --- | --- | --- | --- |
| <name> | <`win32` / `darwin` / `linux`> | <`type` / none> | <`command` / none> | <`skill` / none> | <text / none> | <"words", date / none> |

## Machine sync

<!-- Optional, for an owner who works on more than one computer: docs/machine-sync.md. "none" or the blank placeholder turns it off, and startup never mentions it. One computer: leave it none. -->

- Sync repo: <path on each machine / none>
- Pull script: <path / none>
- Jobs file, one line per job queued for a machine: <path / none>
- How the brain tells the machines apart: <rule, e.g. a folder that exists on one machine only / none>
- Code staging root: <path on each machine / none>
- Coding agent command: <path on each machine / none>

## Titles

<!-- Session titles, for a title tool that reads a rules file. "none" skips the title step in /save. -->

- Title rules file: <path / none>
- Examples kept: 20

## Browser

- Mac app: <app name, e.g. Google Chrome / none>
<!-- The app a bare `open <page>` goes to on the Mac; none leaves the command as written. -->

## Commits

- Automatic commit subjects: <`^regex`, `^regex` / none>
<!-- Commits the machine makes on its own, left out of the session-start commit list. Matched on the subject. -->

## Check settings

<!-- Settings a check reads beyond its rule, one row each: checks.<id>.<setting> in brain.config.json. Value: backticked items; write a regex pipe as \|. -->

| Check | Setting | Value |
| --- | --- | --- |
| <check id> | <setting name> | <`value`, `value`> |
