---
description: "Save what this session produced to its canonical brain file, then commit. Use for /save, \"save\", \"save in my brain\", \"save for later\", \"save point\"."
---
# /save

Put what the session produced into the brain, then commit.

Brain root: see [`load.md`](./load.md). Optional input: what to save and where (`/save the update to drafts`). With none, save the files this session wrote or edited.

## Steps

1. **Route it** to its canonical home per [`INDEX.md`](../../INDEX.md): `knowledge/`, `decisions/`, `core/rules/`. Date-stamp drafts (`YYYY-MM-DD-topic.md`)
   - Drafts are working memory: carry a number, date, ticket id or the owner's words a draft alone holds to its canonical file first ([`.claude/rules/drafts-and-archiving.md`](../rules/drafts-and-archiving.md))
   - A meeting's decisions go to `decisions/` plus an INDEX line
   - No clear home: [`core/rules/unclear-items.md`](../../core/rules/unclear-items.md); its gate questions go in the step 9 report
2. **Done-log.** The mode is PERSONAL.md § Cadence settings, the done-log row. A plan or a note to self is never Done, in either mode.
   - Built by a script: add no rows here. `/load full` builds the log weekly from commits and tickets
   - By hand (the default, and when the row is missing): every finished piece of the owner's work gets one row in `knowledge/org/done-log.md` the same turn: `| <date> | <outcome first> | <type> | Done | <evidence link or sha> |`. Evidence is the owner's words, a commit, or a decision record
3. **Corrections.** List each point where the owner corrected you or repeated themselves this session. Confirm each fix lives where it runs: a skill step or its `lessons.md`, a rule file, or AGENTS.md. Add any that are missing now.
4. **Title**, only when the owner commented on a session title this session and PERSONAL.md § Titles names a title rules file; "none" skips this step.
   1. Find the prompt the title came from: the session's first message, or the last prompts before a retitle
   2. Add one line under the file's Examples: `"<prompt, about 12 words>" -> <good title> (not "<bad title>")`. The owner's title goes in verbatim; when they gave only a direction, write the title that follows it
   3. Feedback that states a general rule ("always name the customer", "shorter"): add it under Rules, or edit the rule it conflicts with. One rule per line; never keep two that contradict
   4. Keep Examples at the count § Titles sets (20 when it names none): drop the oldest line a rule already covers
   5. Retest: send the prompt with the rules file to the title model the way the title tool does, plus 2 or 3 existing examples to check nothing regressed. Still wrong: tighten the rule wording and retest once
   6. In the report: the rules-file change as a diff and the test titles. If this session's title is wrong, give the owner the line `/rename <good title>` to run; Claude cannot rename a live session
5. **Stage only what is yours.** Never `git add -A`, `git add .` or `git commit -a`: another window may have edits in flight.

   ```bash
   cd <brain>
   git status -s
   git add <the specific files>
   git add -p <file>   # a file another window also edits: stage only your hunks
   ```

6. **INDEX cap**, if INDEX.md changed: `wc -c INDEX.md` against the cap in [`.claude/rules/index-cap.md`](../rules/index-cap.md) (brain.config.json `index`). Fix it in the same save.
7. **Commit by path**, with a real, specific message. Then push only when a remote named `origin` exists: the owner's optional **private** copy on GitHub (or any git host). Never push to `upstream`, the public repo the brain was cloned from: the brain holds company data.
   - PERSONAL.md § Commits, the `Push after commit:` row. `to origin when it exists` (default, or no row): as above. `only on ask`: commit, and push only when the owner asks for it in that message
   - No `origin`: commit only. Once per session, one line in the report: "This brain lives on this computer only. For a private copy on GitHub: create a private repo, then `git remote add origin <url>` and `git push -u origin main`."
   - One computer needs no `origin`; a second computer needs it, plus [`docs/machine-sync.md`](../../docs/machine-sync.md) for what lives outside the brain

   ```bash
   git commit -q -m "<specific message>" -- <each file this save wrote> && git log --oneline -1
   # only when the `Push after commit:` row is `to origin when it exists` (default), or the owner asked to push in this message
   git remote get-url origin >/dev/null 2>&1 && git push -q origin HEAD
   ```

   A file where step 5 staged only your hunks: commit with a plain `git commit -q -m "<msg>"` only when `git diff --cached --name-only` lists nothing but your files.
8. **Machine sync**, only when PERSONAL.md § Machine sync names a sync repo; "none" or no row skips it. Not on disk: say so in the report.
   - `git -C <sync repo> status -s`: the files this session changed there
   - Commit those by name, never the folder: `git -C <sync repo> commit -q -m "<what changed>" -- <files>`, then push when the owner gave it a remote
   - A changed file there that is not this session's stays out and goes in the report
   - The sync repo's done check, when it has one: each open line goes in the report
9. **Report** in one line: what landed where, plus the commit hash. Name anything left uncommitted, and each open machine-sync line.

## Save point

The owner asks for a save point: park now.
1. Park every open item in its canonical file as it stands; no new drafts, checks or questions first
2. A running agent finishes, then parks
3. A pending yes parks as one line to pick up later
4. Update INDEX lines, then steps 5 to 8
5. Reply in three lines or fewer

## Limits

- Commit without asking; saving every step is the default. Nothing changed: say so, no empty commit.
- Keep binaries and copyrighted material out of commits
- Never stash, checkout, restore, reset or clean

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/save.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
