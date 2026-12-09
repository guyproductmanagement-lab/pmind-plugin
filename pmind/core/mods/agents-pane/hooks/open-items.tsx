// The Waiting on you list. Its state lives under
// agents-pane (openItems, openItemsSource): a plugin owns only its own.
// The waiting list is the brain file at config `paths.waitingList`, under `brainRoot`
// (brain.config.json, read through hooks/shared/brain-config.ts). No config, or no
// paths.waitingList: the list is empty and the write checks are off.
import { atom, read, update } from 'claude-code'
import type { CatchHandler, EngineInterface, HookOf, Register, Timer } from 'claude-code'

import type { OpenItem } from '../types'
import { checkRule, hintOnce, loadOrHint, section, slash, strings } from './shared/brain-config'
import type { BrainConfig } from './shared/brain-config'
import { fire } from './shared/fires'

const TICK_MS = 60_000
export const MOD = 'agents-pane'

/** Check ids: each names its rule from config `checks.<id>.rule` and logs one fire per warn. */
export const CHECK = {
  label: 'open-items-label',
  notes: 'open-items-notes',
  filing: 'open-items-filing',
  duplicate: 'open-items-duplicate',
} as const

// Bump the shape tag when an item's fields change: an older value is declined.
const items = atom({ plugin: 'agents-pane', key: 'openItems' } as const, [], {
  shape: 'items-1',
})
const source = atom({ plugin: 'agents-pane', key: 'openItemsSource' } as const, '')

type $ = EngineInterface

/** Sections whose items no longer wait on the owner: handed off, resolved or dropped. */
const CLOSED = /^(handed off|resolved|dropped)/i

/** Newest YYYY-MM-DD first; an undated item sorts after every dated one. */
function byDate(a: string | undefined, b: string | undefined): number {
  if (a === b) return 0
  if (a === undefined) return 1
  if (b === undefined) return -1

  return a < b ? 1 : -1
}

/**
 * Reads the waiting list: every top-level numbered line (`N. text`) under a
 * `##` section that is not Handed off, Resolved or Dropped, its text kept byte for
 * byte. Indented continuation lines belong to the item above and are not
 * rows. A section is dated by the first YYYY-MM-DD in its `##` heading
 * (`## Added 2026-11-06, ...`, `## Checked 2026-11-08 14:00 UTC, ...`); an
 * `Added YYYY-MM-DD` line inside it dates the items under that line instead.
 * An item that opens with PARKED, Parked or Closed is left out. Newest date
 * first; on the same date by rank number, then file order; undated items last.
 */
export function parse(text: string): OpenItem[] {
  const found: { item: OpenItem; at: number }[] = []
  let section: string | undefined
  let added: string | undefined
  const lines = text.split(/\r?\n/)
  for (const line of lines) {
    const heading = /^##\s+(.*)$/.exec(line)
    if (heading) {
      section = (heading[1] ?? '').trim()
      added = /\d{4}-\d{2}-\d{2}/.exec(section)?.[0]
      continue
    }
    if (section === undefined || CLOSED.test(section)) continue
    const date = /^Added\s+(\d{4}-\d{2}-\d{2})/.exec(line)
    if (date) {
      added = date[1]
      continue
    }
    const numbered = /^(\d+)\.\s+(.*\S)\s*$/.exec(line)
    if (!numbered) continue
    const body = numbered[2] ?? ''
    if (/^(parked|closed)\b/i.test(body)) continue
    const item: OpenItem = { rank: numbered[1] ?? '', text: body }
    if (added !== undefined) item.added = added
    found.push({ item, at: found.length })
  }

  return found
    .sort(
      (a, b) =>
        byDate(a.item.added, b.item.added) ||
        Number(a.item.rank) - Number(b.item.rank) ||
        a.at - b.at,
    )
    .map(one => one.item)
}

/** Where the waiting list sits: the absolute file, its path as config gives it, the brain root. */
export type Where = { file: string; rel: string; root: string; config: BrainConfig }

const isAbsolute = (p: string) => /^([A-Za-z]:)?\//.test(p)

