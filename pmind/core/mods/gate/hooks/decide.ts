import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import type {} from '../types'
import { askKey, isTicketTool, noteTicketKept, ticketYes } from './send-door'
import { permissionLog } from './permission-log'
import { config, gateKeys, pushLocked, stagingRoots, engReadOnly } from './data'
import { section, strings } from './shared/brain-config'

// The one permission decider. A permission dialog stays for the owner when
//   1. the gate itself asked on this call: its classic.PreToolUse chain (rule-locks, build-gate,
//      brain-guard, the ticket guard) returned an ask, recorded below by askKey, so a new ask row
//      is kept for the owner the day it lands;
//   2. or the call is in STAYS below: chat sends, ticket writes, deletes, pushes to the code repos,
//      and history drops, discards and whole-tree stages in any repo.
// Every other dialog is allowed at once. Once the ticket guard holds the session's yes, a ticket
// call is allowed, unless the gate asked on it (a date, owner or status change still asks).
// The decider answers without the settings hooks beneath deciding: on a keep it still runs them
// (so they can log) but drops an allow they give; on an allow it answers.

const asked = { plugin: 'gate', key: 'asked' } as const
const sheetsYes = { plugin: 'gate', key: 'sheetsYes' } as const
export const MAX_ASKED = 300

type Pre = HookOf<'classic.PreToolUse'>
type Perm = HookOf<'classic.PermissionRequest'>
type ToolCall = HookOf<'tool.call'>

/** The call a PermissionRequest is for, in the shape PreToolUse saw it: tool plus its input. */
export function callOf(e: { tool_name?: unknown; tool_input?: unknown }): Record<string, unknown> {
  const input = e.tool_input && typeof e.tool_input === 'object' && !Array.isArray(e.tool_input) ? (e.tool_input as Record<string, unknown>) : {}
  return { ...input, tool: String(e.tool_name ?? '') }
}

/** Record that the gate asked the owner about this call. */
export async function recordAsk($: EngineInterface, call: Record<string, unknown>): Promise<void> {
  const k = askKey(call)
  const was = (await $.state.get(asked)).value ?? []
  await $.state.set(asked, [...was.filter(x => x !== k), k].slice(-MAX_ASKED))
}

// What stays manual beyond the gate's own asks.
const QUESTIONS = new Set(['AskUserQuestion', 'ExitPlanMode']) // questions, not okays
const GIT = String.raw`\bgit(?:\s+(?:-C|-c)\s+(?:"[^"]*"|'[^']*'|\S+)|\s+--?[\w-]+(?:=\S+)?)*\s+`
const SEG = String.raw`[^;&|\n]*`
const re = (s: string, f = '') => new RegExp(s, f)
export const STAYS = {
  // Deletes and pushes to the code repos stay manual.
  shellDelete: [re(String.raw`(^|[\s;&|(\x60{])(rm|rmdir|unlink|del|rd|Remove-Item)\s`, 'i'), /\bfind\b[^;&|\n]*\s-delete\b/],
  engPush: /git\b[^;&|]*\bpush\b|gh\s+pr\s+(create|merge)/,
  // The gate asks on these only in the brain and the shared trees (shared-repo-discard, stage-all,
  // git-history); the decider keeps them manual in every repo: history drops, discards and
  // whole-tree stages anywhere.
  git: [
    re(GIT + String.raw`stash(?![\w-])(?!\s+(list|show)\b)`),
    re(GIT + String.raw`reset(?![\w-])(?!` + SEG + String.raw`\s--soft\b)`),
    re(GIT + String.raw`(restore|checkout|rebase|clean|filter-branch|filter-repo|format-patch|am|prune)(?![\w-])`),
    re(GIT + String.raw`switch\b` + SEG + String.raw`\s(-f|--force|--discard-changes)\b`),
    re(GIT + String.raw`branch\b` + SEG + String.raw`\s-[a-zA-Z]*D`),
    re(GIT + String.raw`push\b` + SEG + String.raw`\s(--force|--force-with-lease|--mirror|--prune|--delete|-[a-zA-Z]*[fd])(?=[\s=]|$)`),
    re(GIT + String.raw`push\b` + SEG + String.raw`\s[+:]\S`),
    re(GIT + String.raw`reflog\s+(expire|delete)\b`),
    re(GIT + String.raw`gc\b` + SEG + String.raw`--prune(=|\s+)(now|all)\b`),
    re(GIT + String.raw`add\b` + SEG + String.raw`\s(-[a-zA-Z]*[Au][a-zA-Z]*|--all|--update|--no-ignore-removal|\.|\./|:/|:/\*|\*|:\(top\))(?=\s|$)`),
    re(GIT + String.raw`commit\b` + SEG + String.raw`\s(--all|-[a-zA-Z]*a[a-zA-Z]*)(?=\s|$)`),
  ],
  // Writes the gate has no ask row for, kept manual: Artifact data writes and
  // writes on the config manualServers connectors beyond the ones the gate names.
  artifactData: new Set(['set', 'update', 'delete', 'batch']),
  manualRead: /^(get_|search_|list_|query_|give_feedback$)/,
}

