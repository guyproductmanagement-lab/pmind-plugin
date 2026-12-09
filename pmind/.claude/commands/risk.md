---
description: "Five-area risk scan on a feature, plan or draft PRD: value, usability, feasibility, viability, other. Shows which risks have a hypothesis and evidence, and stubs the gaps. Use for /risk, \"risk scan\", \"what could kill this\", \"what are the risks of X\", \"which risks have we not tested\"."
---
# /risk: five-area scan

A scan and a report, run through the `discovery` skill § E. To write or refresh the full hypothesis file, use [`/hypothesize`](./hypothesize.md). To check an artifact's text for holes before it goes out, use the `stress` skill. Brain root: see [`load.md`](./load.md).

Input: a feature slug (`/risk <slug>`), a plan, or a pasted draft PRD.

## Steps

1. **Load.** Read `lessons/risk.md`, then [`core/skills/discovery/SKILL.md`](../../core/skills/discovery/SKILL.md) § E and its step 16 loads: the feature file, `knowledge/strategy.md` § Non-goals, `knowledge/users/insights.md`, decisions that bound the feature, and `knowledge/users/hypotheses/<slug>.md` if it exists. A pasted PRD with no feature file: copy it to `source/docs/` first.
2. **Rate each area:** value, usability, feasibility, viability, other. Status is one of: has hypothesis, stub drafted, confirmed, demoted. Add one line on what is missing.
3. **Stub the gaps** per PERSONAL.md § Autonomy setting, following `discovery` § E steps 17, 19 and 20:
   - Act and tell: write the stub into the hypothesis file and its INDEX row the same turn
   - Propose and wait: show the stub; write nothing until the owner says yes
4. **Leave alone** any area that already has a hypothesis with fresh evidence.
5. **Report:** one line per area, then the 1 to 3 tests worth most, then any non-goal the feature touches.

## Limits

- A stub starts with State open and How sure low; never promoted at creation
- A stub with no outside signal is tagged `[src: hunch, <owner>, YYYY-MM-DD]`; a strategy clause is linked by section
- An area with nothing found says "no risk found, monitor"; never leave it blank

## Learn and improve

Lessons: `<brain>/.claude/commands/lessons/risk.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md).
