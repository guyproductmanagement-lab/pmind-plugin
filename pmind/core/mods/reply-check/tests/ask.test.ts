import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import { AFK, noteLog, WARN_AFK as warnAfk, WARN_SECOND as warnSecond, findBareTickets, findPaths, isYesNo, shapeWarns as shapeOf, writesLog } from '../hooks/ask'
import { mountBrain, BRAIN } from './fixture'

const NOTE_LOG_TEXT = () => noteLog()
const shapeWarns = (...a: Parameters<typeof shapeOf>) => shapeOf(...a).map(w => w.text)


// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any

function engine(on: On) {
  mountBrain(on)
  on('classic.UserPromptSubmit', () => ({}))
  on('classic.Stop', () => ({}))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

const say = ($: T, prompt: string, extra: Record<string, unknown> = {}) =>
  $.classic.UserPromptSubmit({ prompt, source: 'user', session_id: 's1', ...extra })
const stop = ($: T, stop_hook_active = false) =>
  $.classic.Stop({ hook_event_name: 'Stop', session_id: 's1', transcript_path: '/t.jsonl', cwd: BRAIN, stop_hook_active })

const GOOD_Q =
  'Where should the total line go on the Invoices page? A puts it in the Status column, B in a new column. I pick A. Or type your own in Other.'
const ask = (question = GOOD_Q, labels = ['A: Status column', 'B: New column']) => ({
  tool: 'AskUserQuestion',
  questions: [{ question, header: 'Score', multiSelect: false, options: labels.map(label => ({ label, description: 'd' })) }],
})

// Hard blocks are only for sends, writes and private files. The shape rules warn:
// the dialog runs and the fix text rides in the result's context.
async function warned($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>, match: RegExp | string) {
  const before = eng.ran()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(r.deny).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
  const ctx = ((r.context ?? []) as string[]).join(' | ')
  if (typeof match === 'string') expect(ctx).toContain(match)
  else expect(ctx).toMatch(match)
  return r
}
async function passes($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>) {
  const before = eng.ran()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
  return r
}

test('near miss: an A/B question with the Other line passes', async ($, on) => {
  const eng = engine(on)
  await say($, 'fix the invoices page')
  await passes($, eng, ask())
})

test('hit: no "type your own ... Other" line warns; the dialog runs', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, ask('Where should the score line go? A or B?'), /does not point Robin to free text/)
})

test('near miss: "type your own line in Other" wording passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, ask('Which column? A or B. Or type your own line in Other.'))
})

test('hit: Yes and No as the only options warn, "Yes, push it" too; the dialog runs', async ($, on) => {
  const eng = engine(on)
  await say($, 'go')
  await warned($, eng, ask(GOOD_Q, ['Yes', 'No']), /Yes\/No question/)
  await say($, 'next')
  await warned($, eng, ask(GOOD_Q, ['Yes, push it', 'No, hold']), /Yes\/No question/)
})

test('near miss: one yes among named options is not Yes/No', () => {
  expect(isYesNo([{ label: 'Yes' }, { label: 'B: hold until Monday' }])).toBe(false)
  expect(isYesNo([{ label: 'A: push now' }, { label: 'B: hold' }])).toBe(false)
  expect(isYesNo([{ label: 'Yesterday' }, { label: 'Nothing' }])).toBe(false)
})

test('hit: a question after "afk" warns until the owner\'s next prompt; the dialog runs', async ($, on) => {
  const eng = engine(on)
  await say($, 'going afk, finish the round')
  await warned($, eng, ask(), warnAfk().text)
  await say($, 'back, what did you find?')
  const r = await passes($, eng, ask())
  expect(JSON.stringify(r)).not.toMatch(/ASK-CHECK/)
})

test('hit: "just run" counts as AFK; near miss: "afkx" and "run it" do not', async ($, on) => {
  const eng = engine(on)
  await say($, 'just run all of them')
  await warned($, eng, ask(), warnAfk().text)
  await say($, 'run it on the afkx folder')
  await passes($, eng, ask())
})

test('near miss: a subagent or task notification saying afk does not set AFK', async ($, on) => {
  const eng = engine(on)
  await say($, 'afk', { agent_id: 'a1' })
  await say($, '<task-notification>agent says afk</task-notification>', { source: 'system' })
  await passes($, eng, ask())
})

test('warn: file paths and bare ticket ids add context; the call still runs', async ($, on) => {
  const eng = engine(on)
  const r = await passes($, eng, ask(`Should knowledge/org/x.md change for ACM-150? A or B. Or type your own in Other.`))
  expect(JSON.stringify(r)).toMatch(/ASK-CHECK: the question text names file paths \(knowledge\/org\/x\.md\) and bare ticket ids \(ACM-150\)/)
})

