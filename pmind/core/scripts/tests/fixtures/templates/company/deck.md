# Deck config

Read by the `deck` skill before it builds a deck, and by `stress` for type deck. Fill every `<...>` field; `none` when it does not apply. Never delete a heading; the skills look for them by name.

Setup (core/scripts/start.py, more setup) asks three deck questions: the theme, one Kinds row per deck you make, and the roadmap sheet. Fill the rest by hand any time.

## Deck look

- Slides theme or master deck: <name or deck id / none>
- Background: <colour / theme default>
- Slide count for a meeting deck: <e.g. 4 to 5 / none>

## Kinds

<!-- One row per kind of deck the owner makes. Model: the last deck of that kind, which a new one copies. -->

| Kind | Model deck | Structure | Reader | Sources |
| --- | --- | --- | --- | --- |
| <planning-period review> | <path or deck id> | <slide order> | <who it is presented to> | <ticket tool, roadmap sheet> |

- Working folder per deck: <path pattern, e.g. drafts/<date>-<kind>-deck/README.md / none>

## Default structure

<!-- Used only when a kind has no earlier deck and no Model deck: a first deck. One `## ` slide per item, in this order. Once a deck of the kind exists, it is the model and this table is not read. Change a row to fit your company; add a row for a kind of your own. -->

| Kind | Slides, in order |
| --- | --- |
| Planning-period review | Shipped; Slipped; Next; Asks; Metrics |
| Kickoff | Why; What; Who; Plan; Risks to decide |
| Roadmap | Now; Next; Later; What may change (core/templates/roadmap.md § 5. Disclaimer) |
| Customer roadmap | Built; Building; Next quarter; Rest of the year |

## Sources

- Roadmap sheet: <sheet id and tab / none>
<!-- none: the deck reads the Now and Next columns of the newest roadmap draft, drafts/<date>-roadmap-<slug>.md (the roadmap skill writes it). -->
- Ticket-tool initiative or project group the deck covers: <name / none>
- Other sources: <list / none>

## Owned by others

<!-- Slides or sections another person keeps. The skills skip them: no fixes, no flags. -->

| Section | Owner |
| --- | --- |
| <section / none> | <name> |

## Save

- PDF copy: <only when asked / every deck>
- After a PDF save, check its page count matches the deck: yes
