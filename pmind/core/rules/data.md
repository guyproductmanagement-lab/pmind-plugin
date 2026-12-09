# Working with data

Which system owns each number, what counts as evidence, and the checks a number passes before anyone quotes it.

> Number looks wrong? Trace it to source; never hand-tweak the output.

## Which system owns each number

<!-- One row per tracked metric or domain. When two systems give different values, treat the gap as a finding, not as rounding. Tools come from company/COMPANY.md § Work tools. -->

| Domain | Source of truth | Notes |
| --- | --- | --- |
| Delivery | <ticket tool> | read-only without a yes |
| Product docs and specs | this brain, `knowledge/` | |
| Customer interviews | <transcript tool> | see [`discovery.md`](./discovery.md) |
| Product usage | <analytics tool> | test accounts excluded, `company/data.md` § Test accounts to exclude |

## How strong the evidence is

- Usage numbers, surveys and totals show things moving together, not one causing the other, unless the method proves cause
- Before adding one as evidence, check:
  - How many: write the real N. A small N goes on the watch list; it confirms nothing
  - What else moved: a launch, an outage, a season or a big account landing in the same weeks
  - Truly separate: the same group saying the same thing in two places counts once
- In doubt, land it as a watch item with its caveats: N, correlation only, what would make it causal
- Never raise confidence on one correlational signal

## Before a number is quoted

- A separate agent that did not write the query reviews it: joins, date window, grain, test accounts excluded
- The writer never signs off its own number
- Every reported number carries a footer: query or tool call (file path), newest date in the data, filters, reviewer, pulled date
- AI summaries from an analytics tool are leads, never counts
