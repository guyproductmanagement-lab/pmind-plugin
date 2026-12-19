# Skill baselines: does the skill beat plain Claude?

Each skill here gets a fixed test run twice: arm A with the brain and the skill, arm B plain Claude with no brain, no CLAUDE.md, no plugins and no skills. A blind judge grades both against the task's rubric. Source of the idea: drafts/2026-12-17-other-brains-history.md, row 1 (SuperClaude v5 eval gate, product-on-purpose v2.35.1).

- `<skill>/tasks.json`: 3 tasks, each with its fixtures, prompt and a rubric of 3 to 6 pass or fail checks taken from the skill and the owner's rules. Written and committed before any run; change a task only with a new commit that says why. A rubric change adds `tasks.v2.json` (v3, ...) with a `why` field and never edits the frozen file; the runner uses the highest version and records it. A later version may hold up to 6 tasks and up to 9 checks a task.
- `<skill>/fixtures/`: made-up inputs, no real names.
- Runner: `core/scripts/baseline.py` (plan, run, judge). Results: `knowledge/org/baseline.md`, one row per skill, and `knowledge/org/baseline.jsonl`.
- Verdict: the skill beats plain Claude when it wins a majority of its tasks: 2 of 3, 3 of 4. Otherwise the monthly prune lists it for the owner's keep, change or cut. Nothing is cut automatically.
- Margin (2026-12-19): the judge also grades each rubric check 0 to 3 per output; an output's score is 0 to 10, and the margin is the brain's score minus the other arm's, averaged over both orders and all samples, with its spread (sd, range, n). The board's Margin column and every judge file carry it; win, tie and lose work as before. Once a skill wins every task, the margin is what still shows a change.
- Against its own last version: `baseline.py vs-last <skill> --out DIR [--ref main] [--samples N]` runs this tree (arm Cur) and the brain at REF (arm Last), then judges Cur against Last and writes the margin to `judge-Cur-Last-summary.json`. Equal trees give the judge's noise band: a margin change inside it is not an improvement.
- Runs call the model, so `bash core/scripts/selftest.sh` skips them; `--baseline` runs them.
