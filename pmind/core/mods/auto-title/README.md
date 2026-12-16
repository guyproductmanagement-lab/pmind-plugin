# auto-title

- Titles an untitled session with the first three words of its first real prompt, then swaps in Haiku's 2-3 word title on the next prompt
- Every 5 real prompts Haiku is asked again; the title changes only when the overall work moved on
- A title set by hand stays for good, unless it is harness words ("Subagent Handback")
- Rules: the file config `titles.rulesFile` names (relative to `brainRoot`), its "Session title rules" section only, with the newest `titles.examplesKept` example lines
- No `titles.rulesFile`: `~/.claude/auto-title/titles.md`, else the seed rules in `hooks/title-seed.ts`
- A prompt that comments on the title is appended verbatim, with the date, to the rules file under "Session title corrections", which every later ask reads
- "The title should be X" or "rename the session to X" sets X and keeps it; "keep the title" keeps the current one; "bad title" and other comments ask again for a different title
- Options: `model` (default `claude-haiku-5-5`), `learnFromComments` (default on)
- Fires, each naming `checks.<id>.rule`: `harness-title` (block), `hand-title`, `retitle` and `feedback` (allow)
- Test: `claude plugin validate --strict core/mods/auto-title`, `claude plugin test core/mods/auto-title`

## Setup

```bash
claude plugin install auto-title@pmind
```
