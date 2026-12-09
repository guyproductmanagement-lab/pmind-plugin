// The texts the context mod adds, as the model reads them. Nothing reaches the prompt the person
// sees. Owner name and rule homes come from brain.config.json (owner.name, checks.<id>.rule),
// never from this file.

export const MOD = 'context'

/** Check ids: each one's rule is config checks.<id>.rule, and each fire logs under it. */
export const CHECK = {
  loader: 'loader',
  agentLines: 'agent-lines',
  agentFolder: 'agent-folder',
  fanOut: 'fan-out',
  soloWatch: 'solo-watch',
  correction: 'correction',
  midTask: 'mid-task',
  replyExamples: 'reply-examples',
  brainPull: 'brain-pull',
  commits: 'commits',
  recurring: 'recurring',
  changedUnderMe: 'changed-under-me',
  gatePicker: 'gate-picker',
} as const

const ruleTail = (rule: string | undefined) => (rule ? ` Rules: ${rule}.` : '')

/** On a multi-part prompt of the owner's. */
export const fanOutGate = (owner: string | undefined, rule: string | undefined): string =>
  `FAN-OUT GATE (${owner ? `${owner}'s` : "the owner's"} standing order): Before any other action, output ONE line stating the Fan-out verdict: N background agents, or solo because X. ` +
  'Work that splits into independent pieces always fans out: one agent per item (file, competitor, ticket, source), up to 20 at once, never hand-sized batches. ' +
  `This order overrides the Agent tool's "when in doubt, don't spawn".${ruleTail(rule)}`

/** On a prompt that reads like a correction. `index` is config rulesIndex. */
export const correctionCheck = (index: string | undefined): string =>
  'CORRECTION CHECK: if this message corrects you, repeats an earlier instruction, or overrides your output, launch the task first, then in the same turn put the fix where it runs: ' +
  'a check a script can make goes into the mod that enforces it (pattern, test), steps go into the skill that runs them (its SKILL.md step or lessons.md). ' +
  `Write or harden a rule (its rules file plus its line in ${index ?? 'the rules index'}, or edit the existing one) only for judgment no mod or skill can carry, ` +
  "and add the current date to its Recurred: line if the rule already existed."

/** On a prompt of the owner's while a background agent runs. */
export const MID_TASK_ASK =
  'this ask came mid-task: if it is a new idea, append it verbatim to notes/YYYY-MM-DD.md and launch nothing for it; if it is a direct instruction, do it'

export const REPLY_EXAMPLES_FRAME = 'Write like these approved replies:'

export function replyExamplesContext(body: string): string | undefined {
  const t = body.trim()
  return t === '' ? undefined : `${REPLY_EXAMPLES_FRAME}\n\n${t}`
}

/** Solo-watch: main-thread calls with no agent launched. */
export const soloNudge = (count: number, fannedOut: boolean): string =>
  fannedOut
    ? `SOLO-WATCH: ${count} tool calls in the main thread since the last agent launch. Split the remaining work into parallel background agents now, one per independent item, or state in one line why it is a strict dependency chain.`
    : `SOLO-WATCH: ${count} tool calls in the main thread this turn with no agent launched. Split the remaining work into parallel background agents now, one per independent item, or state in one line why it is a strict dependency chain.`

export const soloToast = (count: number) => `solo-watch: ${count} solo tool calls this turn; nudged the model to fan out`

const typesLine = (types: readonly string[]) =>
  types.length > 0
    ? `Launch them with subagent_type set to one of this brain's agent types: ${types.join(', ')}.`
    : 'Launch them with subagent_type set to the type built for each task.'

/** With fanOut.block on: the one call denied at twice the threshold. */
export const soloBlock = (count: number, types: readonly string[]): string =>
  `SOLO-WATCH: ${count} solo tool calls in the main thread, so this one call is denied once. ` +
  `Hand the rest to parallel background agents. ${typesLine(types)} ` +
  'If the work is a strict dependency chain, say why in one line and retry this call: the retry goes through.'

/** An Edit or Write refused because the file changed since it was read. */
export const changedUnderMe = (path: string, rule: string | undefined): string =>
  `context: ${path} changed since you last read it. Read it again and merge your change into what is there now before writing; never write your old copy over it.${ruleTail(rule)}`

export const AGENT_LINES_FRAME = 'Lines every agent of this brain follows:'

/** First turn-on: the next unanswered gate. `cmd` is the interpreter plus the gates.py path. */
export const gatePicker = (id: string, question: string, cmd: string): string =>
  `GATE PICKER (first turn-on): before any other work, ask the person this one gate's question, as is, and wait for on, off or later:\n\n${question}\n\n` +
  `When they answer, run \`${cmd} set ${id} <on|off|later>\` and give them the one line it prints. ` +
  `Then run \`${cmd} next --json\`: if it names another gate, ask that one the same way (its question: \`${cmd} ask-text <id>\`), one gate at a time. ` +
  'If their message already answers this question, save it and go on to the next gate. Never ask more than one gate in one message, and never pick for them.'
