import type { EngineInterface } from 'claude-code'
import { section, strings } from './shared/brain-config'
import type { Rule } from './loader'

// Session start: the brain pull, the top recurring rules by their `Recurred:` lines, and
// the brain's commits since yesterday, so an ask is scoped for the project it feeds. Other
// repos are not pulled here.

export const TOP_RECURRING = 5
export const COMMIT_LINES = 40

export type Recurring = { heading: string; path: string; count: number; latest: string }

const DATE = /\d{4}-\d{2}-\d{2}/g

/** Each `Recurred:` line in the rules files, under its nearest `## ` heading, ranked. */
export function recurring(rules: readonly Rule[], top = TOP_RECURRING): Recurring[] {
  const byKey = new Map<string, Recurring>()
  for (const rule of rules) {
    let heading = ''
    for (const line of rule.body.split('\n')) {
      const h = /^##\s+(.+?)\s*$/.exec(line)
      if (h) {
        heading = h[1]!
        continue
      }
      if (!/^Recurred:/.test(line)) continue
      const dates = line.match(DATE) ?? []
      if (!dates.length) continue
      const key = `${rule.path}#${heading}`
      const had = byKey.get(key)
      const latest = [...dates, had?.latest ?? ''].sort().pop()!
      byKey.set(key, { heading: heading || rule.path, path: rule.path, count: (had?.count ?? 0) + dates.length, latest })
    }
  }
  return [...byKey.values()].sort((a, b) => b.count - a.count || b.latest.localeCompare(a.latest) || a.path.localeCompare(b.path)).slice(0, top)
}

export function recurringContext(list: readonly Recurring[]): string | undefined {
  if (!list.length) return undefined
  const line = list.map(r => `${r.heading} (${r.path} § ${r.heading})`).join('; ')
  return `RECURRING CORRECTIONS, top ${list.length} by Recurred count (read the file before work it covers): ${line}`
}

/** Commit lines the machine makes on its own: config `commits.skip`, regexes on the subject. */
export function skipPatterns(config: Record<string, unknown>): RegExp[] {
  const out: RegExp[] = []
  for (const p of strings(section(config, 'commits').skip)) {
    try {
      out.push(new RegExp(p))
    } catch {
      // a bad pattern skips nothing
    }
  }
  return out
}

export function commitsContext(stdout: string, skip: readonly RegExp[] = [], rule?: string): string | undefined {
  const lines = stdout
    .split('\n')
    .map(l => l.trimEnd())
    .filter(l => l !== '')
    .filter(l => !skip.some(re => re.test(l.replace(/^[0-9a-f]+ /, ''))))
  if (!lines.length) return undefined
  const shown = lines.slice(0, COMMIT_LINES)
  const more = lines.length > COMMIT_LINES ? [`...and ${lines.length - COMMIT_LINES} more`] : []
  return [
    `BRAIN COMMITS SINCE YESTERDAY (git log --since=yesterday --oneline${skip.length ? ', automatic commits left out' : ''}). ` +
      `Before scoping an ask, find the project it feeds here, name it in the first reply, and answer for that project${rule ? ` (${rule})` : ''}:`,
    ...shown,
    ...more,
  ].join('\n')
}

// The brain pull at session start. A fast-forward from the remote named origin only, never
// upstream (an install that forks the public engine keeps it as upstream): `git fetch -q origin`
// then `git merge --ff-only origin/<branch>`, 10 s in all (PULL_BUDGET_MS). A dirty tree, no
// origin remote, a detached HEAD, a fetch that fails (offline) or a branch that diverged is
// skipped with one line saying which. Never a stash, reset or force. Silent when the brain is current.

export const PULL_BUDGET_MS = 10_000
export const PULL_FETCH_MS = 7_000
export const PULL_STEP_MS = 3_000

type Run = { exitCode: number; stdout: string; stderr: string }

async function git($: Pick<EngineInterface, 'process'>, root: string, args: string[], timeoutMs: number): Promise<Run | undefined> {
  try {
    const r = await $.process.run(['git', '--no-optional-locks', '-C', root, ...args], { timeoutMs })
    return { exitCode: r.exitCode, stdout: r.stdout ?? '', stderr: r.stderr ?? '' }
  } catch {
    return undefined
  }
}

const firstLine = (s: string) => s.trim().split('\n')[0]?.trim().slice(0, 160) ?? ''

