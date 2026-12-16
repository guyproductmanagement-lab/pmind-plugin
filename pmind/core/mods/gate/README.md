# gate

- One PreToolUse door: the lock table from config `locks`, the read-time blocks (stale reads of the read-only repos, the private `self/` folder), git discard denies in shared and code trees, machine denies from config `machines`, denied agent types
- brain-guard warns before the write; PII and test-account data hand-offs stay denied; no message after a Write
- The send door (`hooks/send-door.ts`, `hooks/send/`): the ticket guard and PRD checks, write gates, ship.py receipts on sends, ticket writes and clipboard copies, the `send` rows of `checks.json`
- The ticket guard's field and create checks cover Linear's `save_*` tools and Jira's `createJiraIssue`, `editJiraIssue` and `transitionJiraIssue` (Atlassian Rovo MCP, fields read one level into `fields` and `additional_fields`); read-live-first and the PRD checks are Linear only
- A publish denied only by meta-scan rows passes once when the owner's own prompt says "publish anyway" (or send, post, ship, share anyway); the hits ride along as warns ([core/rules/published-artifact-gate.md](../../rules/published-artifact-gate.md) § When a hit is subject matter)
- `hooks/decide.ts` is the one permission decider and logs each dialog that reaches the owner to `~/.claude/permission-watch/log.jsonl` (`hooks/permission-log.ts`)
- Every value comes from `brain.config.json` through `hooks/data.ts`; the gate's own keys sit under `gate` (see `GateKeys` there)
- Tests: `claude plugin test core/mods/gate` on the acme fixture in `tests/`; which checks a real config turns on: `node core/mods/gate/tests/status.mjs <brain.config.json>`

## Setup

```bash
claude plugin install gate@pmind
```
