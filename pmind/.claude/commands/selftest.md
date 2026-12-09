---
description: "Run every brain self-test in one command: de-slop fixtures, structure and links, config placeholders, skill and mod tests, leak check. Use for /selftest, \"run the tests\", \"check the brain\", before sharing a copy, and after editing a skill, script or rule."
---
# /selftest

One command, one pass/fail table. Brain root: see [`load.md`](./load.md).

## Steps

1. Run it from the brain root:

   ```bash
   bash core/scripts/selftest.sh
   ```

   Add `--share` before a copy of the brain leaves the machine: every leak hit fails instead of warning. Add `--evals` only when the owner asks for evals or a skill change needs them: evals call the model and cost money ([`core/evals/README.md`](../../core/evals/README.md)).
2. Show the table as printed, in a code fence
3. For each FAIL row, show the lines printed under its step and fix what the brain owns:
   - `deslop`: a check or fixture broke. Fix the check in `core/scripts/deslop.py`; never delete a fixture to make it pass
   - `structure`: add the missing `SKILL.md`, `lessons.md` or Learn and improve section; fix or remove each broken link
   - `config`: fill the named fields in `company/COMPANY.md` or `personal/PERSONAL.md`, or ask the owner for them
   - `tests`: read the failing test's output and fix the code it tests
   - `shared`: run `core/scripts/sync_shared.py` to copy the shared hook files again
   - `leaks`, `engleaks`: replace each hit with a generic word; a hit in the owner's or a teammate's text goes to the owner instead
   - `rules`: add the missing index line, or show the owner each inbox rule that is not loading
   - `loader`, `pull`: read the failing case; the fix is in `core/mods/context/`
4. Rerun until no FAIL is left. WARN and SKIP rows pass; name them in one line each
5. The reply names the check: "selftest.sh: N passed, N warned, N skipped"

## The steps it runs

Fourteen rows, in this order. `loader` and `pull` need Node on PATH and skip without it.

| Step | Checks |
| --- | --- |
| deslop | `core/scripts/deslop.py --selftest`: every fixture in `core/scripts/deslop-fixtures.txt` |
| structure | Every skill has `SKILL.md`, `lessons.md` and a Learn and improve pointer; every markdown link in README.md, AGENTS.md, .claude/CLAUDE.md, INDEX.md, `core/rules/`, `core/skills/`, `core/templates/`, `docs/`, `.claude/commands/` resolves |
| shared | `core/scripts/sync_shared.py --check`: each mod's copy of the shared hook files in `core/mods/shared/` matches the original |
| config | Required fields in COMPANY.md and PERSONAL.md are filled; a fresh clone warns, and so does a COMPANY.md § Write gates that still holds `<...>`. With `Name: none`, only PERSONAL.md is checked |
| tests | Every `tests/` folder under `core/skills/` and `core/mods/`; `claude plugin test` for each mod whose hooks name modules |
| leaks | No term from `company/leak-terms.txt`, no email, no home-folder path in any repo file. Daily run: a hit in your own folders (`company/`, `personal/`, `knowledge/`, `decisions/`, `source/`, `notes/`, `drafts/`, `archive/`, `self/`) or your own name in any other file warns. `--share`: every hit fails |
| engleaks | For people who change the shared files to send back upstream: no name from a private term list in any file outside your own folders. Reads the list from a `leak-terms.txt` in the git-ignored `local/` folder or the brain `PM_BRAIN` names. A cloned brain has neither, so this row is a SKIP |
| rules | Every `.md` under a `core/rules/` folder has a line in a `core/rules/INDEX.md`; a rule with no index line never loads. With `--inbox DIR`, also every rule file in the session memory folder has a line in its `MEMORY.md` |
| loader | The context mod's rules loader on `examples/acme-notes/`: each rules folder loads on a matching file |
| pull | The context mod's brain pull at session start, on throwaway clones: behind, current, dirty, diverged, offline |
| carry | `core/scripts/carry_check.py --selftest`: a dropped line is caught and an allowed one passes |
| neardup | `core/scripts/near_dup.py`: pairs of near-duplicate rules. Any pair warns, never fails |
| cites | `core/scripts/check_cites.py . --ignore core/scripts/check_cites-ignore.txt`: every `<file>.md § Section` cite and file path in `core/mods/`, `core/scripts/`, `.claude/`, `core/skills/`, `prompts/`, `core/rules/` resolves, no pull command, every `loads_on:` glob matches a file |
| evals | Only with `--evals`: [`core/evals/run_evals.py`](../../core/evals/run_evals.py) `--run`. Otherwise a SKIP |

Before sharing a copy of the brain: keep the term list in a leak-terms.txt in the git-ignored `local/` folder and leave `company/leak-terms.txt` blank, commit, then run `py -3 core/scripts/share_copy.py <new folder>` (`python3` on Mac and Linux) and share that folder, never this one: a git copy of this folder carries every commit, the filled term list among them. `--share` reads the history and fails on a name there.

Hook cost per turn is a separate report: [`docs/hook-cost.md`](../../docs/hook-cost.md).

## Learn and improve

Lessons: `<brain>/.claude/commands/lessons/selftest.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md).
