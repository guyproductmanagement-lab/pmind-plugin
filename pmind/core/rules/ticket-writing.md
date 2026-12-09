# Ticket and project writing

How tickets and projects get written in the ticket tool named in COMPANY.md § Work tools. Writes need the owner's yes (COMPANY.md § Write gates).

Two shapes, two rule sets:

- Issues and project descriptions that are not PRDs: this file, with [`core/templates/issue.md`](../templates/issue.md) for an issue; [`/tickets`](../../.claude/commands/tickets.md) splits a PRD into issues
- PRDs: [`core/templates/prd.md`](../templates/prd.md) and the T checks in [`core/skills/stress/checks/prd.md`](../skills/stress/checks/prd.md). Where they differ from this file, they win: the specific case goes in User story (T5), the evidence in Why (T8), not under "Some examples:"

## Tickets state the why

- Every ticket says why it exists: the customer or team problem, in one or two lines
- Plan at project level; tickets are the pieces

## Projects state success criteria

- Every project has plain success criteria: what is true for the customer when it is done
- Criteria are not metrics. One or two metrics per project at most, in their own section.

## Projects read plain

- A sales rep, an executive or a new hire understands it on first read
- Plain full sentences, not jargon fragments
- Product language: "we", "the customer", the product noun. Team names are fine where they are the path a problem travels. Never a person.
- No role after a name
- One MVP behavior; leave breadth out
- No statistics in the description: counts and ratios live in the measurement files
- Issues: customer cases stay, as short sub-bullets under "Some examples:", figures stripped
- Mechanism stays: "every 24 hours", "logged". That is not a statistic
- Say each behavior once. If WHAT, HOW and SUCCESS CRITERIA restate one behavior, keep it where it belongs.
- De-slop means fewer words. A pass that rewords at the same length did not run.
- Rewriting a description: redo only the sections asked; leave hand-edited sections verbatim

## No dates, no people, unless asked

- Never add a target date, due date, assignee or lead unless the owner asks. COMPANY.md § Write gates may set this per company.
- Never ask the owner to set one. A project with no date is not incomplete.
- Dates and owners the owner set are theirs: read and quote them, never change them

## Milestones name the work

- One line: what the work is and what it is for. No screens, components, states or acceptance lists.
- No milestones unless clearly relevant. Never add or rename milestones the owner did not give.
- Named "M1: <outcome>" in time order

## Bullet marker

- Use COMPANY.md § Ticket defaults first; PERSONAL.md is the fallback
- Checkbox rows may come back in the tool's own form; accept it

## PRD de-slop patterns

- Headers verbatim from the template, in the case PERSONAL.md § Writing taste, PRD headers, sets
- Split distinct reasons into separate bullets
- No decorative adjectives; say what the thing does
- Concrete noun over grading: "retries, dedup, dead-letter", not "delivery holds up"
- State the metric; no sentence explaining what kind of metric it is
- Claim only the central scope; do not pad with adjacent capabilities
