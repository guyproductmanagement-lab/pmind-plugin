import type { EngineInterface } from 'claude-code'
import { section } from './shared/brain-config'
import { config } from './data'
import { chain } from './shared/combine'
import {
  ticketPostToolUse, ticketPostToolUseCatch, ticketPreToolUse, ticketPreToolUseCatch, ticketPromptSubmit, ticketPromptSubmitCatch, ticketStop,
  ticketStopCatch, ticketToolCall, ticketToolCallCatch,
} from './send/ticket'
import { prdToolCall, prdToolCallCatch } from './send/prd-check'
import { doorPreToolUse, doorPreToolUseCatch, doorPromptSubmit, doorPromptSubmitCatch, doorToolCall, doorToolCallCatch } from './send/door'
import { ticketRx } from './send/tools'

// The send door: the ticket guard (send/ticket.ts: field asks, read live first, one yes a session,
// the create, title, owner-lines, retitle and re-add checks, the no-ticket and deck-sync notes), the PRD checks
// from config templates.prd (send/prd-check.ts), and the door (send/door.ts: write gates, ship.py
// receipts on sends, ticket writes and clipboard copies, the `send` rows of checks.json).
// hooks/register.ts calls the hooks below last in its chains.
//
// Here too: the session's ticket-tool yes, which the permission decider (decide.ts) reads, and the
// call key it shares with the PreToolUse ask record.

type $ = Pick<EngineInterface, 'env' | 'fs' | 'session'>

// Engine fields, not the tool's input.
const RESERVED = new Set(['tool', 'tool_use_id', 'agentId', 'requestMeta', 'consent'])

/** The same call seen at PreToolUse (where an ask is made), at tool.call (where it ran) and at a
 *  permission dialog: the tool and its input with keys sorted, engine fields left out. */
export const askKey = (call: Record<string, unknown>): string => {
  const input: Record<string, unknown> = {}
  for (const k of Object.keys(call).sort()) if (!RESERVED.has(k)) input[k] = call[k]
  return `${String(call.tool)} ${JSON.stringify(input)}`
}

/** The ticket tool's connector prefix (config ticketTool.connectorPrefix). */
export const ticketPrefix = (): string => {
  const p = section(config(), 'ticketTool').connectorPrefix
  return typeof p === 'string' && p && !p.includes('<') ? p : ''
}
export const isTicketTool = (tool: string): boolean => ticketPrefix() !== '' && tool.toLowerCase().startsWith(ticketPrefix().toLowerCase())

// One yes per session for the ticket tool: ~/.claude/state/gate/ticket-yes-<session>.json,
// { yes, asked }. Part 3's ticket checks set `yes`; the decider records each ticket call it kept
// for the owner in `asked`, so the run that follows the owner's approval can count as the yes.
type Yes = { yes: boolean; asked: string[] }
export const MAX_ASKED = 200

async function yesFile($: $): Promise<string> {
  const home = (await $.env.get('HOME')) ?? (await $.env.get('USERPROFILE'))
  if (!home) throw new Error('no HOME or USERPROFILE')
  const id = await $.session.id()
  if (!/^[\w.-]+$/.test(id)) throw new Error(`unusable session id ${JSON.stringify(id)}`)
  return `${home.replace(/\\/g, '/')}/.claude/state/gate/ticket-yes-${id}.json`
}
async function load($: $): Promise<Yes> {
  const f = await yesFile($)
  if (!(await $.fs.exists(f))) return { yes: false, asked: [] }
  const v = JSON.parse(await $.fs.read(f)) as Partial<Yes>
  return { yes: v.yes === true, asked: Array.isArray(v.asked) ? v.asked : [] }
}

/** True once the owner said yes to ticket-tool work this session. */
export async function ticketYes($: $): Promise<boolean> {
  try {
    return (await load($)).yes
  } catch {
    return false
  }
}

/** The decider kept a ticket-tool call for the owner: record it as asked. */
export async function noteTicketKept($: $, call: Record<string, unknown>): Promise<void> {
  if (!isTicketTool(String(call.tool))) return
  const v = await load($)
  if (v.yes) return
  await $.fs.write(await yesFile($), JSON.stringify({ ...v, asked: [...v.asked, askKey(call)].slice(-MAX_ASKED) }))
}

// The send door's hooks (part 3): the ticket guard and PRD checks (send/ticket.ts,
// send/prd-check.ts), then the door itself (send/door.ts). hooks/register.ts calls them last in
// its chains.
type Next<T> = (e: T) => unknown
export function sendPreToolUse<T>($: EngineInterface, e: T, next: Next<T>) {
  // The door first: its denies (receipts, the block rows) hold whatever the ticket guard asks, and
  // the guard's ask joins the door's.
  return chain(e, next, [
    { run: (x, n) => doorPreToolUse($, x, n), onError: (x, n) => doorPreToolUseCatch($, x, n) },
    { run: (x, n) => ticketPreToolUse($, x, n), onError: (x, n) => ticketPreToolUseCatch($, x, n) },
  ])
}
export function sendToolCall<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [
    { run: (x, n) => ticketToolCall($, x, n), onError: (x, n) => ticketToolCallCatch($, x, n) },
    { run: (x, n) => prdToolCall($, x, n), onError: (x, n) => prdToolCallCatch($, x, n) },
    { run: (x, n) => doorToolCall($, x, n), onError: (x, n) => doorToolCallCatch($, x, n) },
  ])
}
/** A tool.call the send door must fail closed on when the chain as a whole breaks. */
export const sendFailsClosed = (tool: string): boolean => ticketRx().save.test(tool)
export function sendToolCallCatch<T>($: EngineInterface, e: T, next: Next<T> & { called?: boolean; error?: unknown }) {
  if (next.called || !sendFailsClosed(String((e as { tool?: unknown }).tool))) return next(e)
  return ticketToolCallCatch($, e as never, next as never)
}
export function sendPromptSubmit<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [
    { run: (x, n) => ticketPromptSubmit($, x, n), onError: (x, n) => ticketPromptSubmitCatch($, x, n) },
    { run: (x, n) => doorPromptSubmit($, x, n), onError: (x, n) => doorPromptSubmitCatch($, x, n) },
  ])
}
export function sendPostToolUse<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [{ run: (x, n) => ticketPostToolUse($, x, n), onError: (x, n) => ticketPostToolUseCatch($, x, n) }])
}
export function sendStop<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [{ run: (x, n) => ticketStop($, x, n), onError: (x, n) => ticketStopCatch($, x, n) }])
}
