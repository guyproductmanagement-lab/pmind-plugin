# tab-status

Colours each terminal tab by Claude's state, with a label under the tab title.

**Works only inside the cmux (Mac) or wmux (Windows) terminal.** In any other terminal the hook exits at once and does nothing.

| State | When | cmux | wmux |
| --- | --- | --- | --- |
| Running | you send a prompt, or an approved tool runs after a permission prompt | green, `RUNNING` | `RUNNING` label |
| Needs your OK | a permission prompt is open | red, `NEEDS YOUR OK` | `NEEDS YOUR OK` label |
| Input required | Claude's last reply ends with a question | orange, `INPUT REQUIRED` | `INPUT REQUIRED` label |
| Done | the turn ended with no question | colour and label cleared | label cleared |

- wmux has no command to colour a tab, so on Windows only the label changes
- Headless `claude -p` runs are skipped
- The stop check needs a working Python (`python3`, `python` or `py -3`); with none, the tab shows done

## How it works

Command hooks in `hooks/hooks.json` call `hooks/tab-status.sh` on UserPromptSubmit, Stop, the permission-prompt Notification and PostToolUse. The script detects the terminal from `CMUX_WORKSPACE_ID` or `WMUX_WORKSPACE_ID`.

## Running the tests

`bash core/mods/tab-status/tests/test-tab-status.sh` drives the script with a fake `wmux` on PATH.
