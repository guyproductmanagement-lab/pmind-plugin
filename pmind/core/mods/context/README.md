# context mod

What the model reads, never what it may do. It loads rules, primes subagents, nudges toward fan-out and pulls the brain at session start; denying calls is the gate's job.

## What it does

- Loader: a Read, Edit, Write, MultiEdit, Grep or Glob of a path under `brainRoot` adds every rules file under `rulesRoots` whose `loads_on:` glob matches the brain-relative path (`paths:` is read too; with no `rulesRoots`, `.claude/rules/`)
    - Once per rule per agent loop: the main thread and each subagent apart
    - Again after a `/clear`, or a compaction of that loop
    - `loads_on: index` never path-loads; `archive/` folders never load
    - Acts in every session, the brain's own included
- Subagents: on SubagentStart, the `agentLines` file, plus each rules folder the Agent brief named (`core/rules/<folder>/`), matched by agent type and call order; the Agent input is never changed
- The owner's prompts: the fan-out gate on a multi-part ask, the correction check, the mid-task note while an agent runs, the `replyExamples` file
- Solo-watch: a nudge at `fanOut.threshold` main-thread calls (8) and at twice it; with `fanOut.block` on, the second step denies that one call and its retry passes
- Session start: the brain pull, `git fetch -q origin` then `git merge --ff-only origin/<branch>` in `brainRoot` on a 10 s budget, from the remote named `origin` only, never `upstream`; a dirty tree, no `origin` remote, a detached HEAD, a failed fetch (offline) or a diverged branch is skipped with one line saying which; never a stash, reset or force; silent when current. In a session at the brain root whose `.claude/settings.json` runs `core/scripts/startup.py`, the brain's own startup hook pulls instead and the mod does not fetch, so the brain is never pulled twice; the home folder and brain subfolders keep the mod's pull. Version check and orientation are startup.py's. Other repos and the memory sync stay with machine sync
- Session start: the top 5 rules by their `Recurred:` dates, and `git log --since=yesterday --oneline` of the brain (40 lines, `commits.skip` patterns left out)
- Gate picker, first turn-on: at session start and on each owner prompt, when `core/scripts/gates.py next --json` names an unanswered gate, a note to ask that one gate's question (`gates.py ask-text <id>`) before other work, wait for on, off or later, and run `gates.py set <id> <answer>`; one gate per prompt, nothing once all are answered, never to a subagent. gates.py comes from `PM_BRAIN_ENGINE`, then `brainRoot`, then the engine in `.pm-brain/install.json`; missing or failing, it adds nothing
- An Edit or Write refused because the file changed since the read: one note to read it again and merge

Prompt, solo and session-start notes act in a session inside the brain or started in the home folder (or anywhere with `"scope": "global"`). Every note logs one fire to `~/.claude/mod-fires/` naming `checks.<id>.rule`; ids: loader, agent-lines, agent-folder, fan-out, solo-watch, correction, mid-task, reply-examples, brain-pull, commits, recurring, changed-under-me, gate-picker.

## Config

`brainRoot`, `rulesRoots`, `rulesIndex`, `agentLines`, `replyExamples`, `fanOut`, `agentTypes`, `owner.name`, `commits.skip`, `checks`, `scope` from `brain.config.json` (see [`docs/mods.md`](../../../docs/mods.md)).

## Running the tests

```bash
claude plugin validate --strict core/mods/context
claude plugin test core/mods/context
node core/mods/context/tests/acme.mjs                       # loader cases and the folder fixture on acme (selftest row loader)
node core/mods/context/tests/pull.mjs                       # the brain pull on throwaway clones (selftest row pull)
node core/mods/context/tests/disk.mjs --config <brain.config.json>   # the folder fixture on any brain
```

## Licensing

MIT
