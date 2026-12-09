# auto-title

- Titles an untitled session with the first three words of its first real prompt, then swaps in Haiku's 2-3 word title on the next prompt
- Every 5 real prompts Haiku is asked again; the title changes only when the overall work moved on
- A title set by hand stays for good, unless it is harness words ("Subagent Handback")
- Rules: the file config `titles.rulesFile` names (relative to `brainRoot`), its "Session title rules" section only, with the newest `titles.examplesKept` example lines
- Fires, each naming `checks.<id>.rule`: `harness-title` (block), `hand-title` and `retitle` (allow)
- Test: `claude plugin validate --strict core/mods/auto-title`, `claude plugin test core/mods/auto-title`

## Setup

```bash
claude plugin install auto-title@pmind
```
