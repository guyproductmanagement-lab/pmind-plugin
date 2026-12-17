---
allowed-tools: Read,Glob,Grep,Bash(py -3 core/scripts/scores.py score),Bash(py -3 core/scripts/scores.py prune),Bash(python3 core/scripts/scores.py score),Bash(python3 core/scripts/scores.py prune)
disallowed-tools: Edit,Write,WebFetch,WebSearch
permission-mode: dontAsk
max-budget-usd: 1
---
Monthly prune for the PM Brain at @BRAIN@. Today is @TODAY@.
You run headless. Nobody will answer a question; decide by the brain's rules.

FIRST
Read @BRAIN@/core/skills/_learn.md, section Monthly prune. Follow it, except where the limits below are stricter.

LIMITS
- Run only these two commands, from the brain root, in this order: `py -3 core/scripts/scores.py score`, then `py -3 core/scripts/scores.py prune` (`python3` in place of `py -3` on Mac and Linux)
- The script writes the only two files this job may change: knowledge/org/scores.md and drafts/@TODAY@-prune.md
- Write and edit nothing yourself
- Move, archive or delete nothing; the owner picks from the list at the next /load
- No posts, sends, ticket changes or commits
- If drafts/@TODAY@-prune.md already exists, stop and reply "already run today"

When done, reply with one line: the draft's path and how many candidates it lists per kind (harmful, stale, unused, near-duplicates, dead cites, promote). A command failed: its exit code and last error line instead.
