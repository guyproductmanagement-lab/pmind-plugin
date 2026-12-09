import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { On } from 'claude-code'
import { CHECK, duplicateWarnings, filingPatterns, filingWarnings, isWaitingFile, parse, shapeWarnings, whereOf } from './open-items'
import { resetConfigCache } from './shared/brain-config'

// A made-up brain under a test home. The waiting list path comes from the config's
// paths.waitingList, never from code; PM_BRAIN_CONFIG points the mod at the config.
const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/brain`
const CFG = `${BRAIN}/brain.config.json`
const REL = 'knowledge/org/waiting-on-owner.md'
const PATH = `${BRAIN}/${REL}`
const RULE = {
  label: 'rules/open-items.md § Open an item',
  notes: 'rules/open-items.md § Open an item',
  filing: 'rules/open-items.md § Check new input',
  duplicate: 'rules/open-items.md § Close an item',
}
// The FILING regex, one source per alternative.
const PATTERNS = [
  '\\bstrategy\\.md\\b',
  '\\bgrid (?:cell|row)s?\\b',
  '\\bledger\\b',
  '\\bwhich (?:brain )?file\\b',
  '\\bwhere (?:to file|it should live)\\b',
  '\\bhold (?:the|this|that) number\\b',
]
const CONFIG = {
  brainRoot: '.',
  paths: { waitingList: REL },
  checks: {
    [CHECK.label]: { rule: RULE.label },
    [CHECK.notes]: { rule: RULE.notes },
    [CHECK.filing]: { rule: RULE.filing, patterns: PATTERNS },
    [CHECK.duplicate]: { rule: RULE.duplicate },
  },
}
const FIRES = `${HOME}/.claude/mod-fires/2027-03.jsonl`

// The engine hands fs.read native paths: on Windows /Users/user arrives as
// D:\Users\user. Compare with slashes and no drive letter.
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

// A full waiting list's structure: H1, preamble, a Decisions section with context
// lines, dated "Added" groups, numbered items (one with indented sub-lines,
// one PARKED, a duplicate rank, a skipped rank), then the Handed off and
// Resolved sections whose lines are not waiting on the owner.
const FIXTURE = `# Waiting on the owner, ranked

One ranked list of what waits on the owner: a decision, a go, a send or a review.
Rules: only items waiting on the owner; ranked by impact.

## Decisions

Context for this list, 2027-03-02:
Docs week closed 03-01; the search sprint opens 03-03

Added 2027-03-04 from the onboarding review:
2. PARKED by the owner 2027-03-04 ("not this quarter"). Shared folders for guests. Source: drafts/y.md

Added 2027-03-09, top priority:
0. Offline drafts, the mobile blocker. Exit test agreed 2027-03-10: a draft written offline syncs once.
   Help text, open 2027-03-11: wording pending. Source: drafts/offline/README.md
   Conflict rule, open 2027-03-10: last edit wins. Source: knowledge/c.md
2. Search ranking, revised 2027-03-10. Approach: title matches above body matches (the owner picked B).