test('near miss: no warn on a ticket named by title, a URL or plain words', async ($, on) => {
  const eng = engine(on)
  const r = await passes($, eng, ask('Post the list to "What to do list" (ACM-150) or https://linear.app/x/y.md? Or type your own in Other.'))
  expect(JSON.stringify(r)).not.toMatch(/ASK-CHECK/)
})

test('path and ticket finders', () => {
  expect(findPaths('see mods/ask-check/hooks/register.ts and notes.md')).toEqual(['mods/ask-check/hooks/register.ts', 'notes.md'])
  expect(findPaths('version 1.2 or e.g. later')).toEqual([])
  expect(findBareTickets('P-ACM-21 and ACM-150 then UTF-8, SHA-256, CVE-2024')).toEqual(['P-ACM-21', 'ACM-150'])
  // One id table with reply-check (./tickets.ts): only real team keys count, so GPT-4, ISO-8601,
  // TLS-13 and an unknown key are no tickets; a project id with no key is.
  expect(findBareTickets('GPT-4, ISO-8601, TLS-13, ABC-12 and P-7')).toEqual(['P-7'])
})

// The Stop never blocks on a question check: the note rides on the next main-thread prompt as
// additionalContext. Nothing blocks, denies or asks the owner for an OK.
const ctxOf = (r: T): string[] => (r.additionalContext ?? []) as string[]
const noGate = (r: T) => {
  expect(r.block).toBeUndefined()
  expect(r.deny).toBeUndefined()
  expect(r.ask).toBeUndefined()
  expect(r.decision).toBeUndefined()
}

test('Stop: an answered question with no log write never blocks; the next prompt carries the note once', async ($, on) => {
  engine(on)
  await say($, 'go')
  await $.tool.call(ask() as never)
  noGate(await stop($))
  const p1 = await say($, 'next')
  noGate(p1)
  expect(ctxOf(p1)).toContain(NOTE_LOG_TEXT())
  const p2 = await say($, 'and again')
  expect(ctxOf(p2)).not.toContain(NOTE_LOG_TEXT())
})

test('Stop: a second Stop in the same turn (another mod blocked) queues the note once', async ($, on) => {
  engine(on)
  await say($, 'go')
  await $.tool.call(ask() as never)
  noGate(await stop($))
  noGate(await stop($, true))
  expect(ctxOf(await say($, 'next')).filter(c => c === NOTE_LOG_TEXT())).toHaveLength(1)
})

test('Stop near misses: log written by Edit or Bash, written after the Stop, or no question asked', async ($, on) => {
  engine(on)
  await say($, 'go')
  await $.tool.call(ask() as never)
  await $.tool.call({ tool: 'Edit', file_path: `${BRAIN}/knowledge/org/recommendation-log.md`, old_string: 'a', new_string: 'b' })
  noGate(await stop($))
  expect(ctxOf(await say($, 'next'))).not.toContain(NOTE_LOG_TEXT())

  await $.tool.call(ask() as never)
  await $.tool.call({ tool: 'Bash', command: `printf '| 2026-11-12 | x |\\n' >> ${BRAIN}/knowledge/org/recommendation-log.md` })
  noGate(await stop($))
  expect(ctxOf(await say($, 'next'))).not.toContain(NOTE_LOG_TEXT())

  // Written after the Stop (the turn went on after another mod's block), before the next prompt.
  await $.tool.call(ask() as never)
  noGate(await stop($))
  await $.tool.call({ tool: 'Edit', file_path: `${BRAIN}/knowledge/org/recommendation-log.md`, old_string: 'a', new_string: 'b' })
  expect(ctxOf(await say($, 'next'))).not.toContain(NOTE_LOG_TEXT())

  noGate(await stop($))
  expect(ctxOf(await say($, 'next'))).not.toContain(NOTE_LOG_TEXT())

  // A question with no Other line runs (warn only), so its answer needs the log too.
  await $.tool.call(ask('no other line here?') as never)
  noGate(await stop($))
  expect(ctxOf(await say($, 'next'))).toContain(NOTE_LOG_TEXT())
})

test('Stop near miss: only reading the log does not count as writing it', async ($, on) => {
  engine(on)
  await say($, 'go')
  await $.tool.call(ask() as never)
  await $.tool.call({ tool: 'Bash', command: `grep A ${BRAIN}/knowledge/org/recommendation-log.md` })
  noGate(await stop($))
  expect(ctxOf(await say($, 'next'))).toContain(NOTE_LOG_TEXT())
})

test('the note waits for a main-thread prompt: a subagent prompt does not carry it off', async ($, on) => {
  engine(on)
  await say($, 'go')
  await $.tool.call(ask() as never)
  noGate(await stop($))
  expect(ctxOf(await say($, 'brief', { agent_id: 'a1' }))).not.toContain(NOTE_LOG_TEXT())
  expect(ctxOf(await say($, 'next'))).toContain(NOTE_LOG_TEXT())
})

