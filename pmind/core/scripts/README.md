# Scripts

The engine's scripts: the de-slop helpers `/deslop` runs, setup, install and upgrade, the checks and the self-test. Python 3, standard library only. On Windows run `py -3` where the docs say `python3`. `selftest.sh` fails when a script here has no row below.

| Script | Does |
| --- | --- |
| `deslop.py <file>` | Stage 1: applies only rewrites that cannot change meaning (curly quotes, filler, chatbot tails; em dashes, bullet markers and bullet periods as PERSONAL.md § Writing taste sets them) |
| `deslop.py --worklist <file>` | Stage 2: one JSON record per judged item: long, compound or multi-sentence bullets, vague words, bold lead-ins |
| `deslop.py --dest ticket\|answer\|internal\|artifact <file>` | Where the text goes, default `internal` (`linear` is an alias for `ticket`). `ticket` also rewrites bullets to the ticket marker (`*`, or `-` with config `ticketTool.bulletMarker`); `answer` and `artifact` strip a leading list marker to a bare line |
| `deslop.py --selftest` | Runs the fixture corpus in `deslop-fixtures.txt` |
| `deslop_verify.py <before> <after>` | Stage 4: every fact in the before text is still in the after text, and the cut clears the floor. Writes no receipt; `ship.py` does |
| `deslop_facts.py <after> <sources...>` | Stage 5: lists every number, date, name, quote or link in the after text that no source holds |
| `deslop_structural.py` | Shared parsing and counting, imported by the others |
| `start.py` | Setup interview: asks the questions in `core/installer/questions.json` and fills COMPANY.md, PERSONAL.md, strategy.md and leak-terms.txt; `--dry-run` shows the changes, `--answers <file>` skips the questions. The answers format is [`../installer/answers.example.json`](../installer/answers.example.json); its installer-only ids (`install.*`) are listed as not written: fill those sections by hand, or run /connect for tools. A company name of `none` skips the company, tools and gates questions. Ends by running `make_config.py` |
| `ship.py <draft>` | The last step before a send: the worklist on the draft as written (a kind's `flag_dest` sets which flags run), then fixes, the check library's ship rows (`company/checks.json`, merged into `checks.json` next to `brain.config.json`), the fact and name checks, then a receipt the gate mod reads; `--check` reports only, writes nothing; exit 1 on a block or an empty check library |
| `artifact_gate.py <file>...` | The check library's rows and the measured voice checks on a rendered file (HTML, PDF, office files); exit 1 on a block or an empty check library |
| `make_config.py` | Writes `brain.config.json`, the one config every mod reads; `--check`, `--stdout`, `--register`, `--tools <file>`; hand edits go under `overrides` ([`../../docs/mods.md`](../../docs/mods.md) § make_config.py) |
| `carry_check.py <old>... --into <new>... [--allow <file>]` | Every non-blank line of each old file is a line in one of the new files, word for word (front matter name:, metadata:, type: skipped); `--allow` lists lines allowed missing, each with ` # reason`; exit 1 on any missing line |
| `mod_versions.py [--brain <dir>] [--fix]` | `/load full` step 5: each mod's version in the brain's marketplace against the installed plugin; `--fix` runs `claude plugin update` on a mismatch and prints a `FAILED:` line when the version is still old |
| `check_cites.py <root> [--ignore <file>]` | In core/mods/, core/scripts/, .claude/, core/skills/, prompts/, core/rules/: every `<file>.md § Section` cite and file path resolves, no pull command (brain syncs fetch, then merge `--ff-only`), every rules file's `loads_on:` glob matches a file. The engine's known exceptions: `check_cites-ignore.txt` |
| `deploy.sh` | Turns a fresh clone of pmind into a brain: moves `brain/` to the root in one commit and renames `origin` to `upstream`. Bash and git only |
| `publish.sh` | Publishes pmind and then the plugin in one run: copies new local commits onto the public history (never the local history), leak scans them, pushes, rebuilds the plugin repo with `plugin_copy.sh` and pushes it |
| `plugin_copy.sh` | Builds the pmind plugin repo (Cowork and the desktop app) from `brain/` as committed: the copy, the plugin files in `core/installer/plugin/`, one marketplace file at the root |
| `start.sh`, `start.ps1` | Run `start.py` with the first Python 3 found: `start.sh` on Mac, Linux and Git Bash, `start.ps1` in Windows PowerShell or PowerShell 7; same flags as `start.py` |
| `install.py <target>` | Install a PM Brain from a clone of the engine into `<target>`, then run `start.py` there; `--dry-run`, `--no-start`, `--answers <file>`; `--claude-home` puts the brain's commands and skill stubs into `~/.claude` |
| `upgrade.py <brain> <engine>` | Upgrade a brain to a newer engine: engine-owned files only, every diff shown first, backup kept; `--dry-run`, `--yes`, `--theirs`, `--merged` |
| `uninstall.py` | Remove what a brain put in `~/.claude`, never the brain folder itself; `--dry-run`, `--brain <dir>`, `--force` |
| `startup.py` | The startup load the SessionStart hook runs and `/load` reruns: which files to read, the pull from origin, the version check; `--root`, `--offline` |
| `connect.py` | Connect your tools one kind at a time and record the pick in COMPANY.md § Work tools and in the connectors list and extras file it writes under company/; categories come from `connectors/catalog.json` |
| `gates.py` | The gate picker: `list`, `next` and `set <id> on\|off\|later` for each gate in `core/installer/gates.json` |
| `selftest.sh` | One command runs every self-test and prints a pass/fail table; `--evals`, `--share`, `--inbox <dir>`, `--brain <path>` |
| `share_copy.py <new folder>` | A copy of the brain to share: HEAD's committed files as one commit by a neutral identity with no history, no reflog, no `local/` and nothing git ignores, on top of the pmind version the brain is on; then runs `leaks --share` on it with the brain's term lists. Exit 0 clean, 1 a hit |
| `selftest_checks.py <check>` | The checks `selftest.sh` runs: structure, config, connectors, tests, leaks, rules, alwayson; exit 0 pass, 1 fail, 3 warn, 4 nothing to run |
| `near_dup.py <root>` | Line pairs in two different rules files that say the same thing in other words (Jaccard score, `--threshold`, `--exclude`) |
| `answer_check.py <answer.md>` | A lookup answer keeps only lines that cite a source that exists; "Not in the sources." when none is left (`--write`, `--brain`) |
| `fix_shipped.py [<brain>]` | Open themes in `knowledge/users/insights.md` that a shipped feature links, for the owner to close, keep or call wrong (`/review` check 10); never closes one itself |
| `skill_stubs.py` | Writes `.claude/skills/<name>/SKILL.md` stubs that point at each `core/skills/<name>/`; `--check` writes nothing and exits 1 on a missing, stale or left-over stub |
| `sync_shared.py` | Copies `core/mods/shared/` files into each mod that lists them in its shared.list; `--check` exits 1 on a stale copy; `--mod <name>` |
| `new_mod.py <name>` | Makes a new mod from `core/mods/_template/`, syncs its shared files, adds its marketplace row and its line in the mods README |
| `checks/` | The check library's readers: `export.py` merges the layers' checks.json files, `parity.py` runs one fixture through the Python and TS readers; schema in [`checks/SCHEMA.md`](checks/SCHEMA.md) |
| `jobs/` | Scheduled jobs with nobody at the keyboard: `run-job.sh` and `run-job.ps1` run a prompt file with `claude -p` ([`jobs/README.md`](jobs/README.md)) |
| `hook-cost.py` | Characters of context each hook injected per turn, read from Claude Code transcripts; counts only, never transcript text ([`../../docs/hook-cost.md`](../../docs/hook-cost.md)) |

Names at a sentence start are read from `knowledge/org/team.md`.

Fire logs from `ship.py` and `artifact_gate.py` go to `<brain>/.pm-brain/mod-fires/` (gitignored), or config `fires.dir`.
