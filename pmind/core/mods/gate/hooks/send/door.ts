import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { isReadTool, loadOrHint, strings, toolSuffix, toolWords } from '../shared/brain-config'
import { locks } from '../rule-locks/locks'
import { checksFor, loadChecks, receiptFor, runChecks, sha256Hex, type CheckHit, type CheckRow } from '../shared/checks'
import { config, data, owner, prototypeFolders, quoteNote, ruleNote } from '../data'
import { askKey, draftsRoot, isOwnersPrompt, liveText, ownerPrompts, receiptsDir } from './ticket'
import { cleanupWarns, proseFields, ticketTextWarns } from './ticket-text'
import { gateOf, isChatSend, isDocsWrite, isListedSend, prefixOf, serverWord, ticketRx } from './tools'

// The send door: what leaves the chat. Every tool name, folder
// and receipt path comes from config; the patterns are checks.json rows (tier `send`) run by
// shared/checks.ts.
//   write-deny     a write under config writeGates.deny (the chat for this owner) is denied
//   write-yes      a write under writeGates.ask asks until the session's yes for that connector
//                  (one yes covers the session); the ticket tool's yes is the ticket guard's
//                  (a docs tool page create or update under gate.docsPrefixes is a publish)
//   send-receipt   a send, ticket write, publish or clipboard copy of draft text, or naming a draft
//                  file, with no ship.py receipt for the draft's current text is denied
//   rows           the `send` rows: block denies, ask asks, warn rides along. slack-format runs on
//                  chat sends, ticket-bullet on ticket writes, meta-scan on publishes (an Artifact
//                  publish reads its file); the rest (placeholder, em-dash, banlist) on every send.
//                  test-accounts runs in brain-guard's data hand-off check.
//   publish-anyway the owner's own prompt saying "publish anyway" (or send, post, ship, share)
//                  lets the next publish past its meta-scan blocks, once; they ride along as warns.
//                  The pass ends with that call or the owner's next prompt. Other block rows and
//                  the receipt deny still deny.
//   ticket text    ticket-text.ts warns (raw URLs, removals with no replacement, customer needs, owner labels,
//                  design tickets) and the cleanup plan warn on a draft edit

export const TAG = 'send-door'
const msg = (id: string, text: string) => `${TAG} [${id}]: ${text}`
const SHELLS = /^(?:Bash|PowerShell)$/
const RESERVED = new Set(['tool', 'tool_use_id', 'agentId', 'requestMeta', 'consent', 'transcript_path'])

type Pre = HookOf<'classic.PreToolUse'>
type Kind = 'chat' | 'ticket' | 'publish' | 'clipboard'

/** A shell command that copies to the clipboard: the tool as a command word. `clip-path` is not. */
export const CLIP = /(?:^|[|;&(`\n]|\$\()\s*(?:set-clipboard|scb|clip(?:\.exe)?|pbcopy|xclip|xsel|wl-copy)(?=$|[\s;|&)`])/im

// A send under a never-write connector: a word that posts (a draft, a delete or a read is not;
// the lock table asks on deletes).
const SEND_WORDS = new Set(['send', 'post', 'schedule', 'reply', 'forward', 'publish', 'complete', 'upload', 'react', 'share', 'invite'])
export function isSendVerb(tool: string, prefix: string): boolean {
  const words = toolWords(toolSuffix(tool, prefix))
  return !words.some(w => w === 'draft' || w === 'delete' || w === 'trash') && words.some(w => SEND_WORDS.has(w))
}

export function kindOf(tool: string, call: Record<string, unknown>): Kind | undefined {
  if (isChatSend(tool)) return 'chat'
  const t = prefixOf('ticketTool')
  if (ticketRx().any.test(tool) && !ticketRx().delete.test(tool) && !isReadTool(tool, t)) return 'ticket'
  if (tool === 'Artifact') return call.action === undefined || call.action === 'publish' ? 'publish' : undefined
  if (isListedSend(tool) || isDocsWrite(tool)) return 'publish'
  if (SHELLS.test(tool) && CLIP.test(String(call.command ?? ''))) return 'clipboard'
  return undefined
}

// ---------------------------------------------------------------------------------------------
// Texts.

/** Every string inside a tool input, except the engine's own fields. */
export function inputTexts(input: Record<string, unknown>): string[] {
  const out: string[] = []
  const walk = (v: unknown, depth: number) => {
    if (depth > 6) return
    if (typeof v === 'string') {
      if (v.trim() !== '') out.push(v)
    } else if (Array.isArray(v)) for (const x of v) walk(x, depth + 1)
    else if (v !== null && typeof v === 'object') for (const x of Object.values(v)) walk(x, depth + 1)
  }
  for (const [k, v] of Object.entries(input)) if (!RESERVED.has(k)) walk(v, 0)
  return out
}

/** A rendered page as text: scripts, styles and tags out, entities left. */
export const pageText = (html: string): string =>
  html
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/<\/(?:p|div|li|h[1-6]|tr|br|section|article|header|footer)>/gi, '\n')
    .replace(/<[^>]+>/g, ' ')

