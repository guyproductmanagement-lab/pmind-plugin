---
description: "Set up a pmind brain in this folder, or bring an existing one up to the plugin's version. Use for /pmind:deploy, \"set up my brain\", \"install pmind here\", \"update my brain\"."
---
# /pmind:deploy

The plugin holds the whole brain at `${CLAUDE_PLUGIN_ROOT}`. This command copies it into the folder this session works in (`<folder>`), so the folder becomes the brain. The owner's files are never overwritten.

## Steps

1. **Check.** `<folder>/AGENTS.md` missing: a new brain, step 2. Present: an update, step 3.
2. **New brain.** Copy everything under `${CLAUDE_PLUGIN_ROOT}` into `<folder>` except `.claude-plugin/`, `hooks/` and `commands/` (the plugin's own files). Use the shell, for example `cp -r "${CLAUDE_PLUGIN_ROOT}/." "<folder>/"` and then remove those three from `<folder>`. When git is there, run `git init` and commit with the message "pmind brain". With Python 3.9+, run `python3 "<folder>/core/scripts/install.py" --record --brain "<folder>" --engine "${CLAUDE_PLUGIN_ROOT}"` (`py -3` on Windows): it writes `.pm-brain/install.json`, which step 3 needs to tell the owner's edits from plugin changes. Then step 4.
3. **Update.** With Python 3.9+: `python3 "${CLAUDE_PLUGIN_ROOT}/core/scripts/upgrade.py" "<folder>" "${CLAUDE_PLUGIN_ROOT}"` (`py -3` on Windows), show its plan, and run it again with `--yes` on the owner's yes. Without Python: copy only the files that `core/installer/manifest.json` does not mark `owner_owned`, as its `about` explains; a file the owner changed is shown as BEFORE and AFTER and replaced only on a yes. Never touch `company/`, `personal/`, `knowledge/`, `decisions/`, `source/`, `drafts/`, `notes/`, `archive/`, `self/`, the root `INDEX.md` and `README.md`, or any `lessons.md`.
4. **Load.** Read `<folder>/AGENTS.md` and follow it from here on, then `/pmind:start` to set the brain up by talking.

## Do not

- Write outside `<folder>`
- Copy over a file the owner owns