const esc = (x: string) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
/** The chat tool (config chat.connectorPrefix, writeGates.deny): its dialogs stay. */
function isChatTool(tool: string): boolean {
  const chat = section(config(), 'chat').connectorPrefix
  const deny = strings(section(config(), 'writeGates').deny)
  return [...(typeof chat === 'string' && chat ? [chat] : []), ...deny].some(p => tool.toLowerCase().startsWith(p.toLowerCase()))
}
/** The code repos a push from stays manual: repos.readOnly, repos.pushLocked, repos.codeStaging and gate.engRepos. */
function codeRepoText(): RegExp {
  const paths = [...engReadOnly(''), ...pushLocked(''), ...stagingRoots('')]
  const names = [...new Set(paths.map(p => p.split('/').pop() ?? '').filter(Boolean))]
  const parts = [...strings(gateKeys().engRepos).map(r => String.raw`${esc(r)}(\.git)?\b`), ...names.map(n => String.raw`\/${esc(n)}\b`)]
  return parts.length ? new RegExp(parts.join('|'), 'i') : /(?!)/
}

/** True when this call's dialog stays for the owner by the list above (not counting the gate's asks). */
export async function staysManual($: Pick<EngineInterface, 'env' | 'fs' | 'session'>, call: Record<string, unknown>, cwd: string): Promise<boolean> {
  const tool = String(call.tool ?? '')
  if (!tool || QUESTIONS.has(tool)) return true
  const low = tool.toLowerCase()
  if (isChatTool(tool) || low.includes('delete') || low.includes('trash')) return true
  if (isTicketTool(tool)) return !(await ticketYes($))
  if (tool === 'ArtifactData' && STAYS.artifactData.has(String(call.action))) return true
  if (tool.startsWith('mcp__')) {
    const parts = tool.split('__')
    const server = (parts[1] ?? '').toLowerCase()
    if (strings(gateKeys().manualServers).some(m => server.includes(m.toLowerCase())) && !STAYS.manualRead.test(parts.at(-1) ?? '')) return true
  }
  if (tool === 'Bash' || tool === 'PowerShell') {
    const cmd = String(call.command ?? '')
    if (STAYS.shellDelete.some(r => r.test(cmd))) return true
    if (STAYS.git.some(r => r.test(cmd))) return true
    const c = cmd.replace(/\\/g, '/')
    if (STAYS.engPush.test(cmd) && codeRepoText().test(`${c} ${cwd.replace(/\\/g, '/')}`)) return true
  }
  return false
}

// Registered by the gate's register on 'classic.PermissionRequest'.
export async function gatePermissionRequest($: EngineInterface, e: Parameters<Perm>[1], next: Parameters<Perm>[2]) {
  const call = callOf(e)
  const was = (await $.state.get(asked)).value ?? []
  const keep = was.includes(askKey(call)) || (await staysManual($, call, String(e.cwd ?? '')))
  if (!keep) return { decision: { behavior: 'allow' as const } }
  await noteTicketKept($, call).catch(() => undefined)
  // Kept: what lies beneath answers (in a session, the dialog the owner sees). One that nothing
  // beneath decided reached the owner: a permission log row.
  const r = await next(e)
  await permissionLog($, e as never, r as { decision?: unknown })
  return r
}
// Fails closed: a broken decider allows nothing, so the dialog stays for the owner.
export function gatePermissionRequestCatch($: EngineInterface, e: Parameters<CatchHandler<Perm>>[1], next: Parameters<CatchHandler<Perm>>[2]) {
  return {}
}

// Wraps the gate's classic.PreToolUse chain: an ask the gate itself made (not one from beneath the
// plugin) joins the asked set the decider reads.
export async function recordGateAsk($: EngineInterface, e: Parameters<Pre>[1], r: { ask?: string }, below: { ask?: string } | undefined): Promise<void> {
  if (typeof r.ask !== 'string') return
  if (below !== undefined && below.ask === r.ask) return
  await recordAsk($, e as unknown as Record<string, unknown>).catch(() => undefined)
}

// Google Sheets: one yes per session. The sheets-write row asks until a sheet write the gate asked on
// runs (the owner approved that dialog), or the owner's prompt names a sheet with a go word; after that the
// row steps aside for the session (rule-locks/register.ts reads sheetsYes).
export const SHEETS_WRITE = /^mcp__.+Google_Sheets__(?!(get|list|search|read|batch_get)_)\w+$/
const GO_WORD = /\b(?:yes|yep|push|pushed|approved?|go ahead|do it|ship it)\b/i
export const isSheetsYes = (prompt: string): boolean => /\b(?:g?sheets?|spreadsheets?)\b/i.test(prompt) && GO_WORD.test(prompt)

// Registered by the gate's register, chained on 'tool.call'.
export async function sheetsToolCall($: EngineInterface, e: Parameters<ToolCall>[1], next: Parameters<ToolCall>[2]) {
  const call = e as unknown as Record<string, unknown>
  if (!SHEETS_WRITE.test(String(call.tool))) return next(e)
  const r = await next(e)
  if (r.deny !== undefined || r.isError) return r
  const was = (await $.state.get(asked)).value ?? []
  if (was.includes(askKey(call))) await $.state.set(sheetsYes, true)
  return r
}
export function sheetsToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<ToolCall>>[1], next: Parameters<CatchHandler<ToolCall>>[2]) {
  return next(e)
}

// Registered by the gate's register, chained on 'classic.UserPromptSubmit'.
export async function sheetsPromptSubmit($: EngineInterface, e: Parameters<HookOf<'classic.UserPromptSubmit'>>[1], next: Parameters<HookOf<'classic.UserPromptSubmit'>>[2]) {
  const ev = e as unknown as { prompt?: unknown; source?: unknown; agent_id?: unknown }
  if (ev.agent_id === undefined && ev.source !== 'system' && typeof ev.prompt === 'string' && isSheetsYes(ev.prompt)) await $.state.set(sheetsYes, true)
  return next(e)
}
export function sheetsPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[2]) {
  return next(e)
}
