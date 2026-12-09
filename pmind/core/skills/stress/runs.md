# Stress runs

One block per run. Receipt line first, then each hole.

## Line format

`<date> | <type> | <artifact name or id> | sha256 <first 12> | <result> | <outcome>`

- sha256: of the exact text tested, the file's bytes (`sha256sum <file>`; macOS `shasum -a 256`). For a ticket-tool or slides artifact, of the text saved to a file first
- Result: `pass` when no hole is left open on this text (every reader, T and fact check passes, or the owner ruled the hole dropped); else `holes open <n>`
- Outcome: kept, fixed, dropped, owner call, with hole numbers
- Only a `pass` line is a passing run. `/tickets`, `/publish` and the provenance hook on `knowledge/product/specs/` match the artifact's sha to a `pass` line; a `holes open` line on the same sha does not count

<!-- <date> | <type> | <artifact name or id> | sha256 <first 12> | pass / holes open <n> | kept / fixed / dropped / owner call -->
