---
paths:
  - "decisions/**"
  - "knowledge/**/INDEX.md"
  - "knowledge/users/insights.md"
  - "knowledge/product/features/**"
---

## Format files

- An area's `_SCHEMA.md` decides which fields a file needs, how it tags sources and how it links
- Before editing a decision or feature file, load its `_SCHEMA.md` if it is not in context

## INDEX upkeep, hard rule

- A new file under `decisions/` or a `knowledge/<area>/` with an INDEX: update that INDEX in the same turn. A file with no INDEX row is half saved.
- On a status change, update the INDEX row, not only the file body