/** The waiting list from config `paths.waitingList` (brain-relative or absolute), or undefined. */
export function whereOf(config: BrainConfig, brainRoot: string): Where | undefined {
  const raw = section(config, 'paths').waitingList
  if (typeof raw !== 'string' || raw.trim() === '') return undefined
  const rel = slash(raw.trim()).replace(/^\.\//, '')
  const root = slash(brainRoot)

  return { file: isAbsolute(rel) ? rel : `${root}/${rel}`, rel, root, config }
}

/** The waiting list for this session, or undefined with no config or no paths.waitingList. */
export async function waitingList($: $, hint = false): Promise<Where | undefined> {
  const l = await loadOrHint($, MOD)
  if (l.config === undefined) {
    if (hint) hintOnce($, l.hint)
    return undefined
  }

  return whereOf(l.config, l.brainRoot)
}

/** The file's text, or '' when there is no waiting list or it does not read. */
async function readFile($: $, hint = false): Promise<string> {
  const where = await waitingList($, hint)
  if (!where) return ''
  try {
    return await $.fs.read(where.file)
  } catch {
    return ''
  }
}

/** Reads the file and writes state only when its text changed, so the pane
 *  redraws on a change and never otherwise. */
export async function refresh($: $, hint = false): Promise<void> {
  const text = await readFile($, hint)
  if (text === (await read($, source))) return
  await update($, items, () => parse(text))
  await update($, source, () => text)
}

let ticker: Timer | undefined

function ensureTicker($: $): void {
  if (ticker) return
  ticker = $.clock.every(TICK_MS, () => {
    void refresh($).catch(() => undefined)
  })
}

// Line shape check (rule: config checks.open-items-label.rule).
// After a Write, Edit or MultiEdit of the waiting list (its copy in a brain
// worktree under <brainRoot>/.claude/worktrees/<name>/ too), the file is
// parsed before and after with parse() above:
// - a new item the pane reads whose text does not open with "[short ask, who]"
//   warns (the pane shows only that label);
// - lines the edit adds that the parser skips, when the edit leaves the item
//   list as it was, warn: the pane will not change (close or park the item
//   line itself; add a new item as a plain "N. [ask, who] text" line).
// Warn only, as context after the tool's result; a failed check adds nothing.
export const WRITE_TOOLS = new Set(['Write', 'Edit', 'MultiEdit'])
export const LABEL = /^\[[^\]]*\S[^\]]*,\s*[^\]]*\S[^\]]*\]/

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** True for the waiting list itself, or its copy in a brain worktree. Case-blind. */
export function isWaitingFile(path: string, where: Where): boolean {
  const p = slash(path).toLowerCase()
  if (p === where.file.toLowerCase()) return true
  if (isAbsolute(where.rel)) return false
  const rx = new RegExp(`^${escape(where.root.toLowerCase())}/\\.claude/worktrees/[^/]+/${escape(where.rel.toLowerCase())}$`)

  return rx.test(p)
}

/** " Rule: <rule>." when config names one, else nothing. */
const ruleNote = (rule: string | undefined) => (rule ? ` Rule: ${rule}.` : '')

/** The waiting list's file name, for the warn text. */
const nameOf = (file: string | undefined) => (file ? file.slice(file.lastIndexOf('/') + 1) : 'the waiting list')

const cut120 = (t: string) => (t.length > 120 ? `${t.slice(0, 120)}...` : t)

const sameItems = (a: OpenItem[], b: OpenItem[]) =>
  a.length === b.length && a.every((x, i) => x.rank === b[i]!.rank && x.text === b[i]!.text && x.added === b[i]!.added)

/** New items the pane reads with no "[short ask, who]" label. */
export function labelWarnings(before: string, after: string, rule?: string): string[] {
  const old = new Set(parse(before).map(i => i.text))
  const unlabeled = parse(after).filter(i => !old.has(i.text) && !LABEL.test(i.text))
  if (!unlabeled.length) return []
  return [
    'open-items: these new Waiting on you items do not open with a "[short ask, who]" label, so the pane row has no label:\n' +
      unlabeled.map(i => `  - ${i.rank}. ${cut120(i.text)}`).join('\n') +
      `\nStart each as "N. [what needs to happen, who asked] ...".${ruleNote(rule)}`,
  ]
}

