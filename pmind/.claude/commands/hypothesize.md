---
description: "Open or refresh the hypothesis file for a feature: before launch across the five risk areas, or after launch from what the data or calls show. Use for /hypothesize, \"hypothesize\", \"open hypotheses for X\", \"why did X drop\", \"refresh the hypotheses\", \"what do we believe about X\"."
---
# /hypothesize: open or refresh beliefs

Runs the `discovery` skill § E end to end and writes `knowledge/users/hypotheses/<slug>.md`. For a quick scan of which risks are covered, use [`/risk`](./risk.md). Brain root: see [`load.md`](./load.md).

Input: a feature slug (`/hypothesize <slug>`), a problem (`/hypothesize "week 2 retention fell"`), an existing hypothesis file to refresh, or a launch watch at its check (`knowledge/product/launches/<slug>.md`, from `release-notes` § Launch watch, step W3).

## Steps

1. **Load.** Read `lessons/hypothesize.md`, then [`core/skills/discovery/SKILL.md`](../../core/skills/discovery/SKILL.md) § E and [`knowledge/users/hypotheses/_TEMPLATE.md`](../../knowledge/users/hypotheses/_TEMPLATE.md).
2. **Pick the mode.**
   - Pre-ship (no launch yet): all five areas, `discovery` § E step 17
   - Post-ship (a number or a call pattern moved): beliefs that would explain it, Came from names the data, step 18
   - Launch check (a launch watch reached its check date): first read the watch's § Verdict. Blank, or State not `checked`: stop, and send the owner to `release-notes` § Launch watch, step W3, which reads the metric, writes the verdict and then runs this mode. Never fill the verdict here. Written: copy each for and against line of the watch's Evidence into the matching hypothesis as Evidence for it or against it, keeping its date and source tag; neutral lines stay in the watch. Move How sure or State only as that hypothesis's Moves when line allows. A watch verdict of unclear moves nothing; add what would settle it under Unknowns. Set the hypothesis file's Updated date.
   - File exists: refresh. Add new evidence rows, flag hypotheses with no new evidence in 30+ days, open new ones where evidence built up
3. **Gather evidence** from digests in `knowledge/users/voc/calls/` and `knowledge/org/meetings/`, data pulls in `knowledge/data/`, and decisions that bound the feature. Each row ends in a source tag.
   - A `[src: measured, <system>, <date>]` row needs its receipt: a `data-pull` folder in `knowledge/data/`, or for a launch reading the query saved in the watch's § How to read it. A new number comes through [`data-pull`](../../core/skills/data-pull/SKILL.md), never read off a system here
4. **Write the file** per `discovery` § E steps 19 to 21: count the tags, start low, add the INDEX row the same turn. The provenance hook blocks untagged rows.
5. **Report:** hypotheses opened and refreshed, by area; the 1 or 2 closest to promotion; any area with none; any clash with a non-goal or a recent decision.
6. **Promote** only when evidence meets the decision trigger: `discovery` § E step 23, then [`/decide`](./decide.md).

## Limits

- Never promote at creation
- Summaries ("3 calls, mixed views") go under Unknowns, never Evidence
- No outside signal: `[src: hunch, <owner>, YYYY-MM-DD]`; never invent a source

## Learn and improve

Lessons: `<brain>/.claude/commands/lessons/hypothesize.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md).
