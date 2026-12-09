# How artifacts read

What an artifact must look like. The banlist and tightening tests are in AGENTS.md § Output style; taste is in `personal/PERSONAL.md` § Writing taste.

## Legible to the target reader

- Write in the reader's vocabulary: engineers in the entities, pages and fields they work with; executives in outcomes
- Short is not legible. A tight line of jargon the reader cannot act on still fails.
- Before saving a spec, check each requirement points at something the reader can find in their system
- Product names come from the product terms file named in COMPANY.md

## Register

- Register sets grammar, not length. "Reads plain" means full sentences, never longer text.
- Notes and short fields follow PERSONAL.md § Writing taste, Notes and short fields: plain sentences by default; telegraphic drops articles and lead-ins and keeps the load-bearing words
- Project and PRD descriptions are full plain sentences for a general reader
- In a multi-answer doc (survey, form, table), read the sibling cells first and match their voice

## PRD layout

Template: [`../templates/prd.md`](../templates/prd.md). Headers in template order, in the case PERSONAL.md § Writing taste, PRD headers, sets (as the template writes them by default). Stress checks: the `stress` skill with `core/skills/stress/checks/prd.md`.

## Stale text gets fixed

- Text out of date against a later decision of the owner, or against verified ground truth, gets corrected without asking
- Not frozen text (PERSONAL.md § Frozen text): an approved line changes only when its author changes it
- Not a lift of a write gate (COMPANY.md § Write gates)
- Not a licence to guess: if the newer truth is not verified, flag the staleness
- Superseded text is archived verbatim, never deleted

## Decision records

[`../../decisions/_SCHEMA.md`](../../decisions/_SCHEMA.md) is the format and the authority. Read it before writing a decision file.
