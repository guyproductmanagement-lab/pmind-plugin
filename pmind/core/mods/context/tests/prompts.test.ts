import { expect, test } from 'claude-code/testing'
import { MID_TASK_ASK, MID_TASK_BUILD, REPLY_EXAMPLES_FRAME, correctionCheck, fanOutGate, replyExamplesContext } from '../hooks/texts'
import { isCorrection } from '../hooks/shared/correction'
import { acts } from '../hooks/register'
import { BRAIN, HOME, engine, rule } from './world'

// The fan-out gate on a multi-part
// ask, the correction check, the mid-task note and the reply examples, prompts the owner sends
// only, after what settings hooks beneath added. Names and rule homes now come from the config.

const EXAMPLES = 'Approved replies: copied verbatim.\n\n## 1. Short answer\nOne line.'
const CONFIG = {
  brainRoot: '.',
  owner: { name: 'Pat' },
  rulesIndex: 'rules/INDEX.md',
  replyExamples: 'rules/replies/examples.md',
  checks: { 'fan-out': { rule: 'CLAUDE.md § Fan out' } },
}
const GATE = fanOutGate('CLAUDE.md § Fan out')
const CHECK = correctionCheck('rules/INDEX.md')
const WITH_FRAME = `${REPLY_EXAMPLES_FRAME}\n\n${EXAMPLES}`
const examples = { [`${BRAIN}/rules/replies/examples.md`]: rule(['index'], EXAMPLES) }

test('a one-line ask gets no gate; a multi-part ask gets it; a correction gets the correction check, after what settings hooks added', async ($, on) => {
  const w = engine(on, { config: CONFIG })
  for (const prompt of ['first', 'second', 'what is open', 'fix the typo in INDEX.md', 'what is open? who owns the deck?', 'what changed in INDEX.md and CLAUDE.md?']) {
    expect((await $.classic.UserPromptSubmit({ prompt })).additionalContext).toEqual(['from beneath'])
  }
  for (const prompt of ['check Slack and Linear for the Outlook ask', '1. draft the post\n2. update the deck', 'read CLAUDE.md and INDEX.md']) {
    expect((await $.classic.UserPromptSubmit({ prompt })).additionalContext).toEqual(['from beneath', GATE])
  }
  for (const prompt of ['no, the other file', 'I already told you to skip Documents', 'that is wrong', 'you should have used the brain copy']) {
    expect((await $.classic.UserPromptSubmit({ prompt })).additionalContext).toEqual(['from beneath', CHECK])
  }
  expect(GATE.startsWith("FAN-OUT: fan work that splits into independent pieces out to parallel background agents")).toBe(true)
  expect(GATE).not.toMatch(/up to 20|always|overrides|hand-sized/)
  expect(GATE).not.toMatch(/standing order|Pat/)
  expect(fanOutGate(undefined, 'Keep total machine CPU under 90%')).toContain('without asking. Keep total machine CPU under 90%. Stay solo only')
  expect(GATE.endsWith('Rules: CLAUDE.md § Fan out.')).toBe(true)
  expect(CHECK.startsWith('CORRECTION CHECK: if this message corrects you')).toBe(true)
  expect(CHECK).toContain('its line in rules/INDEX.md')
  expect(w.toasts).toEqual([])
  expect(w.fires().map(f => f.check)).toEqual(['fan-out', 'fan-out', 'fan-out', 'correction', 'correction', 'correction', 'correction'])
  expect(w.fires()[0]).toMatchObject({ mod: 'context', answer: 'warn', rule: 'CLAUDE.md § Fan out' })
})

test('with no rule in the config the gate still reads whole, and claims no order of the owner', () => {
  expect(fanOutGate(undefined)).toMatch(/^FAN-OUT: fan work .* one line: N agents, or solo because X\.$/)
  expect(fanOutGate(undefined)).not.toMatch(/standing order|owner/)
  expect(fanOutGate(undefined)).not.toContain('Rules:')
})