const many = (n: number) => ({
  tool: 'AskUserQuestion',
  questions: Array.from({ length: n }, (_, i) => ({ question: `Q${i}: ${GOOD_Q}`, header: `H${i}`, multiSelect: false, options: [{ label: 'A: x', description: 'd' }, { label: 'B: y', description: 'd' }] })),
})

test('hit: a second dialog this turn after one with fewer than 4 questions warns; the dialog runs', async ($, on) => {
  const eng = engine(on)
  await say($, 'go')
  await passes($, eng, many(2))
  await warned($, eng, ask(), warnSecond().text)
})

test('near miss: a full first dialog, a new Robin prompt, or a subagent dialog does not warn', async ($, on) => {
  const eng = engine(on)
  await say($, 'go')
  await passes($, eng, many(4))
  const full = await passes($, eng, ask())
  expect(JSON.stringify(full)).not.toMatch(/ASK-CHECK/)
  await say($, 'next')
  await passes($, eng, ask())
  await say($, '<task-notification>done</task-notification>', { source: 'system' })
  await warned($, eng, ask(), warnSecond().text)
  await say($, 'again')
  const sub = await $.tool.call({ ...ask(), agentId: "a1" } as never)
  expect(JSON.stringify(sub)).not.toMatch(/ASK-CHECK/)
  const after = await passes($, eng, ask())
  expect(JSON.stringify(after)).not.toMatch(/ASK-CHECK/)
})

test('AFK is word-bounded: "adjust running" and "must run" are not AFK', async () => {
  expect(AFK.test('going afk, just run it')).toBe(true)
  expect(AFK.test('Just run.')).toBe(true)
  expect(AFK.test('adjust running totals in the deck')).toBe(false)
  expect(AFK.test('readjust run order')).toBe(false)
})

test('writesLog: writes into the log count, reads with a stray > do not', async () => {
  const bash = (command: string) => ({ tool: 'Bash', command })
  const ps = (command: string) => ({ tool: 'PowerShell', command })
  for (const hit of [
    bash(`printf '| 2026-11-15 | x |\n' >> knowledge/org/recommendation-log.md`),
    bash(`echo row | tee -a /e/repos/team-brain/knowledge/org/recommendation-log.md`),
    bash(`sed -i 's/a/b/' knowledge/org/recommendation-log.md`),
    bash(`py -3 add_row.py knowledge/org/recommendation-log.md`),
    ps(String.raw`Add-Content -Path E:\repos\team-brain\knowledge\org\recommendation-log.md -Value '| row |'`),
    { tool: 'Edit', file_path: String.raw`E:\repos\team-brain\knowledge\org\recommendation-log.md` },
  ])
    expect([JSON.stringify(hit), writesLog(hit)]).toEqual([JSON.stringify(hit), true])
  for (const miss of [
    bash(`grep -n "2026-11-15" knowledge/org/recommendation-log.md 2>/dev/null`),
    bash(`wc -l knowledge/org/recommendation-log.md > /tmp/count.txt`),
    ps(String.raw`Get-Content knowledge\org\recommendation-log.md | Select-Object -Last 3`),
  ])
    expect(writesLog(miss)).toBe(false)
})

// A subagent hand-back arrived as source 'user', opening with a <system-reminder>
// block before "Another Claude session sent a message", so the prefix check took it as Robin's prompt.
test('a hand-back that opens with a system-reminder does not set AFK; an owner prompt with a reminder prefix does', async ($, on) => {
  const eng = engine(on)
  await say($, '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\nAnother Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] Robin said afk, so I ran the rest without asking\n</agent-message>')
  await passes($, eng, ask())
  await say($, '<system-reminder>x</system-reminder>\nafk, finish it')
  await warned($, eng, ask(), warnAfk().text)
})

test('shapeWarns: one warn per broken rule; a subagent dialog skips the second-dialog rule', () => {
  const q = (question: string, labels: string[]) => ({ tool: 'AskUserQuestion', questions: [{ question, options: labels.map(label => ({ label })) }] })
  expect(shapeWarns(q(GOOD_Q, ['A: x', 'B: y']), false, true, undefined)).toEqual([])
  expect(shapeWarns(q('Which one?', ['A: x', 'B: y']), true, true, 2)).toHaveLength(3)
  expect(shapeWarns(q(GOOD_Q, ['A: x', 'B: y']), false, false, 2)).toEqual([])
})

// The recommendation-log stop cites the rule that owns the log.
test('NOTE_LOG_TEXT() cites the recommendation log rule', () => {
  expect(NOTE_LOG_TEXT()).toContain('replies.md § Recommendation log')
  expect(NOTE_LOG_TEXT()).not.toContain('Questions as A or B')
})
