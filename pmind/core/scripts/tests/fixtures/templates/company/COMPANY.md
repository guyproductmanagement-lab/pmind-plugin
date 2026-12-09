# Company config

Read at the start of every session, after AGENTS.md. Fill every `<...>` field. Leave a field as `none` when it does not apply; never delete a heading, skills look for them by name.

<!-- The installer interview fills this file. Edit by hand any time; the brain reads it fresh each session. -->

## Company

- Name: <Company name>
- Product, one line: <what the product does, for whom>
- Customers: <who buys and who uses it, e.g. "IT leads at mid-size firms">
- Stage and size: <e.g. "Series B, 120 people" / "public, 5,000 people">
- Product terms file: [`product-terms.md`](./product-terms.md)
- Feature names come from: <docs, the app's navigation, a glossary>
<!-- The product terms file holds the real names of features, pages, columns and fields. Skills map competitor features and changelog items to these names. Never invent a product name that is not in it. -->

## People and roles

<!-- One row per person the brain needs to know. Role is what they own, not their title. "Reader of" lists artifacts they read (planning-period review deck, weekly post). -->

| Name | Role | Reader of |
| --- | --- | --- |
| <name> | <manager of the owner> | <planning-period review deck> |
| <name> | <engineering lead, team X> | <PRDs for team X> |
| <name> | <design lead> | <design handovers> |
| <name> | <sales or customer success lead> | <weekly changelog> |

- Teams, in display order: <Team A>, <Team B>, <Team C>
- Name the team, never a person, in anything shared outside the owner: <yes / no>

## Work tools

<!-- Where each kind of truth lives. Skills read this to pick a connector. "none" means the skill skips that source.
  The Tool cell names the tool; Notes says how the brain uses it. core/scripts/connect.py adds a row per kind of tool on first pick, including kinds from company/connectors-extra.json. A Tool cell can name its own connector prefix in brackets, for an MCP server you added yourself: "Jira (mcp__atlassian__)", "Mattermost (mcp__mattermost__)"; core/scripts/connect.py writes it when you pick the MCP server route. Without one, core/scripts/make_config.py uses the prefix of the route connectors/catalog.json lists for the tool, such as mcp__atlassian__ for Jira, or guesses the claude.ai connector name, such as mcp__claude_ai_Linear__. Check `claude mcp list` when unsure. -->
<!-- Team chat: only the Slack send tools are known for sure (claude.ai connector mcp__claude_ai_Slack__; Slack's Claude Code plugin is mcp__plugin_slack_slack__, same tool names, not yet confirmed). For any other chat tool, check the warning make_config.py prints, and confirm the send tools (docs/mods.md § make_config.py). -->

| Domain | Tool | Notes |
| --- | --- | --- |
| Tickets and projects | <Linear / Jira / none> | |
| Team chat | <Slack / Teams / Google Chat / Discord / Mattermost / none> | Where the brain offers to ask about unclear items, with a yes |
| Meeting transcripts | <any meeting tool / none (paste transcripts)> | |
| Product analytics | <tool / none> | |
| Docs and specs | this brain, `knowledge/` | |
| Slides | <Google Slides / none> | |
| Calendar | <Google Calendar / Outlook / none> | /brief reads today's and tomorrow's events; 1:1 prep a day ahead |
| Code repo | <path or URL, read-only, default branch name> | used by the optional `code-read` agent |
| Production database | <none, or read-only connection notes> | used by the optional `prod-pull` agent |

## Design and prototypes

- Design rulings, the one home: [`design/DESIGN-DECISIONS.md`](./design/DESIGN-DECISIONS.md)
- Where the design system lives: [`design/design-system.md`](./design/design-system.md)
- Prototype repo, flags, publish and demo data: [`prototype.md`](./prototype.md)

## Channels

<!-- Chat channels skills read. The brain reads them; it never posts without the owner's yes. -->

| Purpose | Channel |
| --- | --- |
| Product launches and updates | <#channel> |
| Raw list of merged changes | <#channel / none> |
| Customer-reported bugs | <#channel / none> |
| Competitor news | <#channel / none> |

- Changelog scope: features-and-integrations
<!-- The release-notes skill reads this line. Presets: features-and-integrations, features, all-customer-visible, custom (core/skills/release-notes/SKILL.md § Scope). -->

## Ticket prefixes

<!-- Prefixes the brain sees in ticket and project ids, so it can tell them apart. -->

- Projects: <PROJ->
- Issues by team: <TEAM1->, <TEAM2->

## Ticket defaults

<!-- Fields the brain sets on every new ticket. A field left as <...> or none stays unset; the brain never fills it with the tool's default or a guess. -->

- Bullet marker: <* / ->
- Priority on new tickets: <none / low / medium / high>
- Team: <team name / none>
- Labels: <label, label / none>
- Jira project key: <KEY / none>
- Issue type: <Story / Task / none>
<!-- Jira only: the project key and issue type a new ticket gets. Other ticket tools: none. -->

## Quarter dates

<!-- Many companies do not use calendar quarters. Skills date plans and retros by these. -->

| Quarter | Starts | Ends |
| --- | --- | --- |
| <Q1> | <YYYY-MM-DD> | <YYYY-MM-DD> |
| <Q2> | <YYYY-MM-DD> | <YYYY-MM-DD> |
| <Q3> | <YYYY-MM-DD> | <YYYY-MM-DD> |
| <Q4> | <YYYY-MM-DD> | <YYYY-MM-DD> |

- Quarters: <calendar / the month Q1 starts>
- Planning period length: <2 weeks / none>
<!-- A planning period is your sprint, cycle or iteration. "none" means plans are dated by quarter only. -->

## Write gates

<!-- Systems the brain may read freely but must not write to without the owner's explicit yes. One yes covers that piece of work for the session. -->

- Needs a yes before any write: <ticket tool>, <team chat>, <shared sheets>, <slides>
- Never write at all: <e.g. the production database>
- Never add to a ticket or project without being asked: <dates / assignees / priority / none>
- Writes without asking: none
<!-- none (default): every connected tool asks before each write. Or tool names, comma separated, the brain may write to without a yes. -->

## Test or internal accounts

- Test accounts to exclude from metrics: [company/data.md § Test accounts to exclude](./data.md)
<!-- One home, so every metric and query excludes the same accounts. Do not list them here. -->

## Competitor tiers

<!-- How the owner ranks competitors. The competitors skill weighs gaps by tier. -->

- Tier 1, direct: we meet them in deals
- Tier 2, close: same buyer, different origin, or new entrants
- Tier 3, adjacent: almost always unimportant
- A Tier 3 signal alone never drives a product idea
- Tier 1 names: <competitor, competitor / none>
- Tier 2 names: <competitor, competitor / none>

## Skill rules

<!-- Where each skill finds its own files, when they live outside its folder. One row per skill, and per kind for a skill that has kinds (stress: prd, deck, changelog). Rules folder: every rules file in it is read before step 1. A blank cell, a <...> cell or no row: the file next to the skill's SKILL.md (core/skills/_learn.md § Where a skill's files live). "none" in Rules folder means the skill has no rules folder. PERSONAL.md § Skill rules holds rows for the owner's own rules. -->

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| <skill> | <kind / none> | <folder / none> | <path / blank> | <path / blank> | <path / blank> |

