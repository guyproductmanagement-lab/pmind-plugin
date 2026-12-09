---
paths:
  - "drafts/**"
  - "archive/**"
---

### Archive done work

- Archive done work verbatim, never delete it, and log one dated line in [`archive/README.md`](../../archive/README.md) § Log in the same commit
- Tiers: [`core/rules/archiving.md`](../../core/rules/archiving.md)

### A draft a canonical file depends on is not a draft

- `drafts/` is working memory, never a canonical home
- A fact whose cited home is a draft is unpromoted: carry it into its canonical file before archiving the draft
- Before archiving a draft, promote any number, date, ticket id or owner's words it alone holds
- A draft with no inbound links from outside `drafts/` can be archived on sight
- `source/` never links into `drafts/`. If a draft cited from `source/` is archived, retarget that link, link target only
- Every `drafts/` file the brain writes gets `/deslop` before it is shown
