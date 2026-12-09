---
name: data-pull
description: >-
  Answer a product question with a read-only pull from the database or the product analytics tool, saved so anyone can re-run it, and report what we learn with every number sourced. Also reads out an experiment or a feature flag rollout. Use for "pull the numbers", "how many customers", "query the DB", "usage of X", "pull from Amplitude", "analytics numbers", "data pull", "check prod data", "how is the experiment doing", "flag readout", "did the rollout move X". Not for: defining or locking what a KPI means (use metrics); designing an experiment before it starts (use metrics).
---

# Data pull

Turns one question into a saved request (SQL, or an analytics query), raw output and a short readout. The source is read only; the brain keeps the receipts.

Worked example: [`examples.md`](./examples.md).

Config: [`company/data.md`](../../../company/data.md). Schema notes: [`knowledge/data/schema-notes.md`](../../../knowledge/data/schema-notes.md). Number rules: [`core/rules/data.md`](../../rules/data.md) § Before a number is quoted. SQL runs through the `prod-pull` agent ([`.claude/agents/prod-pull.md`](../../../.claude/agents/prod-pull.md)); an analytics pull follows § Analytics-tool route.

## Hard limits

- Read only. In an analytics tool: no saved charts, cohorts, dashboards or annotations; query and read only.
- SELECT only. No INSERT, UPDATE, DELETE, DDL, `COPY ... TO`, temp tables or functions that write.
- Connect only with the read-only role in `company/data.md`. Never write a password, API key or connection secret into any file.
- Every customer number excludes every account in `company/data.md` § Test accounts to exclude. Say which filter you used.
- No number leaves the pull folder without its source line (step 7).
- No PII in saved files: no person names, emails, phone numbers or IP addresses. Customer company names are fine.
- A number you cannot pull is parked with the query that would answer it. Never infer it. If the owner asks for a guess, give one and label it a guess.

## Steps

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `company/data.md` and `knowledge/data/schema-notes.md`. Then pick the route:
   - SQL: `company/data.md` § Connection names a database. Stop when any field in § Connection or § Read-only role still holds a `<...>` placeholder: name each field and say what to fill. Never connect on a guess.
   - Analytics tool: the question is about events, sessions or funnels, or § Connection says none, and COMPANY.md § Work tools row "Product analytics" (or `company/data.md` § Other data sources) names a tool. Follow § Analytics-tool route. That row still a `<...>` placeholder: name it and stop.
   - Warehouse or BI tool: COMPANY.md § Work tools row "Data warehouse and BI" names a connected tool and the question is about the company's own numbers. Same steps as § Analytics-tool route, against that tool.
   - Neither: stop. Say no source is configured, and that `/connect` sets up the analytics tool and `company/data.md` § Connection the database.
   If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
2. **Check first.** `ls knowledge/data/` and grep for the question's metric. A pull of the same definition from the last 7 days answers it: quote that, with its date. Older or a changed definition: pull again.
3. **Pin the question.** One line each, written in the folder README before any SQL:
   - Question, in the owner's words
   - Metric definition: numerator, denominator, what each counts. Take it from the metric definitions file in `company/data.md` when one exists; never invent a second definition.
   - Time window and as-of date
   - Grain: per account, per user, per day
   - Falsifier: the result that would prove the expected answer wrong
4. **Make the folder.** `knowledge/data/<YYYY-MM-DD>-<slug>/` with:
   - `README.md` from the template below
   - one `NN-<name>.sql` per query, numbered in run order; on the analytics route one `NN-<name>.request.md` per request instead
   - one `NN-<name>.tsv` (or `.csv`, or `.json` as the tool returned it) per query, the raw output, header row included
5. **Write and run the SQL** through the `prod-pull` agent. Brief it with the folder path, the file names, the test-account filter and the limits above.
   - Keep predicates on indexed columns. Never scan a large log or event table without a time bound.
   - A big query is split (per account, per week), never skipped and never given a timeout that drops it
   - An empty output file is a failure, not a zero. A zero is a header row plus a row that says 0.
   - Cannot connect: stop and report the error. Never hand the owner a command you can run.
