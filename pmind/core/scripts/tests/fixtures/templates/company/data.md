# Data config

Read by the `data-pull` skill and the `prod-pull` agent before any query. Fill every `<...>` field; a pull stops while any field in § Connection or § Read-only role still holds one. Leave a field as `none` when it does not apply; never delete a heading, the skill looks for them by name.

> Never put a password, token, key or full connection string with a secret in this file. Name where the secret comes from instead (an env var, a secrets manager, a CLI that makes a short-lived token).

## Connection

- Database: <Postgres / MySQL / Snowflake / BigQuery / none>
- Client: <psql / a CLI / an MCP server name>
- How to connect: <steps or a command with no secret in it, e.g. "psql with the host from env DB_HOST">
- Where the secret comes from: <env var name / secrets manager entry / short-lived token command>
- Network: <VPN or tunnel needed first / none>
- Which machine can reach it: <any / only the work laptop>
- Replica or primary: <read replica / primary; if primary, keep every query indexed and time-bounded>
- Limits: <max parallel queries, e.g. 4 / none known>

## Read-only role

- Role or user: <a read-only role name>
- Guard: <e.g. session runs with default_transaction_read_only=on / role has SELECT grants only>

## Schema notes

- Path: [`knowledge/data/schema-notes.md`](../knowledge/data/schema-notes.md)

## Metric definitions

- Path: knowledge/metrics/
<!-- Default: one file per KPI in knowledge/metrics/ (the metrics skill writes them). Change it only when definitions live elsewhere. -->
- Owner of the definitions: <role>

## Test accounts to exclude

> Exclude from every customer number. Same list for every grain. Real customers never go here. Ids beat names; give both.

| Account | Id | Why it is excluded |
| --- | --- | --- |
| <name> | <id> | <internal / sandbox / QA / demo> |

- Filter form: <e.g. `AND account_id NOT IN (...)` on the table's own account column>
- Also exclude: <staff users inside customer accounts, by a non-personal rule such as an email domain / none>

## Data source breaks

<!-- Optional. A date when a data source changed, so rows before and after it do not compare. One line per break: `- <YYYY-MM-DD>: `<files word>` <what changed>`, the files word being a word in the CSV's path (case-blind), e.g. `- 2026-03-01: `invoice` billing moved to a new system; amounts before it come from the old one`. make_config.py turns each line into gate.data.sourceBreaks; the gate warns when one shared data CSV spans the date. No line: the check is off. -->
- none

## Other data sources

| Source | What it answers | How counts come from it |
| --- | --- | --- |
| <product analytics tool> | <sessions, page use> | <only from its metric API, never from AI summaries> |
| <feature-flag tool> | <flag state, rollout share> | <live state only> |