test('machine-injected turns get neither text: one gate per prompt of the owner', async ($, on) => {
  engine(on, { config: CONFIG })
  for (const e of [
    { prompt: 'anything', source: 'system' as const },
    { prompt: '<task-notification> <task-id>a1</task-id> done' },
    { prompt: 'Another Claude session sent a message:\n<agent-message from="a2">hand-back' },
  ]) {
    expect((await $.classic.UserPromptSubmit(e)).additionalContext).toEqual(['from beneath'])
  }
  for (const e of [{ prompt: 'no, fix it', source: 'user' as const }, { prompt: 'no, fix it', source: 'sdk' as const }, { prompt: 'no, fix it' }]) {
    expect((await $.classic.UserPromptSubmit(e)).additionalContext).toEqual(['from beneath', CHECK])
  }
  expect((await $.classic.UserPromptSubmit({ prompt: '<task-notification> done', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

test('a prompt while a background agent runs gets the mid-task note after the gate', async ($, on) => {
  engine(on, { config: CONFIG, agents: ['completed', 'running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath', MID_TASK_ASK])
  const r = await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page. Then update the deck.', source: 'user' })
  expect(r.additionalContext).toEqual(['from beneath', GATE, MID_TASK_ASK])
  expect(MID_TASK_ASK).toBe(
    'this ask came mid-session: if it is a new idea, save it to the brain and ask before building it; if it is a direct instruction, do it',
  )
})

test('the mid-task note follows PERSONAL.md New idea mid-session: build treats a new idea as a go', async ($, on) => {
  engine(on, { config: { ...CONFIG, autonomy: { newIdea: 'build' } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath', MID_TASK_BUILD])
  expect(MID_TASK_BUILD).toContain('treat it as a go and design or build it (AGENTS.md § Design before build)')
  expect(MID_TASK_BUILD).not.toContain('ask before building')
})

test('the mid-task note keeps save and ask for any other newIdea value', async ($, on) => {
  engine(on, { config: { ...CONFIG, autonomy: { newIdea: 'save and ask' } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath', MID_TASK_ASK])
})

test('no running agent, or only finished ones, adds no mid-task note', async ($, on) => {
  engine(on, { config: CONFIG, agents: ['completed', 'failed', 'killed'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

test('a machine turn while agents run gets no mid-task note', async ($, on) => {
  engine(on, { config: CONFIG, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: '<task-notification> done', source: 'system' })).additionalContext).toEqual(['from beneath'])
})

test('a subagent prompt gets neither text: the gate is for prompts the owner sends', async ($, on) => {
  engine(on, { config: CONFIG })
  expect((await $.classic.UserPromptSubmit({ prompt: 'brief from the parent', source: 'user', agent_id: 'a1' } as never)).additionalContext).toEqual(['from beneath'])
})

test('a hand-back that opens with a system-reminder gets neither text; the owner reminder-prefixed prompt gets both', async ($, on) => {
  engine(on, { config: CONFIG })
  for (const source of ['user' as const, undefined]) {
    const r = await $.classic.UserPromptSubmit({
      prompt:
        '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\nAnother Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] done, fix it next\n</agent-message>',
      source,
    })
    expect(r.additionalContext).toEqual(['from beneath'])
  }
  expect((await $.classic.UserPromptSubmit({ prompt: '<system-reminder>x</system-reminder>\nno, fix it', source: 'user' })).additionalContext).toEqual(['from beneath', CHECK])
})

test('the correction check skips task notifications, hand-backs and plain asks', async ($, on) => {
  engine(on, { config: CONFIG })
  expect(isCorrection('<task-notification> the old one was wrong </task-notification>')).toBe(false)
  expect(isCorrection('Another Claude session sent a message: no, wrong file')).toBe(false)
  expect(isCorrection('<system-reminder>not the right one</system-reminder>\nadd a filter to the people page')).toBe(false)
  expect(isCorrection('add a filter to the people page')).toBe(false)
  expect(isCorrection('no, the sync one')).toBe(true)
  expect((await $.classic.UserPromptSubmit({ prompt: '[Subagent hand-back] that is wrong', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

// Reply examples: config replyExamples on every prompt of the owner's, front matter cut, last.
test('every prompt of the owner gets the reply examples, after the gate and the correction check', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: examples })
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open', source: 'user' })).additionalContext).toEqual(['from beneath', WITH_FRAME])
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath', GATE, CHECK, WITH_FRAME])
  expect(WITH_FRAME).not.toContain('loads_on')
  expect(w.toasts).toEqual([])
})

test('subagent briefs, hand-backs and task notifications get no reply examples', async ($, on) => {
  engine(on, { config: CONFIG, files: examples })
  for (const e of [
    { prompt: 'brief from the parent', source: 'user' as const, agent_id: 'a1' },
    { prompt: 'anything', source: 'system' as const },
    { prompt: '<task-notification> done', source: 'user' as const },
    { prompt: 'Another Claude session sent a message:\n<agent-message from="a2">hand-back' },
  ]) {
    expect((await $.classic.UserPromptSubmit(e as never)).additionalContext).toEqual(['from beneath'])
  }
})

test('no examples file, an empty one, or no replyExamples key: nothing added and no toast', async ($, on) => {
  const w = engine(on, { config: { ...CONFIG, replyExamples: undefined }, files: examples })
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext).toEqual(['from beneath'])
  expect(replyExamplesContext(' \n')).toBeUndefined()
  expect(w.toasts).toEqual([])
})

test('no config: no notes at all', async ($, on) => {
  engine(on, { config: null, files: examples })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath'])
})

test('a session outside the brain and the home folder gets no prompt notes; the home folder does', async ($, on) => {
  engine(on, { config: CONFIG, cwd: '/work/other', env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath'])
  expect(acts({ inScope: false, cwd: HOME, home: HOME })).toBe(true)
  expect(acts({ inScope: false, cwd: `${HOME}/x`, home: HOME })).toBe(false)
  expect(acts({ inScope: true, cwd: '/a', home: HOME })).toBe(true)
})

test('a session started in the home folder gets the notes through the pointer', async ($, on) => {
  engine(on, { config: CONFIG, cwd: HOME, files: { [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) } })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath', GATE, CHECK])
})

test('checks.<id>.off turns the correction, fan-out and mid-task notes off; fanOut.limit rides the fan-out note', async ($, on) => {
  engine(on, { config: { ...CONFIG, checks: { correction: { off: true }, 'mid-task': { off: true } }, fanOut: { limit: 'Keep total machine CPU under 90%.' } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, the other file', source: 'user' })).additionalContext).toEqual(['from beneath'])
  const r = await $.classic.UserPromptSubmit({ prompt: '1. draft the post\n2. update the deck', source: 'user' })
  expect(r.additionalContext).toEqual(['from beneath', fanOutGate(undefined, 'Keep total machine CPU under 90%.')])
})

test('checks.fan-out.off turns the fan-out note off', async ($, on) => {
  engine(on, { config: { ...CONFIG, checks: { 'fan-out': { off: true } } } })
  expect((await $.classic.UserPromptSubmit({ prompt: '1. draft the post\n2. update the deck', source: 'user' })).additionalContext).toEqual(['from beneath'])
})
