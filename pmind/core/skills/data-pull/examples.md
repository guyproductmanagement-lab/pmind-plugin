# Worked example: Data pull

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "how many spaces hit a conflict copy in the first week?"

## What it does

1. Reads `company/data.md`; checks `knowledge/data/` for a pull of the same definition in the last 7 days; none
2. Pins the question, the definition (spaces with at least one Conflict copy / spaces active in the window), window 2026-11-18 to 2026-11-24, grain per space, and the falsifier
3. The `prod-pull` agent writes `01-conflict-spaces.sql` and its `.tsv` into `knowledge/data/2026-11-25-conflict-copies/`, staff space `space-0001` filtered out
4. A separate audit agent checks the join and window and returns pass; the session writes its verdict under Checked by in the README

## What came back

```
- Conflict copies are rare: 37 of 1,420 active spaces got one (2.6%) (01-conflict-spaces.sql, data to 2026-11-24, test accounts out, checked by audit agent, pulled 2026-11-25)
- Two spaces hold 9 of the 37; a lead, not a pattern
Appendix: knowledge/data/2026-11-25-conflict-copies/01-conflict-spaces.tsv
```

The numbers above are made up for the example.