Added 2027-03-12:
1. Export to PDF: a page break per heading as a quick fix (two days, desktop only).
3. Tag colors naming pass (Pat's ask, Mar 11), only the palette is done.
5. Quinn: a one-page summary of the spring plan for the Northwind pilot review.
8. Morgan: thumbs up or down on the template gallery draft, Ledger channel, 03-11; still quiet.
Checked 2027-03-12: items 0, 1, 3 still open.

## Handed off, 2027-03-05

1. Sharing analytics as a separate track, retention charts left for later

## Resolved without asking

4. Initech sandbox key: withdrawn by the owner 2027-02-26
`

const NOW = Date.parse('2027-03-13T09:00:00Z')

type Files = { text: string | undefined; reads: number }

/** The config file and the fire log on a made-up disk; `config: null` means no config. */
function disk(on: On, config: Record<string, unknown> | null = CONFIG) {
  resetConfigCache()
  const written: Record<string, string> = {}
  mock.env(on, { HOME, PM_BRAIN_CONFIG: CFG })
  on('fs.exists', (_, e) => ({ value: config !== null && norm(e.path) === CFG }))
  on('fs.write', (_, e) => {
    written[norm(e.path)] = e.text
    return { value: undefined }
  })
  return written
}

function engine(on: On, files: Files, config: Record<string, unknown> | null = CONFIG) {
  const written = disk(on, config)
  on('session.cwd', () => ({ value: '/' }))
  on('fs.read', (_, e) => {
    if (norm(e.path) === CFG && config !== null) return { value: JSON.stringify(config) }
    if (norm(e.path) in written) return { value: written[norm(e.path)]! }
    if (norm(e.path) !== PATH) throw new Error(`ENOENT: ${e.path}`)
    files.reads++
    if (files.text === undefined) throw new Error(`ENOENT: ${e.path}`)

    return { value: files.text }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
}

function start($: Engine) {
  return $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
}

function complete($: Engine) {
  return $.turn.complete({
    answer: 'done',
    durationMs: 1,
    isAborted: false,
    turnId: 't',
    reason: 'answer',
  })
}

type Item = { rank: string; text: string; added?: string }
// The last items the mod wrote: agents-pane reads this value to draw it.
let stored: Item[] = []

function capture(on: On) {
  stored = []
  on('state.set', ((_: unknown, e: { plugin: string; key: string; value: unknown }, next: (e: unknown) => unknown) => {
    if (e.plugin === 'agents-pane' && e.key === 'openItems') {
      // A Shaped value arrives wrapped with its shape tag.
      const v = e.value as Item[] | { value: Item[] }
      stored = Array.isArray(v) ? v : v.value
    }

    return next(e)
  }) as never)
}

function texts(): string[] {
  return stored.map(item => `${item.rank}. ${item.text}`)
}

test('parses the full format: newest date first, then rank, open sections only, parked left out', async ($, on) => {
  capture(on)
  engine(on, { text: FIXTURE, reads: 0 })
  mock.clock(on, { now: NOW })
  await start($)
  expect(texts()).toEqual([
    '1. Export to PDF: a page break per heading as a quick fix (two days, desktop only).',
    "3. Tag colors naming pass (Pat's ask, Mar 11), only the palette is done.",
    '5. Quinn: a one-page summary of the spring plan for the Northwind pilot review.',
    '8. Morgan: thumbs up or down on the template gallery draft, Ledger channel, 03-11; still quiet.',
    '0. Offline drafts, the mobile blocker. Exit test agreed 2027-03-10: a draft written offline syncs once.',
    '2. Search ranking, revised 2027-03-10. Approach: title matches above body matches (the owner picked B).',
  ])
  expect(stored[0]?.added).toBe('2027-03-12')
  expect(stored[4]?.added).toBe('2027-03-09')
})

// Most sections carry their date in the heading, not an "Added" line.
const HEADINGS = `# Waiting on the owner, ranked

## Open, no date
0. Undated top rank

## Added 2026-11-06, meeting notes ingest from the Robin sync
1. Heading dated rank 1
0. Heading dated rank 0
Added 2026-11-09 after the sweep:
5. Added line beats the heading

## Checked 2026-11-08 14:00 UTC, Slack sweep 2026-11-01 to 2026-11-08
3. Checked rank 3, first in file
3. Checked rank 3, second in file
2. Checked rank 2
4. PARKED: not shown
5. Closed by the owner: not shown

## Resolved 2026-11-10
1. Resolved: not shown

## Later, undated
2. Undated rank 2
`

test('a heading date dates its section; an Added line overrides it; newest first, undated last', async ($, on) => {
  capture(on)
  engine(on, { text: HEADINGS, reads: 0 })
  mock.clock(on, { now: NOW })
  await start($)
  expect(stored).toEqual([
    { rank: '5', text: 'Added line beats the heading', added: '2026-11-09' },
    { rank: '2', text: 'Checked rank 2', added: '2026-11-08' },
    { rank: '3', text: 'Checked rank 3, first in file', added: '2026-11-08' },
    { rank: '3', text: 'Checked rank 3, second in file', added: '2026-11-08' },
    { rank: '0', text: 'Heading dated rank 0', added: '2026-11-06' },
    { rank: '1', text: 'Heading dated rank 1', added: '2026-11-06' },
    { rank: '0', text: 'Undated top rank' },
    { rank: '2', text: 'Undated rank 2' },
  ])
})

test('an empty or missing file stores no items and never blocks the session', async ($, on) => {
  capture(on)
  engine(on, { text: undefined, reads: 0 })
  mock.clock(on, { now: NOW })
  const started = await start($)
  expect(started).toMatchObject({ cwd: '/' })
  expect(texts()).toEqual([])
})

test('a change is read on turn end and on the 60s tick', async ($, on) => {
  const files: Files = { text: '## Decisions\n0. First thing', reads: 0 }
  capture(on)
  engine(on, files)
  const clock = mock.clock(on, { now: NOW })
  await start($)
  expect(texts()).toEqual(['0. First thing'])

  files.text = '## Decisions\n0. Second thing\n1. Third thing'
  await complete($)
  expect(texts()).toEqual(['0. Second thing', '1. Third thing'])

  files.text = '## Decisions\n0. Fourth thing'
  const before = files.reads
  await clock.advance(60_000)
  expect(files.reads).toBeGreaterThan(before)
  expect(texts()).toEqual(['0. Fourth thing'])
})

// Line shape check after a write (rule: config checks.open-items-label.rule).

const LIVE = '## Added 2026-11-12\n1. [Pick the sync date, Sam] Sam asked 11-11. A: x. B: y.\n\n## Resolved\n\n2. old\n'

function writes(on: On, file: { text: string }, config: Record<string, unknown> | null = CONFIG, path = PATH) {
  const written = disk(on, config)
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.read', (_, e) => {
    if (norm(e.path) === CFG && config !== null) return { value: JSON.stringify(config) }
    if (norm(e.path) in written) return { value: written[norm(e.path)]! }
    if (norm(e.path) !== path) throw new Error('ENOENT')
    return { value: file.text }
  })
  on('tool.call', (_, e) => {
    const c = e as unknown as { tool: string; content?: string; old_string?: string; new_string?: string }
    if (c.tool === 'Write') file.text = c.content ?? ''
    if (c.tool === 'Edit') file.text = file.text.replace(c.old_string ?? '', c.new_string ?? '')
    return { result: { ok: true } }
  })
  return written
}
const ctx = (r: { context?: readonly string[] }) => (r.context ?? []).join('\n')

test('a new item with no [ask, who] label warns', async ($, on) => {
  const file = { text: LIVE }
  writes(on, file)
  const r = await $.tool.call({ tool: 'Edit', file_path: PATH, old_string: '\n\n## Resolved', new_string: '\n3. Casey asked for the roadmap\n\n## Resolved' })
  expect(ctx(r)).toContain('do not open with a "[short ask, who]" label')
  expect(ctx(r)).toContain('3. Casey asked for the roadmap')
})

test('a labelled new item, a close on the item line and a relative path add nothing', async ($, on) => {
  const file = { text: LIVE }
  writes(on, file)
  const add = await $.tool.call({ tool: 'Edit', file_path: PATH, old_string: '\n\n## Resolved', new_string: '\n3. [Send the roadmap, Casey] Due Friday.\n\n## Resolved' })
  expect(add.context).toBeUndefined()
  const close = await $.tool.call({ tool: 'Edit', file_path: 'knowledge/org/waiting-on-owner.md', old_string: '1. [Pick', new_string: '1. Closed 2026-11-12. [Pick' })
  expect(close.context).toBeUndefined()
})

test('a note line that changes no item warns that the pane stays the same', async ($, on) => {
  const file = { text: LIVE }
  writes(on, file)
  const r = await $.tool.call({ tool: 'Edit', file_path: PATH, old_string: '## Resolved\n', new_string: '## Resolved\n\nClosed 2026-11-12: the sync date item, the owner said done.\n' })
  expect(ctx(r)).toContain('changes no item line, so the pane stays the same')
  expect(ctx(r)).toContain('Closed 2026-11-12: the sync date item')
})

test('other files are not checked', async ($, on) => {
  const file = { text: LIVE }
  writes(on, file)
  const r = await $.tool.call({ tool: 'Write', file_path: '/Users/user/Projects/brain/knowledge/org/done-log.md', content: '3. no label\n' })
  expect(r.context).toBeUndefined()
})

test('shapeWarnings against the full file shape', () => {
  expect(shapeWarnings(FIXTURE, FIXTURE)).toEqual([])
  // A heading plus a labelled item changes the list: no note warning.
  expect(shapeWarnings(FIXTURE, `${FIXTURE.replace('## Handed off', '## Added 2027-03-14\n9. [Reply to Jamie, Jamie] x\n\n## Handed off')}`)).toEqual([])
  // Old unlabelled items already in the file are not flagged again.
  expect(shapeWarnings(FIXTURE, FIXTURE.replace('8. Morgan', '8. Morgan:'))).toHaveLength(1)
})

test('filing: a new item that is a brain-only filing call warns; other new items and old ones do not', () => {
  const add = (line: string) => FIXTURE.replace('Added 2027-03-12:\n', `Added 2027-03-12:\n${line}\n`)
  const pats = filingPatterns(CONFIG)
  expect(pats).toHaveLength(6)
  expect(filingWarnings(FIXTURE, add('9. [Pricing grid cell 11 value, Claude] pick a value'), pats, RULE.filing)[0]).toContain(`Rule: ${RULE.filing}.`)
  expect(filingWarnings(FIXTURE, add('9. [strategy.md tension from the sweep, Claude] add it?'), pats)).toHaveLength(1)
  expect(filingWarnings(FIXTURE, add('9. [Launch date, Casey] ask for it'), pats)).toEqual([])
  expect(filingWarnings(FIXTURE, FIXTURE, pats)).toEqual([])
  // No patterns in config: the check is off.
  expect(filingWarnings(FIXTURE, add('9. [Pricing grid cell 11 value, Claude] pick a value'), filingPatterns({}))).toEqual([])
  // A pattern that does not compile is skipped.
  expect(filingPatterns({ checks: { [CHECK.filing]: { patterns: ['(', 'ledger'] } } })).toHaveLength(1)
})

// Numbers repeat across sections in a long-lived file (3, 5, 12, 13, 17 each appear on Closed or
// Parked lines and on an open line). The pane and "item N" mean the open line only.
const REPEATS = `# Waiting on the owner, ranked

## Added 2026-11-04 evening
3. Closed 2026-11-08, Robin: "done". Was: Q4 success metrics.
12. Parked 2026-11-08, Robin: "later". Comes back on that date.

## Added 2026-11-09
3. Parked 2026-11-09, Robin: "save in brain for now".

## Resolved 2026-11-05
5. [Old ask, Robin] closed by section

## Slack read 2026-11-14
3. [Reply to Robin with the ticket links, Robin] open one

## Slack asks recheck 2026-11-15
12. [Answer Robin on email settings, Robin] open twelve
`

test('repeated numbers: the pane keeps only the open line for each N', () => {
  const items = parse(REPEATS)
  expect(items.map(i => `${i.rank} ${i.text.slice(0, 7)}`)).toEqual(['12 [Answer', '3 [Reply '])
  expect(items.filter(i => i.rank === '3')).toHaveLength(1)
  expect(duplicateWarnings(REPEATS, REPEATS)).toEqual([])
})

test('duplicate open numbers: a new open item reusing an open N warns with the lowest free number', () => {
  const after = REPEATS.replace('12. [Answer', '3. [Second ask, Sam] clash\n12. [Answer')
  const w = duplicateWarnings(REPEATS, after)
  expect(w).toHaveLength(1)
  expect(w[0]).toContain('(3.)')
  expect(w[0]).toContain('Renumber the newer one to 1')
  // Reusing a number held only by Closed or Parked lines is fine.
  expect(duplicateWarnings(REPEATS, REPEATS.replace('12. [Answer', '5. [New ask, Sam] fine\n12. [Answer'))).toEqual([])
})

// Config: the path, the rule names and the fire log.

test('the waiting list path comes from config paths.waitingList; no config reads nothing', async ($, on) => {
  capture(on)
  const files: Files = { text: '## Decisions\n0. [First thing, Sam] x', reads: 0 }
  engine(on, files, null)
  mock.clock(on, { now: NOW })
  const started = await start($)
  expect(started).toMatchObject({ cwd: '/' })
  expect(texts()).toEqual([])
  expect(files.reads).toBe(0)
})

test('another paths.waitingList is read there, not at the old path', async ($, on) => {
  capture(on)
  const other = { ...CONFIG, paths: { waitingList: 'org/open.md' } }
  resetConfigCache()
  mock.env(on, { HOME, PM_BRAIN_CONFIG: CFG })
  on('session.cwd', () => ({ value: '/' }))
  on('fs.exists', (_, e) => ({ value: norm(e.path) === CFG }))
  on('fs.read', (_, e) => {
    if (norm(e.path) === CFG) return { value: JSON.stringify(other) }
    if (norm(e.path) === `${BRAIN}/org/open.md`) return { value: '## Open\n4. [Elsewhere, Sam] x' }
    throw new Error('ENOENT')
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  mock.clock(on, { now: NOW })
  await start($)
  expect(texts()).toEqual(['4. [Elsewhere, Sam] x'])
})

test('isWaitingFile: the file, its worktree copy, case-blind; never another file', () => {
  const where = whereOf(CONFIG, BRAIN)!
  expect(where.file).toBe(PATH)
  expect(isWaitingFile(PATH, where)).toBe(true)
  expect(isWaitingFile(PATH.toUpperCase(), where)).toBe(true)
  expect(isWaitingFile(PATH.replace(/\//g, '\\'), where)).toBe(true)
  expect(isWaitingFile(`${BRAIN}/.claude/worktrees/wt1/${REL}`, where)).toBe(true)
  expect(isWaitingFile(`${BRAIN}/.claude/worktrees/a/b/${REL}`, where)).toBe(false)
  expect(isWaitingFile(`${BRAIN}/knowledge/org/done-log.md`, where)).toBe(false)
  expect(isWaitingFile(`/elsewhere/${REL}`, where)).toBe(false)
  expect(whereOf({}, BRAIN)).toBeUndefined()
})

test('a worktree copy is checked too', async ($, on) => {
  const wt = `${BRAIN}/.claude/worktrees/wt1/${REL}`
  const file = { text: LIVE }
  writes(on, file, CONFIG, wt)
  const r = await $.tool.call({ tool: 'Edit', file_path: wt, old_string: '\n\n## Resolved', new_string: '\n3. Casey asked for the roadmap\n\n## Resolved' })
  expect(ctx(r)).toContain('do not open with a "[short ask, who]" label')
})

test('each warn names its rule from config and logs one fire line', async ($, on) => {
  const file = { text: LIVE }
  const d = writes(on, file)
  mock.clock(on, { now: NOW })
  const r = await $.tool.call({ tool: 'Edit', file_path: PATH, old_string: '\n\n## Resolved', new_string: '\n3. Casey: which file holds it\n1. [Clash, Sam] x\n\n## Resolved' })
  expect(ctx(r)).toContain(`Rule: ${RULE.label}.`)
  expect(ctx(r)).toContain(`Rule: ${RULE.filing}.`)
  expect(ctx(r)).toContain(`Rule: ${RULE.duplicate}.`)
  expect(ctx(r)).toContain('(waiting-on-owner.md numbering rule)')
  const lines = (d[FIRES] ?? '').trim().split('\n').map(l => JSON.parse(l))
  expect(lines.map(l => l.check)).toEqual([CHECK.label, CHECK.filing, CHECK.duplicate])
  expect(lines.every(l => l.mod === 'agents-pane' && l.answer === 'warn')).toBe(true)
  expect(lines[0]).toMatchObject({ rule: RULE.label })
})

test('no config: a write to the old path is not checked', async ($, on) => {
  const file = { text: LIVE }
  writes(on, file, null)
  const r = await $.tool.call({ tool: 'Write', file_path: PATH, content: '3. no label\n' })
  expect(r.context).toBeUndefined()
})

test('a check with no rule in config still warns, with no rule line', () => {
  const w = shapeWarnings(LIVE, LIVE.replace('## Resolved', '3. no label\n## Resolved'))
  expect(w).toHaveLength(1)
  expect(w[0]).not.toContain('Rule:')
})
