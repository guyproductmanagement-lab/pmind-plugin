# command-fixes

- Rewrites known-bad Bash commands before they run; the table is `hooks/rules.ts`, one rule per shell trap
- Auto mode, or a mode not yet seen: the fix is handed back as a deny with the exact command to send, never rewritten in place
- `[scratch-rm]`: an rm of only scratchpad or temp paths runs as written, with one note naming `owner.name` and `checks.scratch-rm.rule`
- Config, all optional: `owner.name`, `browser.macApp` (bare `open <page>` on the Mac; unset: off), `checks.<rule id>.rule`
- Options: `disabledRules` (rule names or note tags never to apply; default none), `rewriteInPlace` (off: always hand the fix back; default on), `warnTwoRepoCommit` (the `[two-repo-commit]` note; default on), `fire_log` (default on)
- Rules: `zsh-include-glob`, `zsh-equals-word`, `zsh-query-string`, `zsh-split-command-var`, `mac-python3`, `mac-tailscale-app`, `bsd-sed-inplace`, `gitbash-clip-utf8`, `mac-open-browser`, `sed-range-comma`; setup rewrites `inline-shell-var`, `unroll-for-loop`; notes `two-repo-commit`, `setup-prefix`, `scratch-rm`
- Every fix logs one fire (`allow` in place, `block` handed back), every note one `warn`, through `hooks/shared/fires.ts`
- Test: `claude plugin validate --strict core/mods/command-fixes`, `claude plugin test core/mods/command-fixes`

## Setup

```bash
claude plugin install command-fixes@pmind
```
