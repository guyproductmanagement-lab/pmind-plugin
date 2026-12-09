import { expect, test } from 'claude-code/testing'
import { settingsOf } from '../hooks/settings'
import { ticketIdRx } from '../hooks/shared/tickets'
import { BRAIN, CONFIG, ROWS, mountBrain } from './fixture'

// Config lookup and scope (from the engine's reply-check 0.1.1 tests), and the config shapes.
const finish = (answer: string) => ({ answer, durationMs: 1, isAborted: false, turnId: 't', reason: 'answer' as const })
const ctx = (r: unknown): string => JSON.stringify((r as { additionalContext?: unknown }).additionalContext ?? [])

test('no config: nothing is checked and one hint is shown', async ($, on) => {
  const toasts: string[] = []
  on('env.get', () => ({ value: undefined }))
  on('session.cwd', () => ({ value: '/brain' }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  on('ui.toast', (_, e) => (toasts.push(e.text), { value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.turn.complete(finish('See `notes/x.md:3`.') as never)
  await $.turn.complete(finish('See `notes/y.md:4`.') as never)
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok', source: 'user' } as never))).not.toContain('REPLY-CHECK')
  expect(toasts.length).toBe(1)
  expect(toasts[0]).toContain('brain.config.json')
})

test('scope: a session outside the brain gets no notes unless scope is global', async ($, on) => {
  mountBrain(on, {}, { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` }, '/elsewhere')
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.turn.complete(finish('We decided it in `decisions/2026-01-02-pricing.md:14`.') as never)
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok', source: 'user' } as never))).not.toContain('REPLY-CHECK')
})

test('inside the brain the same reply is noted', async ($, on) => {
  mountBrain(on)
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.turn.complete(finish('We decided it in `decisions/2026-01-02-pricing.md:14`.') as never)
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok', source: 'user' } as never))).toContain('line number')
})

test('ticketPrefixes: the projects and issues shape make_config writes reaches the checks as team keys', () => {
  const t = settingsOf({ ticketPrefixes: { projects: ['P-ABC-', 'P-XYZ-'], issues: ['ABC-', 'QRS-'] } }, [], '').tickets
  expect([...t.teamKeys].sort()).toEqual(['ABC', 'QRS', 'XYZ'])
  expect(t.projectPrefix).toBe('P')
  const rx = ticketIdRx(t)
  for (const id of ['ABC-12', 'P-XYZ-4', 'QRS-1', 'P-9']) expect(rx.test(id)).toBe(true)
  for (const id of ['UTF-8', 'ACM-12']) expect(rx.test(id)).toBe(false)
  expect(settingsOf({ ticketPrefixes: ['ABC'] }, [], '').tickets.teamKeys).toEqual(['ABC'])
  expect(settingsOf({}, [], '').tickets.teamKeys).toEqual([])
})

test('settings: owner, drafts folder and tool prefixes come from the config; defaults are empty', () => {
  const s = settingsOf(CONFIG, ROWS, '/b/')
  expect(s.owner).toBe('Robin')
  expect(s.brainRoot).toBe('/b')
  expect(s.ticketPrefix).toBe('mcp__claude_ai_Linear__')
  const d = settingsOf({}, [], '')
  expect(d.owner).toBe('the owner')
  expect(d.draftsDir).toBe('drafts')
  expect(d.tickets.teamKeys).toEqual([])
})
