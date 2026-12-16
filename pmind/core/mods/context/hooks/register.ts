import type { EngineInterface, Register } from 'claude-code'
import { checkRule, hintIfMissing, loadConfig, norm, relToBrain, section, type Loaded } from './shared/brain-config'
import { fire, type FireAnswer } from './shared/fires'
import { isCorrection, isOwnerPrompt } from './shared/correction'
import { chain } from './shared/combine'
import { isMultiPartWork } from './multi-part'
import { bodyOf, folderNote, forget, globBase, loadRules, loopOf, matches, note, reserve, rulesRootsOf, touchedPath, type Rule } from './loader'
import { DEFAULT_TYPE, enqueue, dequeue, foldersNamed, rulesIn, take, type Queued } from './agents'
import { FAN_OUT_TOOLS, countCall, hasPending, launched, resetSolo, settings, takePending } from './solo'
import { gatePickerContext } from './gates'
import { publishPreToolUse } from './publish'
import {
  AGENT_LINES_FRAME,
  CHECK,
  midTaskAsk,
  MOD,
  changedUnderMe,
  correctionCheck,
  fanOutGate,
  replyExamplesContext,
} from './texts'

// The context mod: what the model reads, never what it may do. Denies are the gate's.
//   tool.call            the loader (loader.ts), solo-watch (solo.ts), the rules folders an Agent
//                        brief names (agents.ts), the changed-under-me note
//   classic.SubagentStart  agent lines and the named folders
//   classic.UserPromptSubmit  fan-out gate on a multi-part ask, correction check, mid-task note,
//                        the gate picker, reply examples
//   classic.PreToolUse   the publish check (publish.ts): asks on a first publish or a sharing change
//   classic.SessionStart the gate picker (gates.ts). The brain pull, top recurring rules and the
//                        brain's commits are core/scripts/startup.py's, the brain's SessionStart hook
// Never blocks, except solo-watch's one deny at twice the threshold when fanOut.block is on, and
// the publish check's ask (or deny, when its checks.json row says block).
// Every value comes from brain.config.json; every note logs one fire naming checks.<id>.rule.

export { CHECK, MOD }

type Any$ = EngineInterface

