---
description: "Log a decision: draft decisions/YYYY-MM-DD-<slug>.md from the evidence trail, link the hypothesis it resolves, and ask for sign-off. Use for /decide, \"log the decision\", \"record this call\", \"we decided X\", \"let's decide X\", \"draft the decision\"."
---
# /decide: record a decision

Task type C ([`core/rules/task-types.md`](../../core/rules/task-types.md)), run through the `prioritize` skill § B. Brain root: see [`load.md`](./load.md).

Input: a slug (`/decide <slug>`) or a one-line framing (`/decide "ship export before import"`). Name the hypothesis it resolves if there is one.

## Steps

1. **Load.** Read `lessons/decide.md`, [`core/skills/prioritize/SKILL.md`](../../core/skills/prioritize/SKILL.md) § B and [`decisions/_SCHEMA.md`](../../decisions/_SCHEMA.md).
2. **Pick the path.**
   - Several candidates and no pick yet: `prioritize` § A first, then come back
   - "Synthesize, then decide": the case first (task type B), pause for the owner, then this command
   - One choice to record: go on
3. **Draft** per `prioritize` § B steps 8 to 14: choices on the table, evidence bullets each ending in a source tag, Out of scope, a Reopen if condition you could observe, Still unknown, the hypothesis link back, the INDEX row.
4. **State:** `pending` unless the owner said it is decided.
5. **Pre-save check** from the schema: rows and tags counted and equal, links resolve, State from the schema's table. The provenance hook blocks a file that fails.
6. **Ask for sign-off** per `prioritize` § B step 15: the file path, the decision in one line, the reverse condition, anyone named who has not been asked, any clash with strategy or a past decision. Then: apply as drafted, edit, or no.

## Limits

- Decisions are append-only; reversing one is a new decision that supersedes it
- A decision that changes `knowledge/strategy.md` needs the owner's yes first
- Never write to a ticket tool or post the decision (COMPANY.md § Write gates)

## Learn and improve

Lessons: `<brain>/.claude/commands/lessons/decide.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md).