const slash = (p: string) => p.replace(/\\/g, '/')
const isAbs = (p: string) => /^(?:[A-Za-z]:)?\//.test(slash(p))

async function absPath($: Pick<EngineInterface, 'session' | 'env'>, p: string): Promise<string> {
  let s = slash(p)
  if (s === '~' || s.startsWith('~/')) {
    const home = slash((await $.env.get('HOME')) ?? (await $.env.get('USERPROFILE')) ?? '')
    s = `${home}${s.slice(1)}`
  }
  if (isAbs(s)) return s
  const cwd = slash((await $.session.cwd()) ?? '')
  return cwd ? `${cwd.replace(/\/+$/, '')}/${s}` : s
}

const isPrototype = (p: string) => prototypeFolders().some(f => slash(p).toLowerCase().includes(f))

// ---------------------------------------------------------------------------------------------
// Drafts and receipts: draft text leaves only with a ship.py receipt for its current sha.

/** A line shorter than this after normalizing never ties a text to a draft. */
export const MIN_LINE = 20

/** One line as a send would carry it: no list marker, heading mark, emphasis or case. */
export function normLine(line: string): string {
  return line
    .replace(/^\s*(?:(?:[-*+>]|•|#{1,6}|\d+[.)])\s+)*(?:\[[ xX]\]\s+)?/, '')
    .replace(/[*_`~]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}
export const longLines = (text: string): string[] => text.split(/\r?\n/).map(normLine).filter(l => l.length >= MIN_LINE)

const LINK_ONLY = /^(?:<?https?:\/\/\S+?>?|\[[^\]]*\]\(\S+\)|<https?:\/\/[^|>\s]+\|[^>]*>)[.,;:!?]*$/i
export const isLinkLine = (normalized: string): boolean => LINK_ONLY.test(normalized.trim())

export type Draft = { path: string; rel: string; receipted: boolean; lines: ReadonlySet<string>; text: string }

/** The verdict on one outbound text: a reason when it carries draft lines with no receipt.
 * - its exact text has a receipt: passes
 * - fewer than 2 of its long lines are in a draft (link-only lines skipped), and under half of
 *   them: not draft text, passes
 * - else every long line must be the owner's or in a receipted draft */
export function receiptReason(text: string, receipted: boolean, drafts: readonly Draft[], ownerText: string): string | undefined {
  if (receipted) return undefined
  const lines = longLines(text).filter(l => !isLinkLine(l) && !ownerText.includes(l))
  const inDraft = (l: string) => drafts.filter(d => d.lines.has(l))
  const shared = lines.filter(l => inDraft(l).length > 0).length
  if (shared === 0 || (shared < 2 && shared * 2 < lines.length)) return undefined
  const unreceipted = new Set<string>()
  const changed: string[] = []
  for (const l of lines) {
    const ds = inDraft(l)
    if (ds.some(d => d.receipted)) continue
    if (ds.length) for (const d of ds) unreceipted.add(d.rel)
    else changed.push(l)
  }
  if (!unreceipted.size && !changed.length) return undefined
  const parts: string[] = []
  if (unreceipted.size) parts.push(`${[...unreceipted].join(', ')} has no ship receipt for its current text`)
  if (changed.length) parts.push(`${changed.length} line(s) differ from every shipped draft, first: "${changed[0]!.slice(0, 80)}"`)
  return `${parts.join('; ')}. Run core/scripts/ship.py on the draft (a clean run writes the receipt), then send its exact text`
}

export const ownerBlob = (prompts: readonly string[]): string => prompts.map(p => p.split(/\r?\n/).map(normLine).join('\n')).join('\n')

const MAX_DRAFTS = 400
const MAX_ENTRIES = 5000

async function readDrafts($: EngineInterface): Promise<Draft[]> {
  const root = draftsRoot()
  const brain = data().brainRoot
  const found: { path: string; mtimeMs: number }[] = []
  let seen = 0
  const walk = async (d: string, depth: number) => {
    if (depth > 8 || seen >= MAX_ENTRIES) return
    const entries = await $.fs.list(d).catch(() => [])
    for (const en of entries) {
      if (++seen > MAX_ENTRIES) return
      const p = `${d}/${en.name}`
      if (en.kind === 'dir') await walk(p, depth + 1)
      else if (en.kind === 'file' && /\.(?:md|txt)$/i.test(en.name)) found.push({ path: p, mtimeMs: typeof en.mtimeMs === 'number' ? en.mtimeMs : 0 })
    }
  }
  if (brain && (await $.fs.exists(root).catch(() => false))) await walk(root, 0)
  if (!found.length) return []
  found.sort((a, b) => b.mtimeMs - a.mtimeMs || (a.path < b.path ? 1 : a.path > b.path ? -1 : 0))
  const dir = await receiptsDir($)
  const out: Draft[] = []
  for (const { path } of found.slice(0, MAX_DRAFTS)) {
    try {
      const text = await $.fs.read(path)
      const rel = path.startsWith(`${brain}/`) ? path.slice(brain.length + 1) : path
      out.push({ path, rel, text, receipted: (await receiptFor($, dir, await sha256Hex(text))) !== undefined, lines: new Set(longLines(text)) })
    } catch {
      // an unreadable draft cannot be sent from either
    }
  }
  return out
}

const mentions = (command: string, rel: string): boolean => {
  const c = slash(command)
  if (c.includes(slash(rel))) return true
  const base = rel.split('/').pop() ?? rel
  return new RegExp(`(?:^|[\\s/'"=(])${base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?=$|[\\s'";|)&>])`).test(c)
}

/** The send-receipt deny for this call, or undefined. */
export async function receiptDeny($: EngineInterface, kind: Kind, call: Record<string, unknown>, texts: string[]): Promise<string | undefined> {
  const drafts = await readDrafts($)
  if (!drafts.length) return undefined
  const all = [...texts]
  if (kind === 'clipboard') for (const d of drafts) if (mentions(texts[0] ?? '', d.rel)) all.push(d.text)
  // A string that is the path of a draft: that draft goes out whole.
  for (const s of inputTexts(call)) {
    if (s.length > 400 || /\n/.test(s)) continue
    const abs = await absPath($, s.trim())
    const d = drafts.find(x => x.path.toLowerCase() === abs.toLowerCase())
    if (d && !d.receipted)
      return msg('send-receipt', `this ${kind === 'clipboard' ? 'clipboard copy' : kind === 'ticket' ? 'ticket write' : 'send'} names ${d.rel}, which has no ship receipt for its current text. Run scripts/ship.py on it, then retry${ruleNote('send-receipt')}.`)
  }
  // The owner's lines pass, and on a ticket write so do the lines of the live text read this session
  // (a full-text save keeps them; they are not new draft text).
  const live = kind === 'ticket' && typeof call.id === 'string' ? await liveText($, call.id) : undefined
  const owner = ownerBlob([...(await ownerPrompts($)), ...(live ? [live] : [])])
  const dir = await receiptsDir($)
  for (const t of all) {
    const reason = receiptReason(t, (await receiptFor($, dir, await sha256Hex(t))) !== undefined, drafts, owner)
    if (reason) return msg('send-receipt', `this ${kind === 'clipboard' ? 'clipboard copy' : kind === 'ticket' ? 'ticket write' : 'send'} is denied: ${reason}${ruleNote('send-receipt')}.`)
  }
  return undefined
}

// ---------------------------------------------------------------------------------------------
// Rows.

const ONLY: Record<string, Kind> = { 'slack-format': 'chat', 'ticket-bullet': 'ticket', 'meta-scan': 'publish' }
const ELSEWHERE = new Set(['test-accounts'])

export function rowsFor(rows: readonly CheckRow[], kind: Kind): CheckRow[] {
  return checksFor(rows, 'send').filter(r => !ELSEWHERE.has(r.id) && (ONLY[r.id] === undefined || ONLY[r.id] === kind) && (kind !== 'clipboard' || r.id === 'placeholder'))
}

/** A pipe table needs a pipe row above its rule line. */
const PIPE_ROW = /^\s*\|.*\|\s*$/
export const pipeTableRuleLines = (text: string): Set<number> => {
  const lines = text.split('\n')
  const out = new Set<number>()
  lines.forEach((l, i) => {
    if (i > 0 && PIPE_ROW.test(lines[i - 1]!)) out.add(i + 1)
  })
  return out
}

const hitText = (h: CheckHit) => msg(h.id, `${h.message}${h.line ? ` (line ${h.line})` : ''}${ruleNote(h.id) || (h.rule ? ` (rule ${h.rule})` : '')}.${quoteNote(h.id)}`)

/** The texts a call sends, for the rows: the chat message, the ticket's prose fields, a publish's
 *  file (an Artifact's page as text) and strings, a clipboard command. */
async function sendTexts($: EngineInterface, kind: Kind, tool: string, call: Record<string, unknown>): Promise<string[]> {
  if (kind === 'chat') return [call.message, call.text].filter((v): v is string => typeof v === 'string')
  if (kind === 'ticket') {
    const fields = proseFields(tool, call).map(([, t]) => t)
    return fields.length ? fields : inputTexts(call).filter(s => s.length > 40 || /\s/.test(s))
  }
  if (kind === 'clipboard') return [String(call.command ?? '')]
  const out: string[] = []
  const fp = typeof call.file_path === 'string' ? call.file_path : ''
  if (fp) {
    const abs = await absPath($, fp)
    if (isPrototype(abs)) return []
    // A file the engine cannot read is no file to scan.
    const raw = await $.fs.exists(abs).then(ok => (ok ? $.fs.read(abs) : undefined)).catch(() => undefined)
    if (raw !== undefined) out.push(/\.html?$/i.test(abs) ? pageText(raw) : raw)
  }
  if (tool !== 'Artifact') out.push(...inputTexts(call).filter(s => s !== fp))
  return out
}

// ---------------------------------------------------------------------------------------------
// write-yes: the session's yes per writeGates.ask connector.

const writeYesKey = { plugin: 'gate', key: 'writeYes' } as const
const askedKey = { plugin: 'gate', key: 'asked' } as const
const GO_WORD = /\b(?:yes|yep|push|pushed|approved?|go ahead|do it|ship it)\b/i

/** The writeGates.ask prefix this write needs a yes for (the ticket tool has its own), or undefined. */
export function needsYes(tool: string): string | undefined {
  const p = gateOf(tool, 'ask')
  if (!p || isReadTool(tool, p)) return undefined
  if (ticketRx().any.test(tool) || p.toLowerCase() === prefixOf('ticketTool').toLowerCase()) return undefined
  // A lock row that asks on this tool holds its own session yes (sheets-write and decide.ts sheetsYes).
  if (locks().some(l => l.action === 'ask' && !l.when && l.tool?.test(tool))) return undefined
  return p
}

// publish-anyway: one publish past the meta scan, on the owner's own words.
const anywayKey = { plugin: 'gate', key: 'publishAnyway' } as const
const ANYWAY_ROW = 'meta-scan'
export const ANYWAY = /\b(?:publish|send|post|ship|share)(?:\s+(?:it|this|that|the page|them))?\s+anyway\b/i
export const anywayHint = (): string =>
  msg('publish-anyway', `fix the page, or, if ${owner()} wants it out as it is, ${owner()} says "publish anyway" in their own message: that lets the next publish past these meta-scan hits, once. Never say it for them.`)

/** True, and the pass used up, when the owner's prompt this turn said publish anyway. */
async function takeAnyway($: EngineInterface): Promise<boolean> {
  if ((await $.state.get(anywayKey)).value !== true) return false
  await $.state.set(anywayKey, false)
  return true
}

async function hasWriteYes($: EngineInterface, prefix: string): Promise<boolean> {
  const v = (await $.state.get(writeYesKey)).value
  return Array.isArray(v) && v.includes(prefix)
}
async function addWriteYes($: EngineInterface, prefix: string): Promise<void> {
  const v = (await $.state.get(writeYesKey)).value
  const list = Array.isArray(v) ? v : []
  if (!list.includes(prefix)) await $.state.set(writeYesKey, [...list, prefix])
}

// ---------------------------------------------------------------------------------------------
// Hooks.

export async function doorPreToolUse($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const warns: string[] = [...cleanupWarns(tool, call)]
  // write-deny: nothing is written under a never-write connector.
  const deny = gateOf(tool, 'deny')
  if (deny && isSendVerb(tool, deny))
    return { deny: msg('write-deny', `${tool} writes to a tool ${owner()} never lets the brain write to (config writeGates.deny); the brain drafts, ${owner()} sends${ruleNote('write-deny')}.${quoteNote('write-deny')}`) }
  const asks: string[] = []
  const yesFor = needsYes(tool)
  if (yesFor && !(await hasWriteYes($, yesFor)))
    asks.push(msg('write-yes', `${tool} writes outside the chat, and ${owner()} has not said yes to ${serverWord(yesFor) || yesFor} writes this session. One yes covers the session${ruleNote('write-yes')}.${quoteNote('write-yes')}`))
  const kind = kindOf(tool, call)
  if (kind) {
    const texts = await sendTexts($, kind, tool, call)
    const r = await receiptDeny($, kind, call, texts)
    if (r) return { deny: r }
    const l = await loadOrHint($, 'gate')
    const rows = rowsFor(await loadChecks($, l.config ? l : undefined), kind)
    const hits: CheckHit[] = []
    for (const t of texts) {
      const pipes = pipeTableRuleLines(t)
      for (const h of runChecks(rows, t, { place: 'send', config: config(), tools: [tool] }))
        if (!(h.id === 'slack-format' && h.group === 'pipe-table' && !pipes.has(h.line))) hits.push(h)
    }
    const blocks = hits.filter(h => h.answer === 'block')
    if (blocks.length && blocks.every(h => h.id === ANYWAY_ROW) && (await takeAnyway($))) {
      warns.push(msg('publish-anyway', `${owner()} said publish anyway, so these meta-scan hits pass this one call:`), ...blocks.map(hitText))
    } else if (blocks.length) {
      const scan = blocks.every(h => h.id === ANYWAY_ROW) ? `\n${anywayHint()}` : ''
      return { deny: blocks.map(hitText).join('\n') + scan }
    }
    asks.push(...hits.filter(h => h.answer === 'ask').map(hitText))
    warns.push(...hits.filter(h => h.answer === 'warn').map(hitText))
    if (kind === 'ticket') warns.push(...ticketTextWarns(tool, call))
  }
  if (!asks.length && !warns.length) return next(e)
  // What lies beneath (the ticket guard, then the engine) still answers: a deny there stands, and
  // its ask joins the door's in one prompt.
  const below = await next(e)
  if (below.deny !== undefined) return below
  const context = [...(below.additionalContext ?? []), ...warns]
  if (!asks.length) return { ...below, additionalContext: context }
  return { ...below, ask: [...asks, ...(typeof below.ask === 'string' ? [below.ask] : [])].join('\n'), ...(context.length ? { additionalContext: context } : {}) }
}
export function doorPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Pre>>[1], next: Parameters<CatchHandler<Pre>>[2]) {
  if (next.called) return next(e)
  const call = e as unknown as Record<string, unknown>
  const kind = kindOf(String(call.tool), call)
  return kind || needsYes(String(call.tool)) ? { deny: msg('send-receipt', `the send door could not run on this call (${next.error instanceof Error ? next.error.message : JSON.stringify(next.error)}), so it is denied (fail closed).`) } : next(e)
}

export async function doorToolCall($: EngineInterface, e: Parameters<HookOf<'tool.call'>>[1], next: Parameters<HookOf<'tool.call'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const yesFor = needsYes(tool)
  if (!yesFor) return next(e)
  const r = await next(e)
  if (r.deny !== undefined || r.isError) return r
  // A write the gate asked on ran: the owner said yes for that connector this session.
  const was = (await $.state.get(askedKey)).value ?? []
  if (was.includes(askKey(call))) await addWriteYes($, yesFor).catch(() => undefined)
  return r
}
export function doorToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'tool.call'>>>[1], next: Parameters<CatchHandler<HookOf<'tool.call'>>>[2]) {
  return next(e)
}

// The owner's prompt: naming a write-gated connector with a go word is that connector's yes.
export async function doorPromptSubmit($: EngineInterface, e: Parameters<HookOf<'classic.UserPromptSubmit'>>[1], next: Parameters<HookOf<'classic.UserPromptSubmit'>>[2]) {
  const ev = e as unknown as { prompt?: unknown; source?: unknown; agent_id?: unknown }
  if (isOwnersPrompt(ev)) {
    const p = String(ev.prompt)
    // Each owner prompt sets or clears the publish-anyway pass: it lasts one turn at most.
    await $.state.set(anywayKey, ANYWAY.test(p)).catch(() => undefined)
    if (GO_WORD.test(p))
      for (const prefix of strings((config().writeGates as Record<string, unknown> | undefined)?.ask)) {
        const w = serverWord(prefix)
        if (w && prefix.toLowerCase() !== prefixOf('ticketTool').toLowerCase() && new RegExp(`\\b${w}\\b`, 'i').test(p)) await addWriteYes($, prefix).catch(() => undefined)
      }
  }
  return next(e)
}
export function doorPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[2]) {
  return next(e)
}
