# Learn and improve

Every skill and command links here instead of carrying its own copy. Each keeps a `lessons.md` next to its SKILL.md (commands: `.claude/commands/lessons/<name>.md`), unless its Skill rules row names another file (§ Where a skill's files live). The file does not ship: the first lesson creates it with the header in § Lesson file header.

## Where a skill's files live

A skill's rules folder, lessons file, checks file and run log may live outside the skill's folder. Every skill's step 1 looks them up here.

1. Find the skill's row in COMPANY.md § Skill rules, then in PERSONAL.md § Skill rules. A skill with kinds uses the row for the kind it runs. Rows in both files: use both.
2. Rules folder: read every rules file in it before the steps. A line there that refines a step applies on top of the step; one that contradicts a step goes to the owner as a call (AGENTS.md § Output style, owner calls), never overrides it silently.
3. Lessons file, checks file, run log: the paths in the row. Read and write those, never a second copy next to SKILL.md.
4. No row, or a cell left blank or as a `<...>` placeholder: the file next to SKILL.md (`lessons.md`, the skill's own checks file, `runs.md`). `none` in the Rules folder cell means the skill has no rules folder.

## Before each run

1. Read the skill's SKILL.md from the file on disk, never a copy loaded earlier in the session: it may have changed since. Then read the lessons file (§ Where a skill's files live) if it exists, and every file in the rules folder. Lessons not marked "in skill" apply on top of the steps. One that contradicts a step goes to the owner as a call; it never overrides the step silently.
2. If the owner edited or sent a version of the last output, compare it with what the skill produced (`git log -p` on the file, or the sent text) and log each change as a lesson

## After each run, and on every correction

1. Append one line to the lessons file; no file yet: create it with § Lesson file header first:
   `<date> | <step> | <what happened, the owner's words verbatim> | <rule it implies> | count 1`
2. Same rule seen again: raise its count instead of adding a line
3. Count 2 or more, or the owner states it as a rule: edit the step it belongs to, add a row to the skill's "What went wrong before" table if it has one, and mark the lesson "in skill". SKILL.md is engine-owned (an upgrade shows a learned step as a conflict), so a rule that holds only for this owner (their taste, a dated ruling with their words) goes instead into the rules file of the skill's Skill rules row, made if missing and named in the row; mark it "in skill" with that path
4. A lesson that contradicts a rule already in the skill: ask the owner once. Never keep both.
5. Commit the brain

## Skill audit

Checks a skill's rules, not its output. Default cadence: when the owner asks, and once a quarter for every skill whose lessons file changed since its last audit. Audit a skill with the files it reads: SKILL.md, its lessons file, rules folder, checks file and run log (§ Where a skill's files live), templates, decisions about it.

1. Send one background `audit` agent with the brief below
   - It reads every file fresh; never hand it your view of what is wrong
2. Re-read every quoted line yourself; drop findings whose quote does not match the file
3. Fix in the same run what the owner's words settle:
   - Two rules conflict and one has a later owner quote: the later one wins
   - Edit the losing rule out everywhere; note "replaced <date>" in its lesson
   - A lesson at count 2+ or stated by the owner, not yet "in skill": move it into its step
   - A lesson marked "in skill" missing from the skill text: add it
   - Skill text that says something other than the owner quote it cites: rewrite it to match
   - The same rule in two files worded differently: the skill is canonical; the other file points to it
   - Stale references to files, tools, channels or sections: fix or remove
4. A conflict with no later owner word: ask the owner as an owner call, in the timing and form PERSONAL.md § Replies sets (AGENTS.md § Output style)
5. A check with no hit in 5 runs: ask the owner once whether to keep it
6. Log one line in the skill's lessons file: date, findings, fixed or the owner's call
7. Commit the brain

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write nothing.

Audit the rules of the <skill> skill, spread over: <paths>.
Find, quoting file and line for each side:
a. Conflicts: two rules that cannot both be followed. Say which has the later dated owner quote.
b. Lessons at count 2 or more, or stating an owner rule, not marked "in skill"
c. Lessons marked "in skill" whose rule is not in the skill text
d. Drift: skill text that says something other than the owner quote it cites
e. Duplicates: the same rule in two or more files, worded differently
f. Stale: references to files, tools, channels, sections or steps that do not exist
g. Checks that never fire: no hit logged in the last 5 runs
h. Rules with no source: no owner quote, no seen-twice note
i. Could be a check: a prose rule a pattern row could enforce (company/checks.json, core/scripts/checks/SCHEMA.md); give the pattern
Output: one line per finding, worst first: letter | file:line | quote | other side or evidence | fix. At most 25 lines.
```

## Skill descriptions

The skill list shows only each description, so look-alike skills get picked wrong.

1. Every skill description ends with one clause: `Not for: <ask> (use <skill>); <ask> (use <skill>).`
   - Name the 1 to 3 nearest look-alike asks and the skill that handles each
   - Read the neighbour skills before writing it; the clause must match what they do
2. In YAML frontmatter, write the description as a folded scalar (`description: >-`, text on the next line, indented). A plain one-line value breaks on the colon in "Not for:".
3. A new or changed skill: update the "Not for" clauses of its neighbours in the same run
4. Before picking a skill, ask first whether any skill is needed
   - No skill fits the ask: do the task without a skill
   - Never force the nearest skill onto an ask its "Not for" clause or its steps do not cover

## Lesson file header

```markdown
# Lessons: <skill>

<!-- <date> | <step> | <what happened, the owner's words verbatim> | <rule it implies> | count N [in skill] -->
```
