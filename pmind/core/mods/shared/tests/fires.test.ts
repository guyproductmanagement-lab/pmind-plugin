import { expect, test } from 'claude-code/testing'
import { fire, fireFile } from '../fires'
import { checkRule, resetConfigCache } from '../brain-config'
import { fake, TEMP_HOME } from './fake'

const lines = (text: string | undefined) => (text ?? '').trim().split('\n').filter(Boolean).map(l => JSON.parse(l))

test('two fires: one line each in the month file under the temp home', async () => {
  resetConfigCache()
  const w = fake({ env: { COMPUTERNAME: 'BOX-1' }, platform: 'windows' })
  expect(await fire(w.$, { mod: 'gate', check: 'git-history', answer: 'block', rule: 'rules/git.md § History' })).toBe(true)
  expect(await fire(w.$, { mod: 'reply-check', check: 'segment', answer: 'warn' })).toBe(true)
  const file = `${TEMP_HOME}/.claude/mod-fires/2026-11.jsonl`
  expect([...w.files.keys()]).toEqual([file])
  const got = lines(w.files.get(file))
  expect(got).toHaveLength(2)
  expect(got[0]).toEqual({
    date: '2026-11-29T10:00:00.000Z', machine: 'BOX-1', platform: 'windows',
    mod: 'gate', check: 'git-history', answer: 'block', rule: 'rules/git.md § History', session: 'session-1',
  })
  expect(got[1].check).toBe('segment')
  expect('rule' in got[1]).toBe(false)
})

test('month rollover: a fire on 1 December goes to a new file, November keeps its line', async () => {
  resetConfigCache()
  const w = fake({ now: Date.UTC(2026, 10, 30, 23, 59, 59) })
  await fire(w.$, { mod: 'context', check: 'loader', answer: 'allow' })
  w.now = Date.UTC(2026, 11, 1, 0, 0, 1)
  await fire(w.$, { mod: 'context', check: 'loader', answer: 'allow' })
  expect(lines(w.files.get(`${TEMP_HOME}/.claude/mod-fires/2026-11.jsonl`))).toHaveLength(1)
  expect(lines(w.files.get(`${TEMP_HOME}/.claude/mod-fires/2026-12.jsonl`))).toHaveLength(1)
  expect(fireFile('/h', new Date(Date.UTC(2027, 0, 5)))).toBe('/h/.claude/mod-fires/2027-01.jsonl')
})

test('Windows reads USERPROFILE first, elsewhere HOME first; no host gives the platform', async () => {
  resetConfigCache()
  const win = fake({ env: { HOME: '/tmp/other', USERPROFILE: 'C:\\tmp\\win-home' }, platform: 'windows' })
  await fire(win.$, { mod: 'gate', check: 'x', answer: 'ask' })
  expect([...win.files.keys()]).toEqual(['C:/tmp/win-home/.claude/mod-fires/2026-11.jsonl'])
  resetConfigCache()
  const mac = fake({ env: { HOME: '/tmp/mac-home', USERPROFILE: undefined }, platform: 'macos' })
  await fire(mac.$, { mod: 'gate', check: 'x', answer: 'ask' })
  const file = '/tmp/mac-home/.claude/mod-fires/2026-11.jsonl'
  expect(lines(mac.files.get(file))[0].machine).toBe('macos')
})

test('appends after a last line with no newline', async () => {
  resetConfigCache()
  const w = fake()
  const file = `${TEMP_HOME}/.claude/mod-fires/2026-11.jsonl`
  w.files.set(file, '{"old":1}')
  await fire(w.$, { mod: 'gate', check: 'x', answer: 'warn' })
  expect(w.files.get(file)!.split('\n')[0]).toBe('{"old":1}')
  expect(lines(w.files.get(file))).toHaveLength(2)
})

test('never throws: a failed write, no home, a bad answer each resolve false', async () => {
  resetConfigCache()
  const w = fake()
  w.failWrites = true
  expect(await fire(w.$, { mod: 'gate', check: 'x', answer: 'block' })).toBe(false)
  resetConfigCache()
  const none = fake({ env: { HOME: undefined, USERPROFILE: undefined } })
  expect(await fire(none.$, { mod: 'gate', check: 'x', answer: 'block' })).toBe(false)
  expect(none.files.size).toBe(0)
  expect(await fire(fake().$, { mod: 'gate', check: 'x', answer: 'maybe' as any })).toBe(false)
  const broken = { env: { get: () => { throw new Error('no env') } }, fs: {}, clock: {}, session: {} } as any
  expect(await fire(broken, { mod: 'gate', check: 'x', answer: 'warn' })).toBe(false)
})

test('parallel fires from one process are all kept', async () => {
  resetConfigCache()
  const w = fake()
  await Promise.all(Array.from({ length: 5 }, (_, i) => fire(w.$, { mod: 'gate', check: `c${i}`, answer: 'warn' })))
  expect(lines(w.files.get(`${TEMP_HOME}/.claude/mod-fires/2026-11.jsonl`)).map(l => l.check)).toEqual(['c0', 'c1', 'c2', 'c3', 'c4'])
})

test('checkRule reads checks.<id>.rule, undefined when missing or blank', () => {
  const config = { checks: { 'em-dash': { rule: 'CLAUDE.md § Writing' }, blank: { rule: ' ' } } }
  expect(checkRule(config, 'em-dash')).toBe('CLAUDE.md § Writing')
  expect(checkRule(config, 'blank')).toBe(undefined)
  expect(checkRule(config, 'none')).toBe(undefined)
  expect(checkRule(undefined, 'em-dash')).toBe(undefined)
})