/** Lines the edit adds that the pane never reads, when no item line changed. */
export function noteWarnings(before: string, after: string, rule?: string, file?: string): string[] {
  if (!sameItems(parse(before), parse(after))) return []
  const had = new Set(before.split(/\r?\n/))
  const notes = after.split(/\r?\n/).filter(l => l.trim() !== '' && !/^#/.test(l) && !had.has(l))
  if (!notes.length) return []
  return [
    `open-items: this edit to ${nameOf(file)} adds lines the Waiting on you pane never reads, and changes no item line, so the pane stays the same:\n` +
      notes.slice(0, 8).map(l => `  - ${cut120(l)}`).join('\n') +
      `\nClose or park an item by starting its own "N." line with Closed or Parked; add a new item as a plain "N. [ask, who] text" line.${ruleNote(rule)}`,
  ]
}

/** Both line shape warns, label first. */
export function shapeWarnings(before: string, after: string, rules: { label?: string; notes?: string; file?: string } = {}): string[] {
  return [...labelWarnings(before, after, rules.label), ...noteWarnings(before, after, rules.notes, rules.file)]
}

// Filing calls: a call that only changes where or how something sits in the brain is done on the
// session's own pick and told in one line, never queued on the waiting list. The words that mark
// one are data: config `checks.open-items-filing.patterns`, regex sources matched case-blind. No
// patterns: the check is off. Rule: config checks.open-items-filing.rule.

/** The filing patterns from config; a source that does not compile is skipped. */
export function filingPatterns(config: BrainConfig | undefined): RegExp[] {
  if (!config) return []
  const out: RegExp[] = []
  for (const src of strings(section(section(config, 'checks'), CHECK.filing).patterns)) {
    try {
      out.push(new RegExp(src, 'i'))
    } catch {
      // A bad pattern is skipped, never thrown.
    }
  }

  return out
}

export function filingWarnings(before: string, after: string, patterns: readonly RegExp[], rule?: string): string[] {
  if (!patterns.length) return []
  const old = new Set(parse(before).map(i => i.text))
  const hits = parse(after).filter(i => !old.has(i.text) && patterns.some(p => p.test(i.text)))
  if (!hits.length) return []
  return [
    'open-items: these new Waiting on you items look like brain-only filing calls:\n' +
      hits.map(i => `  - ${i.rank}. ${cut120(i.text)}`).join('\n') +
      `\nDo them on your own pick and say so in one line; never queue them on the owner.${ruleNote(rule)}`,
  ]
}

// Numbers repeat across sections (closed and parked lines keep their old N), which is fine: the
// pane and an "item N" lookup only ever mean the OPEN line. Two OPEN items with one number are not:
// the pane shows "N." twice and "close N" cannot pick a line. Warn when an edit adds such a clash,
// naming the lowest free number (the waiting list's own rule: a new item takes the lowest number
// no open item uses).
export function duplicateWarnings(before: string, after: string, rule?: string, file?: string): string[] {
  const count = (items: OpenItem[]) => {
    const m = new Map<string, number>()
    for (const i of items) m.set(i.rank, (m.get(i.rank) ?? 0) + 1)
    return m
  }
  const now = parse(after)
  const was = count(parse(before))
  const dup = [...count(now)].filter(([rank, n]) => n > 1 && n > (was.get(rank) ?? 0)).map(([rank]) => rank)
  if (!dup.length) return []
  const used = new Set(now.map(i => Number(i.rank)))
  let free = 1
  while (used.has(free)) free++
  return [
    `open-items: two or more open items now share a number (${dup.map(r => `${r}.`).join(', ')}), so the pane shows it twice and "item N" cannot pick one line:\n` +
      now
        .filter(i => dup.includes(i.rank))
        .map(i => `  - ${i.rank}. ${cut120(i.text)}`)
        .join('\n') +
      `\nRenumber the newer one to ${free}, the lowest number no open item uses (${nameOf(file)} numbering rule).${ruleNote(rule)}`,
  ]
}

async function absolute($: $, p: string): Promise<string> {
  const x = p.replace(/\\/g, '/')
  if (/^([A-Za-z]:)?\//.test(x)) return x
  return `${((await $.session.cwd()) ?? '').replace(/\\/g, '/').replace(/\/+$/, '')}/${x}`
}

// The list draws in agents-pane's one pane (Waiting on you, then Agents),
// which reads this mod's `items`; /open moved there with it.
// Registered by the merged register, chained with the other module's hook on 'session.start'.
export async function openItemsSessionStart($: EngineInterface, e: Parameters<HookOf<'session.start'>>[1], next: Parameters<HookOf<'session.start'>>[2]) {
  try {
    await refresh($, true)
    ensureTicker($)
  } catch {
    // Never hold the session up over the list.
  }

  return next(e)
}
export function openItemsSessionStartCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'session.start'>>>[1], next: Parameters<CatchHandler<HookOf<'session.start'>>>[2]) {
  return next(e)
}

// Registered by the merged register, chained with the other module's hook on 'turn.complete'.
export async function openItemsTurnComplete($: EngineInterface, e: Parameters<HookOf<'turn.complete'>>[1], next: Parameters<HookOf<'turn.complete'>>[2]) {
  const done = await next(e)
  if (e.agentId === undefined) {
    try {
      ensureTicker($)
      await refresh($)
    } catch {
      // The next tick tries again.
    }
  }

  return done
}
export function openItemsTurnCompleteCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'turn.complete'>>>[1], next: Parameters<CatchHandler<HookOf<'turn.complete'>>>[2]) {
  return next(e)
}

export const register: Register = on => {
  on('tool.call', async ($, e, next) => {
    const call = e as unknown as Record<string, unknown>
    if (!WRITE_TOOLS.has(String(call.tool)) || typeof call.file_path !== 'string') return next(e)
    const where = await waitingList($)
    if (!where) return next(e)
    const fp = await absolute($, call.file_path)
    if (!isWaitingFile(fp, where)) return next(e)
    const before = await $.fs.read(fp).catch(() => '')
    const r = await next(e)
    if (r.deny !== undefined || r.isError) return r
    try {
      const now = await $.fs.read(fp)
      const rule = (id: string) => checkRule(where.config, id)
      const groups: [string, string[]][] = [
        [CHECK.label, labelWarnings(before, now, rule(CHECK.label))],
        [CHECK.notes, noteWarnings(before, now, rule(CHECK.notes), where.file)],
        [CHECK.filing, filingWarnings(before, now, filingPatterns(where.config), rule(CHECK.filing))],
        [CHECK.duplicate, duplicateWarnings(before, now, rule(CHECK.duplicate), where.file)],
      ]
      const warns: string[] = []
      for (const [check, list] of groups) {
        if (!list.length) continue
        warns.push(...list)
        await fire($, { mod: MOD, check, answer: 'warn', rule: rule(check), detail: nameOf(where.file) })
      }
      return warns.length ? { ...r, context: [...(r.context ?? []), ...warns] } : r
    } catch {
      return r
    }
  }).catch(($, e, next) => next(e))
}
