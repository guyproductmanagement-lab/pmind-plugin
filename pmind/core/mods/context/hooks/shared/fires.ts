import type { EngineInterface } from 'claude-code'
import { homeOf, windowsOf } from './brain-config'

// The fire log: one JSON line per check that fired, so a monthly report can say which checks
// fire, on which machine, and with what answer. One copy: core/mods/shared/fires.ts, copied into
// each mod by core/scripts/sync_shared.py (it needs ./brain-config.ts, which the sync copies with it).
//
//   await fire($, { mod: 'gate', check: 'git-history', answer: 'block', rule: checkRule(config, 'git-history') })
//
// appends to ~/.claude/mod-fires/<YYYY-MM>.jsonl (the month of the fire, UTC):
//
//   {"date":"2026-11-29T10:00:00.000Z","machine":"<host or platform>","platform":"windows",
//    "mod":"gate","check":"git-history","answer":"block","rule":"<file> § <section>"}
//
// Never throws, and a failed write changes no answer: a hook can await it and go on. Lines from
// one process are written one at a time (parallel subagent hooks), never interleaved. The roll
// after 90 days and the monthly report are runner passes, not this file's.

type $ = Pick<EngineInterface, 'env' | 'fs' | 'clock' | 'session'>

export type FireAnswer = 'block' | 'ask' | 'warn' | 'allow'
export const FIRE_ANSWERS: readonly FireAnswer[] = ['block', 'ask', 'warn', 'allow']

export type Fire = {
  mod: string
  check: string
  answer: FireAnswer
  /** "<rules file> § <section>", from config `checks.<id>.rule`; undefined when it has none. */
  rule?: string
  /** Optional: a short note, such as the tool or the matched word. Cut to 200 characters. */
  detail?: string
}

export type FireLine = Fire & { date: string; machine: string; platform: string; session?: string }

export const FIRES_DIR = '.claude/mod-fires'

/** The log file for a date, under `home`: <home>/.claude/mod-fires/<YYYY-MM>.jsonl (UTC month). */
export const fireFile = (home: string, date: Date): string => `${home}/${FIRES_DIR}/${date.toISOString().slice(0, 7)}.jsonl`

let queue: Promise<unknown> = Promise.resolve()
const serial = <T>(work: () => Promise<T>): Promise<T> => {
  const run = queue.then(work, work)
  queue = run.catch(() => undefined)
  return run
}

async function safe<T>(f: () => Promise<T> | T, fallback: T): Promise<T> {
  try {
    return await f()
  } catch {
    return fallback
  }
}

/** Appends one fire line. Resolves true when the line was written, false otherwise; never throws. */
export function fire($: $, f: Fire): Promise<boolean> {
  return serial(async () => {
    try {
      if (!f || typeof f.mod !== 'string' || typeof f.check !== 'string' || !FIRE_ANSWERS.includes(f.answer)) return false
      const win = await safe(() => windowsOf($), false)
      const home = await safe(() => homeOf($, win), '')
      if (!home) return false
      const now = new Date(await safe(() => $.clock.now(), Date.now()))
      const platform = (await safe(async () => (await $.session.info())?.platform, undefined)) ?? (win ? 'windows' : 'unknown')
      const host = (await safe(() => $.env.get('COMPUTERNAME'), undefined)) || (await safe(() => $.env.get('HOSTNAME'), undefined)) || ''
      const session = await safe(async () => (await $.session.id()) ?? undefined, undefined)
      const line: FireLine = {
        date: now.toISOString(),
        machine: host.trim() || String(platform),
        platform: String(platform),
        mod: f.mod,
        check: f.check,
        answer: f.answer,
        ...(f.rule ? { rule: f.rule } : {}),
        ...(f.detail ? { detail: String(f.detail).replace(/\s+/g, ' ').slice(0, 200) } : {}),
        ...(typeof session === 'string' && session ? { session } : {}),
      }
      const path = fireFile(home, now)
      const old = await safe(async () => String(await $.fs.read(path)), '')
      const sep = old === '' || old.endsWith('\n') ? '' : '\n'
      await $.fs.write(path, `${old}${sep}${JSON.stringify(line)}\n`)
      return true
    } catch {
      return false
    }
  })
}