## Paths

<!-- Brain files whose path here differs from the default a skill names. A skill that names a default path checks this table first. -->

| What | Default | Path here |
| --- | --- | --- |
| Competitor gaps passes | `knowledge/market/competitor-gaps-YYYY-MM-DD.md` | <path / default> |
| <what the file holds> | <default path> | <path in this brain> |

## Repos

<!-- Folders the gate mod treats apart, as paths on each machine (`~/` allowed). Shared: working trees parallel agents share, so no stash, checkout, restore or reset there. History: trees whose history the owner keeps; recursive deletes and history rewrites ask. Read only: no edits, runs or pushes. Push locked: edits run, pushes are denied. Code staging: where code is staged for review. Prototype rows are lower-case path fragments matched anywhere in a path. "none" leaves a row empty. -->

| What | Paths | Notes |
| --- | --- | --- |
| Shared | <`path`, `path` / none> | |
| History | <`path` / none> | |
| Read only | <`path` / none> | |
| Push locked | <`path` / none> | |
| Code staging | <`path` / none> | |
| Prototype folders | <`/fragment/` / none> | |
| Prototype source | <`/fragment/` / none> | |

## Generated files

<!-- Files a script writes, never a hand. Repo: the folder name of the repo the file is in. Hand edit: deny refuses a hand edit, warn lets it run with a note. -->

| Id | File | Repo | Written by | Hand edit |
| --- | --- | --- | --- | --- |
| <done-log> | <`knowledge/org/done-log.md`> | <`brain folder name`> | <`script path`> | <deny / warn> |

## Locks

<!-- One row per lock the gate mod enforces. Tool or command: tool or bash, then a regex in backticks, a pipe written as \|; add "case-blind" for the i flag. Answer: deny, ask or warn. Rule: the rules file and section the answer names. Quote: that rule's own words, in double quotes. -->

| Id | Tool or command | Answer | Rule | Quote |
| --- | --- | --- | --- | --- |
| <id> | <tool `^regex$`> | <deny / ask / warn> | <core/rules/file.md § Section> | <"the rule's words"> |

## Skill triggers

<!-- Extra words that should start a skill, such as company names in an ask ("message to <manager>"). The owner's own spellings go in PERSONAL.md § Skill triggers. -->

| Skill | Extra trigger words |
| --- | --- |
| <skill> | <"word", "word"> |

## Templates

<!-- Company templates a skill fills, when they differ from the engine's core/templates/ folder. -->

| Template | Path |
| --- | --- |
| PRD | <path / core/templates/prd.md> |
| Product update | <path / core/templates/product-update.md> |

## Check settings

<!-- Settings a check reads beyond its rule, one row each: checks.<id>.<setting> in brain.config.json. Value: backticked items. Setting "Rule" gives the home of a check whose rule sits in AGENTS.md, where front matter would load in every session. -->

| Check | Setting | Value |
| --- | --- | --- |
| <check id> | <Rule / setting name> | <`file.md § Section` / `value`, `value`> |
