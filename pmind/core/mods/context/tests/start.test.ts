import { expect, test } from 'claude-code/testing'
import { COMMIT_LINES, PULL_BUDGET_MS, PULL_FETCH_MS, PULL_STEP_MS, commitsContext, recurring, recurringContext } from '../hooks/start'
import { parseRule } from '../hooks/loader'
import { BRAIN, HOME, engine, rule } from './world'

// Session start. The top recurring rules come from `Recurred:` lines in the rules files; the
// commit list holds up to 40 lines, its automatic-commit filter from config
// commits.skip.

const CONFIG = {
  brainRoot: '.',
  rulesRoots: ['rules'],
  commits: { skip: ['^autosave: (snapshot|copy)', '^Weekly digest:', '^Tidy'] },
  checks: { commits: { rule: 'rules/general/how-i-work.md § Tie work to the active project' } },
}
const FILES = {
  [`${BRAIN}/rules/general/owner-text.md`]: rule(['index'], '## Faithful copy\n\nMatch the original.\nRecurred: 2026-10-28, 2026-10-29, 2026-11-02\n\n## Quotes\n\nRecurred: 2026-11-01'),
  [`${BRAIN}/rules/writing/voice.md`]: rule(['drafts/**'], '## Tightening\n\nRecurred: 2026-11-01, 2026-11-05, 2026-11-05, 2026-11-20\n'),
  [`${BRAIN}/rules/writing/voice.full.md`]: '## Tightening\n\nRecurred: 2026-11-01, 2026-11-05, 2026-11-05, 2026-11-20, 2026-11-21\n',
  [`${BRAIN}/rules/archive/old.md`]: rule(['drafts/**'], '## Old\n\nRecurred: 2026-01-01, 2026-01-02, 2026-01-03, 2026-01-04, 2026-01-05, 2026-01-06'),
}
const LOG = 'a1b2c3d prototype: sort by start time\ne4f5a6b drafts: people page PRD\n'

test('session start adds the top recurring rules, then the brain commits since yesterday', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: FILES, git: { exitCode: 0, stdout: LOG } })
  for (const source of ['startup', 'clear'] as const) {
    const r = await $.classic.SessionStart({ source })
    expect(r.additionalContext).toHaveLength(2)
    expect(r.additionalContext![0]).toBe(
      'RECURRING CORRECTIONS, top 3 by Recurred count (read the file before work it covers): ' +
        'Tightening (rules/writing/voice.md § Tightening); Faithful copy (rules/general/owner-text.md § Faithful copy); Quotes (rules/general/owner-text.md § Quotes)',
    )
    expect(r.additionalContext![1]).toContain('git log --since=yesterday --oneline')
    expect(r.additionalContext![1]).toContain('a1b2c3d prototype: sort by start time')
    expect(r.additionalContext![1]).toContain('(rules/general/how-i-work.md § Tie work to the active project)')
  }
  expect(w.runs.find(r => r.includes('log'))).toEqual(['git', '--no-optional-locks', '-C', BRAIN, 'log', '--since=yesterday', '--oneline'])
  expect(w.runs.map(r => r[4])).toEqual(['status', 'remote', 'rev-parse', 'fetch', 'rev-list', 'log', 'status', 'remote', 'rev-parse', 'fetch', 'rev-list', 'log'])
  expect(w.toasts).toEqual([])
})

test('top 5 only, most dates first, the latest date breaking a tie', () => {
  const rules = Array.from({ length: 7 }, (_, i) =>
    parseRule(`r/f${i}.md`, 'r', rule(['index'], `## R${i}\n\nRecurred: ${Array.from({ length: (i % 3) + 1 }, (_, d) => `2026-11-0${d + 1 + i % 2}`).join(', ')}`))!,
  )
  const top = recurring(rules)
  expect(top).toHaveLength(5)
  expect(top.map(r => r.count)).toEqual([3, 3, 2, 2, 1])
  expect(recurringContext([])).toBeUndefined()
})

