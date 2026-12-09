import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { AutoTitlePending } from '../types'
import { checkRule, int, loadOrHint, section, type BrainConfig } from './shared/brain-config'
import { fire, type FireAnswer } from './shared/fires'
import { titleRules } from './title-rules'

// Replaces the settings hook UserPromptSubmit -> .claude/hooks/auto-title.sh.
//
// brain.config.json:
//   titles.rulesFile     the title rules file, relative to brainRoot; its "Session title rules"
//                        section (or the whole file) goes to Haiku. No config or no file: no rules.
//   titles.examplesKept  how many example lines of that section go to Haiku, newest (last) first
//                        kept; unset: all
//   checks.<id>.rule     the rule each check names in its fire: harness-title, hand-title, retitle
//
// The only title API the engine has is the `sessionTitle` field of a
// UserPromptSubmit (or SessionStart) result, read when that hook returns. So
// the turn is never held for the model:
//   1. first real prompt of an untitled session: title it at once with the
//      prompt's first three words, and start Haiku on a timer, off the turn;
//   2. Haiku's title is kept in $.state;
//   3. the next prompt, if the session still carries the last title we set
//      (nobody renamed it), swaps it for Haiku's title;
//   4. every 5 real prompts, Haiku is asked again, off the turn, on the last 5
//      prompts and the current title; the next prompt applies its answer if it
//      differs.
//   5. a title we did not set (a rename by the owner or by Claude, or a session that
//      already had a title) is never changed again.
//   6. a Haiku answer made of harness words ("Subagent Handback") is dropped.

const MODEL = 'claude-haiku-5-5'
const TIMEOUT_MS = 15_000
const MAX_TITLE = 60
export const MOD = 'auto-title'
const EVERY = 5
const KEPT_CHARS = 1000
const STALE_MS = 60_000

const pending = atom({ plugin: 'auto-title', key: 'pending' } as const, null)

/** Prompt sources that a person wrote; the rest are machine-made turns. */
const REAL_SOURCES = new Set([undefined, 'user', 'sdk'])

export const firstWords = (prompt: string): string =>
  prompt.split(/\s+/).filter(Boolean).slice(0, 3).join(' ')

/**
 * Line starts that mark text the harness wrote, not the owner: subagent hand-backs,
 * task notifications, system reminders, local-command records. The classic
 * payload's `source` should say `system` for these, but it may be missing
 * while that field rolls out, so the text is checked too.
 */
const MACHINE_MARKERS = [
  'Another Claude session sent a message:',
  '<agent-message',
  '[Subagent hand-back]',
  '<task-notification',
  '[SYSTEM NOTIFICATION',
  '<system-reminder',
  '<local-command-caveat',
  '<local-command-stdout',
  '<local-command-stderr',
  '<command-name',
  '<command-message',
  '<command-args',
]

const isMachineLine = (line: string): boolean => {
  const t = line.trimStart()
  return MACHINE_MARKERS.some(m => t.startsWith(m))
}

/**
 * The owner's own words in a prompt. Leading `<system-reminder>` blocks are dropped,
 * then everything from the first line that starts with a machine marker, so an
 * appended hand-back or reminder is cut and the text before it kept. A prompt
 * that opens with any other machine marker gives ''. A marker mid-line is the owner's
 * text and stays.
 */
export const ownWords = (prompt: string): string => {
  let text = prompt.trim()
  for (;;) {
    const m = /^<system-reminder>[\s\S]*?<\/system-reminder>/.exec(text)
    if (m === null) break
    text = text.slice(m[0].length).trim()
  }
  const lines = text.split('\n')
  const cut = lines.findIndex(isMachineLine)
  return (cut === -1 ? lines : lines.slice(0, cut)).join('\n').trim()
}

/** True for a prompt that never names a session: machine-made, empty, a slash command, a bare "load". */
export const isSkipped = (prompt: string): boolean => {
  const own = ownWords(prompt)
  if (own === '' || own.startsWith('/')) return true
  return own.toLowerCase().replace(/[\s\p{P}\p{S}]/gu, '') === 'load'
}

/**
 * Harness and tool words that never make a title (the title rules file). A title holding one of these phrases, or made only of harness words, is
 * rejected.
 */