/** The session-wide notes act in a session inside the brain, or one started in the home folder. */
export function acts(l: Pick<Loaded, 'inScope' | 'cwd' | 'home'>): boolean {
  if (l.inScope) return true
  const c = (l.cwd ?? '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
  const h = (l.home ?? '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
  return c !== '' && c === h
}

function log($: Any$, l: Loaded, check: string, answer: FireAnswer, detail?: string): Promise<boolean> {
  return fire($, { mod: MOD, check, answer, rule: checkRule(l.config as Record<string, unknown>, check), ...(detail ? { detail } : {}) })
}

const cfg = (l: Loaded) => l.config as Record<string, unknown>

/** A prompt note the owner turned off: config checks.<id>.off is true. */
export const checkOff = (config: Record<string, unknown>, id: string): boolean => section(section(config, 'checks'), id).off === true

const stringAt = (config: Record<string, unknown>, key: string): string | undefined => {
  const v = config[key]
  return typeof v === 'string' && v.trim() !== '' ? v.trim().replace(/\\/g, '/').replace(/^\.\//, '') : undefined
}

async function readBrainFile($: Any$, l: Loaded, rel: string | undefined): Promise<string | undefined> {
  if (!rel) return undefined
  try {
    return String(await $.fs.read(`${l.brainRoot}/${rel}`))
  } catch {
    return undefined
  }
}

function rulesOf($: Any$, l: Loaded): Promise<Rule[]> {
  return loadRules($, l.brainRoot, rulesRootsOf(cfg(l)))
}

// Claude Code loads .claude/rules/ by itself in a session whose folder is the brain root, so the
// loader leaves that root out there. In the home folder, a brain subfolder or any other folder
// nothing else loads it, so the loader keeps it.
export const NATIVE_ROOT = '.claude/rules'
const folderOf = (p: string | null | undefined) => (p ?? '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
export const nativeLoads = (l: Pick<Loaded, 'cwd' | 'brainRoot'>): boolean => folderOf(l.cwd) !== '' && folderOf(l.cwd) === folderOf(l.brainRoot)

// ---------------------------------------------------------------------------
// tool.call links

const CHANGED = /modified since (?:it was )?(?:last )?read|(?:has been|was) (?:modified|changed) since|changed since (?:it was |you )?(?:last )?read/i
const WRITES: ReadonlySet<string> = new Set(['Edit', 'Write', 'MultiEdit'])
const changedRef = { plugin: 'context', key: 'changedNoted' } as const

/** The brain-relative path a call touches, or undefined. */
function relOf(call: Record<string, unknown>, l: Loaded): string | undefined {
  let p = touchedPath(call)
  if (p === undefined && call.tool === 'Glob') p = globBase(call.pattern)
  if (p === undefined) return undefined
  return relToBrain(norm(p, l.cwd, l.home, l.win), l.brainRoot)
}

async function loaderAdds($: Any$, l: Loaded, call: Record<string, unknown>, rel: string): Promise<string[]> {
  const dirTool = call.tool === 'Grep' || call.tool === 'Glob'
  const skipNative = nativeLoads(l)
  const hit = (await rulesOf($, l)).filter(r => !(skipNative && r.root === NATIVE_ROOT) && (matches(r, rel) || (dirTool && matches(r, `${rel}/x.md`))))
  if (!hit.length) return []
  const fresh = await reserve($, loopOf(call.agentId), hit)
  for (const r of fresh) await log($, l, CHECK.loader, 'allow', r.path)
  return fresh.map(r => note(r, rel, l.brainRoot))
}

async function changedAdds($: Any$, l: Loaded | undefined, call: Record<string, unknown>, r: { isError?: boolean; text?: string }): Promise<string[]> {
  if (!WRITES.has(String(call.tool)) || r.isError !== true || !CHANGED.test(String(r.text ?? ''))) return []
  const path = typeof call.file_path === 'string' ? call.file_path : 'the file'
  const key = `${loopOf(call.agentId)}:${path}`
  const held = await $.state.get(changedRef)
  const seen = held.value ?? []
  if (seen.includes(key)) return []
  if (!(await $.state.set(changedRef, [...seen, key], { ifVersion: held.version })).isSet) return []
  if (l) await log($, l, CHECK.changedUnderMe, 'warn', path)
  return [changedUnderMe(path, l ? checkRule(cfg(l), CHECK.changedUnderMe) : undefined)]
}

const withContext = <R extends { context?: readonly string[]; deny?: unknown }>(r: R, add: readonly string[]): R =>
  add.length === 0 || r.deny !== undefined ? r : ({ ...r, context: [...(r.context ?? []), ...add] } as R)

export async function contextToolCall($: Any$, e: any, next: any) {
  const call = e as Record<string, unknown>
  const tool = String(call.tool)
  const main = call.agentId === undefined
  const l = await loadConfig($)

  // An Agent brief that names a rules folder: queued before the call, since the subagent starts
  // inside it. A launch that ran starts solo-watch's count over.
  if (FAN_OUT_TOOLS.has(tool)) {
    let q: Queued | undefined
    if (l && acts(l) && tool === 'Agent' && typeof call.prompt === 'string') {
      try {
        const folders = foldersNamed(call.prompt, await rulesOf($, l))
        if (folders.length) await enqueue($, (q = { type: typeof call.subagent_type === 'string' && call.subagent_type ? call.subagent_type : DEFAULT_TYPE, folders }))
      } catch {
        q = undefined
      }
    }
    const r = await next(e)
    const ran = r.deny === undefined && r.isError !== true
    if (!ran && q) await dequeue($, q).catch(() => undefined)
    if (ran && main) launched()
    return r
  }

  // Solo-watch counts main-thread calls in sessions it acts in.
  if (main && l && acts(l)) {
    const step = countCall($, settings(cfg(l)))
    if (step.kind === 'deny') {
      await log($, l, CHECK.soloWatch, 'block', tool)
      return { deny: step.text }
    }
    if (step.kind === 'nudge') await log($, l, CHECK.soloWatch, 'warn', tool)
  }

  const r = await next(e)
  const add: string[] = []
  try {
    if (l && r.deny === undefined && r.isError !== true) {
      const rel = relOf(call, l)
      if (rel !== undefined) add.push(...(await loaderAdds($, l, call, rel)))
    }
  } catch {
    // the loader never blocks: a failed read adds nothing
  }
  try {
    add.push(...(await changedAdds($, l, call, r)))
  } catch {
    // nothing added
  }
  if (main && r.deny === undefined && hasPending()) add.push(takePending()!)
  return withContext(r, add)
}

// ---------------------------------------------------------------------------
// Prompts, session start, subagent start

async function agentsRunning($: Any$): Promise<boolean> {
  try {
    return (await $.agent.list()).some(a => a.status === 'running')
  } catch {
    return false
  }
}

/** The gate picker: the next unanswered gate's question, main thread only. Never throws. */
async function addGate($: Any$, l: Loaded, add: string[]): Promise<void> {
  const g = await gatePickerContext($, l.brainRoot, l.win)
  if (!g) return
  add.push(g.text)
  await log($, l, CHECK.gatePicker, 'warn', g.id)
}

export async function promptSubmit($: Any$, e: any, next: any) {
  const r = await next(e)
  if (!isOwnerPrompt(e)) return r
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const c = cfg(l)
  const add: string[] = []
  if (!checkOff(c, CHECK.fanOut) && isMultiPartWork(e.prompt ?? '')) {
    const limit = section(c, 'fanOut').limit
    add.push(fanOutGate(checkRule(c, CHECK.fanOut), typeof limit === 'string' ? limit : undefined))
    await log($, l, CHECK.fanOut, 'warn')
  }
  if (!checkOff(c, CHECK.correction) && isCorrection(e.prompt)) {
    add.push(correctionCheck(stringAt(c, 'rulesIndex')))
    await log($, l, CHECK.correction, 'warn')
  }
  if (!checkOff(c, CHECK.midTask) && (await agentsRunning($))) {
    add.push(midTaskAsk(section(c, 'autonomy').newIdea))
    await log($, l, CHECK.midTask, 'warn')
  }
  await addGate($, l, add)
  const examples = await readBrainFile($, l, stringAt(c, 'replyExamples'))
  const ex = examples === undefined ? undefined : replyExamplesContext(bodyOf(examples))
  if (ex !== undefined) {
    add.push(ex)
    await log($, l, CHECK.replyExamples, 'allow')
  }
  return add.length === 0 ? r : { ...r, additionalContext: [...(r.additionalContext ?? []), ...add] }
}

export async function soloPromptSubmit(_$: Any$, e: any, next: any) {
  resetSolo()
  return next(e)
}

export async function sessionStart($: Any$, e: any, next: any) {
  const r = await next(e)
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const add: string[] = []
  // The gate picker is the main thread's: a subagent never gets it.
  if (e?.agent_id === undefined) await addGate($, l, add)
  return add.length === 0 ? r : { ...r, additionalContext: [...(r.additionalContext ?? []), ...add] }
}

export async function subagentStart($: Any$, e: any, next: any) {
  const r = await next(e)
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const loop = loopOf(e.agent_id)
  const add: string[] = []
  const linesPath = stringAt(cfg(l), 'agentLines')
  const lines = await readBrainFile($, l, linesPath)
  if (linesPath && lines !== undefined && bodyOf(lines) !== '' && (await reserve($, loop, [{ path: linesPath }])).length) {
    add.push(`${AGENT_LINES_FRAME}\n\n${bodyOf(lines)}`)
    await log($, l, CHECK.agentLines, 'allow')
  }
  const q = await take($, typeof e.agent_type === 'string' && e.agent_type ? e.agent_type : DEFAULT_TYPE)
  if (q) {
    const rules = await rulesOf($, l)
    for (const folder of q.folders) {
      for (const rule of await reserve($, loop, rulesIn(rules, folder))) {
        add.push(folderNote(rule, folder, l.brainRoot))
        await log($, l, CHECK.agentFolder, 'allow', rule.path)
      }
    }
  }
  return add.length === 0 ? r : { ...r, additionalContext: [...(r.additionalContext ?? []), ...add] }
}

// ---------------------------------------------------------------------------

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await hintIfMissing($, MOD)
    return started
  }).catch(($, e, next) => next(e))

  // A /clear drops every loop's rules from context; a compaction drops that loop's.
  on('session.end', async ($, e, next) => {
    const r = await next(e)
    if (e.reason === 'clear') await forget($)
    return r
  }).catch(($, e, next) => next(e))

  on('session.compact', async ($, e, next) => {
    const r = await next(e)
    if (e.trigger !== 'precompute' && !('skip' in r)) await forget($, loopOf(e.agentId))
    return r
  }).catch(($, e, next) => next(e))

  on('turn.start', ($, e, next) => {
    if (e.agentId === undefined) resetSolo()
    return next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', ($, e, next) => contextToolCall($, e, next)).catch(($, e, next) => next(e))

  on('classic.UserPromptSubmit', ($, e, next) =>
    chain(e, next, [
      { run: (x, n) => promptSubmit($, x, n), onError: (x, n) => n(x) },
      { run: (x, n) => soloPromptSubmit($, x, n), onError: (x, n) => n(x) },
    ]),
  ).catch(($, e, next) => next(e))

  on('classic.SessionStart', ($, e, next) => sessionStart($, e, next)).catch(($, e, next) => next(e))

  // The publish check (publish.ts): a first publish or a sharing change asks, per the
  // checks.json row artifact-publish. A failed check leaves the call to the permission settings.
  on('classic.PreToolUse', ($, e, next) => publishPreToolUse($, e, next)).catch(($, e, next) => next(e))

  on('classic.SubagentStart', ($, e, next) => subagentStart($, e, next)).catch(($, e, next) => next(e))
}