/** Fast-forwards the brain; answers one line for the model, or undefined when it was current. */
export async function brainPull($: Pick<EngineInterface, 'process'>, root: string, budgetMs = PULL_BUDGET_MS): Promise<string | undefined> {
  // One budget for the whole pull: each step gets its own cap or what is left, whichever is less.
  const end = Date.now() + budgetMs
  const left = (cap: number) => Math.max(1, Math.min(cap, end - Date.now()))
  const status = await git($, root, ['status', '--porcelain'], left(PULL_STEP_MS))
  if (!status || status.exitCode !== 0) return `brain pull skipped: not a git repository or git did not run (${root})`
  if (status.stdout.trim() !== '') {
    const file = firstLine(status.stdout).replace(/^\S+\s+/, '')
    return `brain pull skipped: dirty tree (${file}); commit or move it, then pull`
  }
  const origin = await git($, root, ['remote', 'get-url', 'origin'], left(PULL_STEP_MS))
  if (!origin || origin.exitCode !== 0 || origin.stdout.trim() === '') return 'brain pull skipped: no remote named origin'
  const head = await git($, root, ['rev-parse', '--abbrev-ref', 'HEAD'], left(PULL_STEP_MS))
  const branch = head && head.exitCode === 0 ? head.stdout.trim() : ''
  if (!branch || branch === 'HEAD') return 'brain pull skipped: no branch checked out'
  const target = `origin/${branch}`
  const fetch = await git($, root, ['fetch', '-q', 'origin'], left(PULL_FETCH_MS))
  if (!fetch || fetch.exitCode !== 0) return `brain pull skipped: offline, fetch failed${fetch ? ` (${firstLine(fetch.stderr) || `exit ${fetch.exitCode}`})` : ''}`
  const counts = await git($, root, ['rev-list', '--left-right', '--count', `HEAD...${target}`], left(PULL_STEP_MS))
  const [ahead, behind] = (counts?.stdout.trim().split(/\s+/) ?? []).map(n => Number(n))
  if (!counts || counts.exitCode !== 0 || !Number.isFinite(ahead) || !Number.isFinite(behind)) return `brain pull skipped: could not compare with ${target}`
  if (behind === 0) return undefined
  if (ahead! > 0) return `brain pull skipped: diverged from ${target} (${ahead} ahead, ${behind} behind); merge it by hand`
  const merge = await git($, root, ['merge', '--ff-only', '-q', target], left(PULL_STEP_MS))
  if (!merge || merge.exitCode !== 0) return `brain pull skipped: the fast-forward failed (${merge ? firstLine(merge.stderr) || `exit ${merge.exitCode}` : 'git did not run'})`
  return `brain pulled: ${behind} commit${behind === 1 ? '' : 's'} from ${target}`
}

// Who pulls at session start. Opening Claude Code in the brain folder runs the brain's own
// SessionStart hook (.claude/settings.json -> core/scripts/startup.py), which pulls origin, checks
// upstream for a new version and asks for the orientation. There the mod leaves the pull to it,
// so the brain is never fetched twice at once. A session in the home folder or a brain subfolder
// does not run that hook: the mod pulls as before. Rules and commits stay the mod's either way.

// Matched as a substring, so core/scripts/startup.py and the scripts/startup.py of a brain from
// before the move into core/ both count.
export const STARTUP_SCRIPT = 'scripts/startup.py'

const folder = (p: string) => p.replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()

/** True when the session sits at the brain root and the brain's project settings run startup.py. */
export async function startupOwnsPull($: Pick<EngineInterface, 'fs'>, root: string, cwd: string | null | undefined): Promise<boolean> {
  if (!cwd || folder(cwd) !== folder(root)) return false
  try {
    return String(await $.fs.read(`${root}/.claude/settings.json`)).includes(STARTUP_SCRIPT)
  } catch {
    return false
  }
}

export async function brainCommits($: Pick<EngineInterface, 'process'>, brainRoot: string): Promise<string | undefined> {
  try {
    const r = await $.process.run(['git', '--no-optional-locks', '-C', brainRoot, 'log', '--since=yesterday', '--oneline'], { timeoutMs: 15_000 })
    return r.exitCode === 0 ? r.stdout : undefined
  } catch {
    return undefined
  }
}