const HARNESS_PHRASES = [
  'subagent handback', 'subagent hand back', 'handback', 'task notification', 'tool result', 'tool use', 'tool call',
  'agent message', 'system reminder', 'system notification', 'local command', 'command message',
]
const HARNESS_WORDS = new Set([
  'subagent', 'subagents', 'agent', 'agents', 'hand', 'back', 'handback', 'handbacks', 'task', 'tasks',
  'notification', 'notifications', 'tool', 'tools', 'result', 'results', 'message', 'messages',
  'system', 'reminder', 'reminders', 'report', 'final', 'session', 'sent',
])

export const isHarnessTitle = (title: string): boolean => {
  const words = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim().split(' ').filter(Boolean)
  if (words.length === 0) return true
  const spaced = ` ${words.join(' ')} `
  // A phrase as spaced words, or run together as one word ("TaskNotification").
  if (HARNESS_PHRASES.some(p => spaced.includes(` ${p} `) || words.includes(p.replaceAll(' ', '')))) return true
  return words.every(w => HARNESS_WORDS.has(w))
}

/** The model's reply cut the way the shell hook cut it: first line, no quotes, 60 chars. */
export const cleanTitle = (text: string): string =>
  (text.trim().split('\n')[0] ?? '').replaceAll('"', '').slice(0, MAX_TITLE).trim()

/** The config, read fresh; undefined when there is none. Never throws. */
const readConfig = async ($: EngineInterface): Promise<{ config: BrainConfig; brainRoot: string } | undefined> => {
  try {
    const l = await loadOrHint($, MOD)
    return l.config === undefined ? undefined : { config: l.config, brainRoot: l.brainRoot }
  } catch {
    return undefined
  }
}

/** The rules text from config `titles.rulesFile`, cut by `titleRules`; '' when there is none. */
const readRules = async ($: EngineInterface): Promise<string> => {
  const l = await readConfig($)
  if (l === undefined) return ''
  const titles = section(l.config, 'titles')
  const file = typeof titles.rulesFile === 'string' ? titles.rulesFile.trim().replace(/\\/g, '/') : ''
  if (file === '') return ''
  const path = /^([A-Za-z]:)?\//.test(file) ? file : `${l.brainRoot}/${file.replace(/^\.\//, '')}`
  const kept = int(titles, 'examplesKept', 0)
  try {
    return titleRules(String(await $.fs.read(path)), kept > 0 ? kept : undefined)
  } catch {
    return ''
  }
}

/** One fire line for a title check, its rule from config `checks.<check>.rule`. Never throws. */
const logFire = async ($: EngineInterface, check: string, answer: FireAnswer): Promise<void> => {
  try {
    const l = await readConfig($)
    await fire($, { mod: MOD, check, answer, rule: checkRule(l?.config, check) })
  } catch {
    // a log is never worth an error
  }
}

const firstAsk = (prompt: string): string =>
  `Write a title for a work session that starts with the message below.`
  + ` Follow these rules and examples exactly. Output only the title, no quotes or punctuation.

{RULES}

Message:
${prompt.slice(0, 2000)}`

const NO_HARNESS = ' Never use harness or tool words such as subagent handback, task notification, tool result or agent message,'
  + ' even if they appear in the messages: name the subject the messages are about.'

const retitleAsk = (current: string, recent: string[]): string =>
  `A work session is titled "${current}". Below are its last ${recent.length} messages.`
  + ` Keep the current title if it still names the overall work of the session.`
  + ` Write a new title only when the overall work changed, for example from research to a prototype.`
  + ` A new question inside the same work keeps the title.`
  + NO_HARNESS
  + ` Follow these rules and examples exactly. Output only the title, no quotes or punctuation.

{RULES}

Messages:
${recent.map((m, i) => `${i + 1}. ${m}`).join('\n')}`

/** For a hand title made of harness words: a fresh title from the recent prompts only, since that title says nothing. */
const contextAsk = (recent: string[]): string =>
  `Write a title for a work session from its last ${recent.length} messages below: the overall work they are about.`
  + NO_HARNESS
  + ` Follow these rules and examples exactly. Output only the title, no quotes or punctuation.

{RULES}

Messages:
${recent.map((m, i) => `${i + 1}. ${m}`).join('\n')}`

