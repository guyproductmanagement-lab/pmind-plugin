# Linking depth

The linking rules (relative links, feature files link their decisions, cite by section) live in [`.claude/rules/linking-and-citing.md`](../../.claude/rules/linking-and-citing.md). This file holds the depth table they point to.

Links are relative to the file holding them. Count the depth before saving:

| Where the file sits | Depth | Prefix to a top folder |
| --- | --- | --- |
| `knowledge/<file>.md`, `decisions/<file>.md` | 1 | `../<area>/...` |
| `source/<kind>/<file>.md`, `knowledge/<area>/<file>.md` | 2 | `../../<area>/...` |
| `knowledge/<area>/<sub>/<file>.md` | 3 | `../../../<area>/...` |

- Example: `knowledge/market/competitors/acme.md` to `decisions/x.md` is `../../../decisions/x.md`
- Example: `knowledge/strategy.md` to `knowledge/metrics/INDEX.md` is `./metrics/INDEX.md`