6. **Review.** A fresh `audit` agent that did not write the SQL or the request checks joins (or the tool's event and property filters), date window, grain, the test-account filter and the definition against step 3. It changes nothing and returns its verdict: pass or fail, and why. The main session writes that verdict into the README under Checked by, word for word, with the agent and the date. The writer never signs off its own number. A fail goes back to step 5.
7. **Source every number.** Each quoted number carries: query or request file, newest date in the data, filters, reviewer, pulled date. Example: `412 active accounts (01-active.sql, data to 2026-05-03, test accounts out, checked by audit agent, pulled 2026-05-04)`.
8. **Report.** Lead with what we learn. Counts are the appendix.
   - One learning per line, the number that backs it after it
   - A learning from one account or one session is a lead, not a pattern; say so
   - Then the evidence checks from `core/rules/data.md` § How strong the evidence is: N, confounders, correlation only unless the method shows cause
   - Then the appendix: the table, or a link to the output file
   - A number going to leadership also passes [`core/rules/metric-definition-lock.md`](../../rules/metric-definition-lock.md)
9. **Update the schema notes.** A new table, join or trap you found goes into `knowledge/data/schema-notes.md` with the pull folder as its source.
10. **Learn,** per [`../_learn.md`](../_learn.md). Commit the brain: the pull folder, schema notes and lessons only.

## Experiment and feature-flag readout

Same steps, with these on top.

- Step 3 also pins: the flag or experiment name, the exposure rule (who counts as in each arm), start date, the primary metric, and the guardrail metrics. Write them before looking at results.
- One query counts exposure per arm. Arms more than 10% apart from the planned split: say so first; the readout may be broken.
- Compare arms on the same window and the same population. A before and after on one group is correlation, never cause; label it.
- Report per metric: arm A, arm B, difference, N per arm. Small N or a short window is a watch item, not a result.
- Name what else changed in the window (releases, pricing, an outage, a big account joining).
- End with one line: keep, roll back, extend, or not enough data. That line is a recommendation; the owner decides.
- Flag state comes from the flag tool's live state, not from a ticket that says it shipped.

## Analytics-tool route

Same steps, folder, review and footer as a SQL pull; these replace step 5.

- **Tool.** The connector `/connect` set up for COMPANY.md § Work tools row "Product analytics" (Amplitude, Mixpanel, PostHog, Google Analytics or another in `connectors/catalog.json`). No connector, or the call fails: ask the owner to export the chart or report and paste it, once.
- **Request file.** `NN-<name>.request.md` before the call: tool and project, report or chart type, event and property names, filters, window and time zone, the exact call with its arguments (or, for a paste, the chart name and where the owner exported it from, with the date).
- **Raw output.** `NN-<name>.json` or `.csv`, as the tool returned it or as pasted, unedited. An empty result is a failure, never a zero.
- **Counts** come from the tool's query or metric API, never from its AI summary or a chart's caption
- **Test accounts.** Exclude them with the tool's own filter (an existing cohort only, or a property on the account id) and name it in the README. The tool cannot filter them: say so under Known errors and label every number with it.
- **Definitions.** An event-based count follows the metric definition the same way SQL does; a tool's built-in metric with another definition is named as such, never quoted as the KPI.
- Footer: `41 conflict copies made (01-conflict-copies.request.md, Amplitude, data to 2026-11-24, test accounts out by cohort, checked by audit agent, pulled 2026-11-25)`

## README template

```markdown
# <Question in the owner's words>

- Date pulled: <YYYY-MM-DD>
- Asked by: <owner or teammate role>
- Definition: <numerator / denominator, or link to the metric definition>
- Window: <start> to <end>; newest date in the data: <date>
- Filters: test accounts out (<filter used>); <other filters>
- Checked by: <reviewer agent or person>, <date>, <pass / fail and why>

## What we learn

- <learning> (<number>, <file>)

## Known errors

- <what is wrong, which file, how to correct for it>

## Files it uses

| File | What it holds |
| --- | --- |
| 01-<name>.sql | <query> (analytics route: 01-<name>.request.md) |
| 01-<name>.tsv | <raw output> (analytics route: .json or .csv as returned) |

## Queries

<each query in a sql block, same text as the .sql file>
```

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| A count included internal test accounts and inflated every percentage | Hard limit: test-account filter on every query, named in the README |
| A pull exited 0 with an empty file and was read as zero | Step 5: empty output is a failure |
| A summary was a list of counts per account; the reader asked what we learn | Step 8: learnings first, counts as appendix |
| A number pulled before a definition change was quoted later | Step 2: a changed definition means pull again |
| The writer checked its own SQL and missed a join that doubled rows | Step 6: a separate reviewer signs off |
| A big query was given a timeout and silently skipped | Step 5: split it, never skip it |
| A pull went ahead with the read-only role still a `<...>` placeholder | Step 1: any placeholder in § Connection or § Read-only role stops the pull and names the field |
| The analytics tool was the only source, and the skill stopped at "database not configured" | Step 1 route pick; § Analytics-tool route |
| The review brief told the `audit` agent to write into the README, and that agent changes nothing | Step 6: the agent returns its verdict; the main session writes Checked by |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