for (const [name, git] of [
  ['no commits', { exitCode: 0, stdout: '\n' }],
  ['git exits non-zero', { exitCode: 128, stdout: '', stderr: 'not a repo' }],
  ['git cannot start', new Error('spawn git ENOENT')],
] as const) {
  test(`${name}: no commit entry and no toast`, async ($, on) => {
    const w = engine(on, { config: CONFIG, files: FILES, git })
    const r = await $.classic.SessionStart({ source: 'startup' })
    expect(r.additionalContext).toHaveLength(1)
    expect(w.toasts).toEqual([])
  })
}

test('no rules with Recurred lines and no commits: nothing added', async ($, on) => {
  engine(on, { config: { brainRoot: '.' } })
  expect((await $.classic.SessionStart({ source: 'startup' })).additionalContext).toBeUndefined()
})

test(`commitsContext caps at ${COMMIT_LINES} lines`, () => {
  const many = Array.from({ length: COMMIT_LINES + 5 }, (_, i) => `c${i} commit ${i}`).join('\n')
  const t = commitsContext(many)!
  expect(t).toContain(`c${COMMIT_LINES - 1} commit ${COMMIT_LINES - 1}`)
  expect(t).not.toContain(`c${COMMIT_LINES} commit`)
  expect(t).toContain('...and 5 more')
  expect(commitsContext('')).toBeUndefined()
})

test('commitsContext drops the automatic commits config commits.skip names', () => {
  const log = ['aaaa001 autosave: snapshot notes, b.md', 'aaaa002 autosave: copy 2 files', 'aaaa003 Weekly digest: 6 items', 'aaaa004 Tidy old drafts', 'aaaa005 Reminder copy uses the booking time zone'].join('\n')
  const skip = CONFIG.commits.skip.map(p => new RegExp(p))
  const t = commitsContext(log, skip)!
  expect(t).toContain('aaaa005 Reminder copy uses the booking time zone')
  for (const gone of ['aaaa001', 'aaaa002', 'aaaa003', 'aaaa004']) expect(t).not.toContain(gone)
  expect(t).toContain('automatic commits left out')
  expect(commitsContext('aaaa001 autosave: snapshot b.md', skip)).toBeUndefined()
})

test('a session outside the home or brain folder gets nothing at start; home and under the brain do', async ($, on) => {
  const pointer = { [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) }
  let cwd = '/work/other'
  engine(on, { config: CONFIG, files: { ...FILES, ...pointer }, git: { exitCode: 0, stdout: LOG }, cwd: () => cwd })
  expect((await $.classic.SessionStart({ source: 'startup' })).additionalContext).toBeUndefined()
  cwd = HOME
  expect((await $.classic.SessionStart({ source: 'startup' })).additionalContext).toHaveLength(2)
  cwd = `${BRAIN}/drafts`
  expect((await $.classic.SessionStart({ source: 'startup' })).additionalContext).toHaveLength(2)
})


// --- the brain pull at session start -----------------------------------------------------

const ok = (stdout = '') => ({ exitCode: 0, stdout })
const pull = async ($: any, on: any, gitBy: (a: string[]) => any) => {
  const w = engine(on, { config: { brainRoot: '.' }, gitBy })
  const r = await $.classic.SessionStart({ source: 'startup' })
  return { w, line: (r.additionalContext ?? [])[0] as string | undefined }
}
const behind = (n: number) => (a: string[]) => (a[0] === 'rev-list' ? ok(`0\t${n}\n`) : a[0] === 'merge' ? ok() : undefined)

test('behind: fetch then a fast-forward, one line naming the count', async ($, on) => {
  const { w, line } = await pull($, on, behind(3))
  expect(line).toBe('brain pulled: 3 commits from origin/main')
  expect(w.runs.map(r => r.slice(4).join(' '))).toContain('merge --ff-only -q origin/main')
  expect(w.runs.find(r => r.includes('fetch'))).toEqual(['git', '--no-optional-locks', '-C', BRAIN, 'fetch', '-q', 'origin'])
  expect(w.fires().find(f => f.check === 'brain-pull')).toMatchObject({ answer: 'allow' })
})

test('current: no line, no merge', async ($, on) => {
  const { w, line } = await pull($, on, () => undefined)
  expect(line).toBeUndefined()
  expect(w.runs.some(r => r.includes('merge'))).toBe(false)
})