const askModel = async ($: EngineInterface, ask: string): Promise<string | undefined> => {
  const rules = await readRules($)
  const r = await $.model.complete({
    model: MODEL,
    timeoutMs: TIMEOUT_MS,
    maxTokens: 30,
    prompt: ask.replace('{RULES}', () => rules),
  })
  if (!r.isAnswered) return undefined
  const title = cleanTitle(r.text)
  if (title === '') return undefined
  if (isHarnessTitle(title)) {
    await logFire($, 'harness-title', 'block')
    return undefined
  }
  return title
}

/** Ask Haiku off the turn; its answer (or `base` on failure) waits in $.state for the next prompt. */
const startHaiku = ($: EngineInterface, sessionId: string, round: number, base: string, ask: string): void => {
  $.clock.after(0, () => {
    void (async () => {
      let title = base
      try {
        title = (await askModel($, ask)) ?? base
      } catch {
        // a refused request: keep the title we have
      }
      // A rename since the ask started a new round: this answer is stale.
      await update($, pending, p => (p?.sessionId === sessionId && (p.round ?? 0) === round ? { ...p, title, asking: false } : p))
    })()
  })
}

export const register: Register = on => {
  on('classic.UserPromptSubmit', async ($, e, next) => {
    const res = await next(e)
    if (res.block !== undefined || res.sessionTitle !== undefined || e.agent_id !== undefined) return res

    const current = (e.session_title ?? '').trim()
    const held = await read($, pending)
    const mine: AutoTitlePending | null = held?.sessionId === e.session_id ? held : null
    const real = REAL_SOURCES.has(e.source) && !isSkipped(e.prompt)
    const own = ownWords(e.prompt)

    // Later prompt: apply Haiku's title, and every 5 real prompts ask again.
    // A title we did not set was set by hand: keep it until the next mark.
    if (mine !== null && current !== '') {
      let state: AutoTitlePending = mine
      let out = res
      if (current !== mine.fallback) {
        state = { ...state, fallback: current, title: undefined, asking: false, hand: true, round: (mine.round ?? 0) + 1 }
      } else if (mine.title !== undefined) {
        if (mine.title !== current) {
          out = { ...res, sessionTitle: mine.title }
          if ((mine.count ?? 1) > 1) await logFire($, 'retitle', 'allow')
        }
        state = { ...state, fallback: mine.title, title: undefined, hand: false }
      }
      if (real) {
        const count = (state.count ?? 1) + 1
        const recent = [...(state.recent ?? []), own.slice(0, KEPT_CHARS)].slice(-EVERY)
        state = { ...state, count, recent }
        // A reload or restart drops the timer that clears `asking`; without
        // this, one lost ask froze the title for the rest of the session.
        const now = await $.clock.now()
        const alive = state.asking === true && now - (state.askedAt ?? 0) < STALE_MS
        // A title set by hand stays for good unless it is harness words.
        const locked = state.hand === true && !isHarnessTitle(state.fallback)
        if (count % EVERY === 0 && locked) await logFire($, 'hand-title', 'allow')
        if (count % EVERY === 0 && !alive && !locked) {
          state = { ...state, asking: true, askedAt: now }
          const ask = isHarnessTitle(state.fallback) ? contextAsk(recent) : retitleAsk(state.fallback, recent)
          startHaiku($, mine.sessionId, state.round ?? 0, state.fallback, ask)
        }
      }
      const saved = state
      await update($, pending, () => saved)
      return out
    }

    if (!real) return res

    // First real prompt of a session titled by hand: keep the title for good
    // (rule 5); the count runs only so a harness-word title is replaced at
    // the 5-prompt mark.
    if (current !== '') {
      const sessionId = e.session_id
      await update($, pending, () => ({
        sessionId, fallback: current, hand: true, count: 1, recent: [own.slice(0, KEPT_CHARS)],
      }))
      return res
    }

    // First real prompt of an untitled session.

    const fallback = firstWords(own)
    const sessionId = e.session_id
    await update($, pending, () => ({
      sessionId, fallback, asking: true, count: 1, recent: [own.slice(0, KEPT_CHARS)],
    }))
    startHaiku($, sessionId, 0, fallback, firstAsk(own))

    return { ...res, sessionTitle: fallback }
  }).catch(($, e, next) => next(e))
}
