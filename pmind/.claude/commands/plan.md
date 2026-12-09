---
description: "Turn a new goal into a discovery plan in six blocks: known facts, open assumptions, people to interview, hypotheses to open, tests in order, and the moments a choice gets made. Use for /plan, \"plan this objective\", \"how do we hit X\", \"discovery plan for X\", \"we need to move X by Y\"."
---
# /plan: from objective to discovery plan

Runs the `metrics` skill § B with [`core/templates/discovery-plan.md`](../../core/templates/discovery-plan.md). Brain root: see [`load.md`](./load.md).

Input: an objective. Example: `/plan cut first-week drop-off by 20% this quarter`.

## Steps

1. **Load.** Read `lessons/plan.md`, [`core/skills/metrics/SKILL.md`](../../core/skills/metrics/SKILL.md) § B and its step 8 loads: `knowledge/strategy.md`, the KPI files in `knowledge/metrics/`, `knowledge/users/insights.md`, hypotheses in the area, and decisions that bound it.
2. **Lock the number.** The objective's metric must be a locked KPI ([`core/rules/metric-definition-lock.md`](../../core/rules/metric-definition-lock.md)). Not locked: run `metrics` § A first, or mark the plan blocked on it.
3. **Fill the six blocks** per `metrics` § B steps 9 and 10, into `drafts/YYYY-MM-DD-plan-<slug>.md`. Each row in blocks 1 and 2 ends in a source tag.
4. **Add the bounds:** the non-goals from `knowledge/strategy.md` that limit the plan, and the people whose buy-in it needs (each a [`/prep`](./prep.md) before the talk).
5. **Could this be a mistake:** one paragraph on how the plan could be the wrong bet; the test for that runs first.
6. **Hand over** per `metrics` § B step 11. On the owner's yes, hypotheses go to [`/hypothesize`](./hypothesize.md) and decision points to [`/decide`](./decide.md) as pending.

## Limits

- No current value for the metric: say so and name the pull that would get it (`data-pull` skill); never guess one
- Never open tickets or book meetings from the plan (COMPANY.md § Write gates)

## Learn and improve

Lessons: `<brain>/.claude/commands/lessons/plan.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md).