for (const [name, gitBy, want] of [
  ['dirty tree', (a: string[]) => (a[0] === 'status' ? ok(' M knowledge/a.md\n') : undefined), 'brain pull skipped: dirty tree (knowledge/a.md); commit or move it, then pull'],
  ['no origin remote', (a: string[]) => (a[0] === 'remote' ? { exitCode: 2, stdout: '', stderr: "error: No such remote 'origin'" } : undefined), 'brain pull skipped: no remote named origin'],
  ['detached HEAD', (a: string[]) => (a[0] === 'rev-parse' ? ok('HEAD\n') : undefined), 'brain pull skipped: no branch checked out'],
  ['offline', (a: string[]) => (a[0] === 'fetch' ? { exitCode: 128, stdout: '', stderr: 'fatal: unable to access' } : undefined), 'brain pull skipped: offline, fetch failed (fatal: unable to access)'],
  ['fetch timed out', (a: string[]) => (a[0] === 'fetch' ? new Error('timeout') : undefined), 'brain pull skipped: offline, fetch failed'],
  ['diverged', (a: string[]) => (a[0] === 'rev-list' ? ok('2\t1\n') : undefined), 'brain pull skipped: diverged from origin/main (2 ahead, 1 behind); merge it by hand'],
] as const) {
  test(`${name}: skipped with one line, no merge, stash, reset or force`, async ($, on) => {
    const { w, line } = await pull($, on, gitBy as never)
    expect(line).toBe(want)
    const verbs = w.runs.map(r => r[4])
    for (const never of ['merge', 'stash', 'reset', 'checkout', 'restore', 'push']) expect(verbs).not.toContain(never)
    expect(w.runs.some(r => r.includes('--force') || r.includes('-f'))).toBe(false)
    expect(w.fires().find(f => f.check === 'brain-pull')).toMatchObject({ answer: 'warn' })
  })
}

test('the pull runs on one 10 s budget: no git call is given more than its cap', async ($, on) => {
  const { w } = await pull($, on, behind(1))
  const pullCalls = w.timeouts.slice(0, 6)
  expect(PULL_BUDGET_MS).toBe(10_000)
  expect(pullCalls.every(t => t > 0 && t <= PULL_FETCH_MS)).toBe(true)
  expect(pullCalls[3]).toBe(PULL_FETCH_MS)
  expect(pullCalls[0]).toBeLessThanOrEqual(PULL_STEP_MS)
})

// --- the brain's own startup hook owns the pull at the brain root --------------------------

const SETTINGS = { [`${BRAIN}/.claude/settings.json`]: JSON.stringify({ hooks: { SessionStart: [{ matcher: 'startup', hooks: [{ type: 'command', command: 'py -3 "${CLAUDE_PROJECT_DIR}/core/scripts/startup.py"' }] }] } }) }

test('at the brain root with the startup hook: no fetch or merge from the mod; rules and commits stay', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: { ...FILES, ...SETTINGS }, gitBy: behind(2), git: { exitCode: 0, stdout: LOG } })
  const r = await $.classic.SessionStart({ source: 'startup' })
  expect(w.runs.map(x => x[4])).toEqual(['log'])
  expect(r.additionalContext).toHaveLength(2)
  expect(r.additionalContext!.some(n => n.startsWith('brain pull'))).toBe(false)
  expect(w.fires().some(f => f.check === 'brain-pull')).toBe(false)
})

test('a brain subfolder: the startup hook does not run there, so the mod pulls', async ($, on) => {
  engine(on, { config: { brainRoot: '.' }, files: SETTINGS, gitBy: behind(2), cwd: () => `${BRAIN}/drafts` })
  expect((await $.classic.SessionStart({ source: 'startup' })).additionalContext![0]).toBe('brain pulled: 2 commits from origin/main')
})

test('the brain root with no startup hook in its settings: the mod pulls', async ($, on) => {
  engine(on, { config: { brainRoot: '.' }, files: { [`${BRAIN}/.claude/settings.json`]: '{"hooks":{}}' }, gitBy: behind(1) })
  expect((await $.classic.SessionStart({ source: 'startup' })).additionalContext![0]).toBe('brain pulled: 1 commit from origin/main')
})
