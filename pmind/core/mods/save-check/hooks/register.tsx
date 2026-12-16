import { atom, read, update } from 'claude-code'
import type { EngineInterface, PluginOptions, Register } from 'claude-code'

import type { SaveCheckRepo, SaveCheckState } from '../types'
import { hintIfMissing, loadConfig } from './shared/brain-config'

// The PM Brain copy of save-check: the repo list starts with brainRoot from
// brain.config.json, then any extra repos set in the plugin's options. With
// no brain.config.json it falls back to the options, else the working
// directory's repo, and shows one hint inside a brain. The plugins folder
// (default `core/mods`) is read from brainRoot when the config is found.

type $ = EngineInterface

const EVERY_MS = 60_000
const GIT_TIMEOUT_MS = 15_000
const LIST = 5
const DEFAULT_PLUGINS_FOLDER = 'core/mods'

const status = atom(
  { plugin: 'save-check', key: 'status' } as const,
  { isKnown: false, repos: [] } as SaveCheckState,
  { shape: 'status-1' },
)

// ---------------------------------------------------------------- config

export type Config = {
  /** Repo paths to check; empty means the current working directory's repo. */
  repos: string[]
  /** Whether to warn about changed plugins whose version did not move. */
  versionCheck: boolean
  /** Folder holding one plugin per child folder, relative to the repo root. */
  pluginsFolder: string
}

/** The plugin's userConfig values, with bad or missing ones set to defaults. */
export function readOptions(o: PluginOptions | undefined): Config {
  const raw = o?.repos
  const list = Array.isArray(raw) ? raw : typeof raw === 'string' ? raw.split(/[\n,;]/) : []
  const folder = typeof o?.pluginsFolder === 'string' ? o.pluginsFolder.trim() : ''
  return {
    repos: list.map(s => String(s).trim()).filter(s => s !== ''),
    versionCheck: o?.versionCheck !== false,
    pluginsFolder: folder === '' ? DEFAULT_PLUGINS_FOLDER : folder,
  }
}

// ----------------------------------------------------------------- paths

const isAbs = (p: string) => /^([A-Za-z]:)?\//.test(p)

/** Forward slashes, `.` and `..` folded, no trailing slash. */
export function normalize(p: string): string {
  const x = p.replace(/\\/g, '/')
  const drive = /^[A-Za-z]:/.exec(x)?.[0] ?? ''
  const rest = x.slice(drive.length)
  const out: string[] = []
  for (const seg of rest.split('/')) {
    if (seg === '' || seg === '.') continue
    if (seg === '..') out.pop()
    else out.push(seg)
  }
  const lead = rest.startsWith('/') ? '/' : ''
  return `${drive}${lead}${out.join('/')}` || (lead || '.')
}

export const resolve = (base: string, p: string) =>
  normalize(isAbs(p.replace(/\\/g, '/')) ? p : `${base}/${p}`)

const basename = (p: string) => normalize(p).split('/').pop() ?? p

/** The part of `path` under `dir`, or undefined. Case-insensitive for drive paths. */
function under(dir: string, path: string): string | undefined {
  const d = normalize(dir)
  const p = normalize(path)
  const fold = /^[A-Za-z]:/.test(d)
  const a = fold ? d.toLowerCase() : d
  const b = fold ? p.toLowerCase() : p
  return b.startsWith(`${a}/`) ? p.slice(d.length + 1) : undefined
}

/** The plugin folder a path falls in: `<pluginsDir>/<name>/<rel>`. Names
 *  starting with a dot (`.claude-plugin`) and files directly in the folder
 *  are not plugins. */
export function pluginOf(
  pluginsDir: string,
  path: string,
): { dir: string; name: string; rel: string } | undefined {
  const rest = under(pluginsDir, path)
  const m = rest === undefined ? null : /^([^/.][^/]*)\/(.+)$/.exec(rest)
  return m ? { dir: `${normalize(pluginsDir)}/${m[1]!}`, name: m[1]!, rel: m[2]! } : undefined
}

// ------------------------------------------------------------------- git

/** Paths out of `git status --porcelain` lines (`XY path`, `XY old -> new`). */
export function changedPaths(porcelain: string): string[] {
  return porcelain
    .split('\n')
    .filter(line => line.trim() !== '')
    .map(line => {
      const path = line.slice(3)
      const renamedAt = path.indexOf(' -> ')

      return renamedAt === -1 ? path : path.slice(renamedAt + 4)
    })
}

/** Read-only git: `--no-optional-locks` stops `status` from taking
 *  `.git/index.lock` to refresh the index, so it never collides with a
 *  `git add` running at the same moment. */
const git = (path: string, ...args: string[]) => [
  'git',
  '--no-optional-locks',
  '-C',
  path,
  ...args,
]

const isDir = ($: $, path: string) =>
  $.fs.stat(path).then(
    s => s.kind === 'dir',
    () => false,
  )

const cwdOf = async ($: $) => normalize((await $.session.cwd()) ?? '.')

/** The top folder of the git repo holding `cwd`, or undefined. Cached per
 *  cwd for the module's life, since tool calls ask for it often. */
const roots = new Map<string, string | undefined>()
async function repoRoot($: $, cwd: string): Promise<string | undefined> {
  if (roots.has(cwd)) return roots.get(cwd)
  const root = await findRoot($, cwd)
  if (root !== undefined) roots.set(cwd, root)
  return root
}

async function findRoot($: $, cwd: string): Promise<string | undefined> {
  try {
    const r = await $.process.run(git(cwd, 'rev-parse', '--show-toplevel'), {
      timeoutMs: GIT_TIMEOUT_MS,
    })
    const top = r.stdout.trim()
    return r.exitCode === 0 && top !== '' ? normalize(top) : undefined
  } catch {
    return undefined
  }
}

/** brainRoot from brain.config.json, or undefined. */
const brainRootOf = async ($: $) => {
  const c = await loadConfig($)
  return c ? normalize(c.brainRoot) : undefined
}

/** Repos to check: brainRoot, then the configured ones that exist, else the cwd's repo. */
async function findRepos($: $, cfg: Config): Promise<{ name: string; path: string }[]> {
  const cwd = await cwdOf($)
  const found = new Map<string, { name: string; path: string }>()
  const brain = await brainRootOf($)
  const list = brain === undefined ? cfg.repos : [brain, ...cfg.repos]
  if (list.length > 0) {
    for (const p of list) {
      const path = resolve(cwd, p)
      if (!found.has(path) && (await isDir($, path))) found.set(path, { name: basename(path), path })
    }
  } else {
    const root = await repoRoot($, cwd)
    if (root !== undefined) found.set(root, { name: basename(root), path: root })
  }
  return [...found.values()]
}

/** The plugins folder to watch, or undefined when the check is off or the
 *  folder does not exist. Relative paths start at the cwd's repo root (the
 *  cwd outside a repo). */
async function pluginsDirOf($: $, cfg: Config): Promise<string | undefined> {
  if (!cfg.versionCheck) return undefined
  const cwd = await cwdOf($)
  const base = isAbs(cfg.pluginsFolder.replace(/\\/g, '/'))
    ? cwd
    : ((await brainRootOf($)) ?? (await repoRoot($, cwd)) ?? cwd)
  const dir = resolve(base, cfg.pluginsFolder)
  return (await isDir($, dir)) ? dir : undefined
}

/** One repo's counts, or undefined when git does not answer for it. Rejects
 *  when git itself cannot run. */
async function checkRepo(
  $: $,
  repo: { name: string; path: string },
): Promise<SaveCheckRepo | undefined> {
  const st = await $.process.run(git(repo.path, 'status', '--porcelain'), {
    timeoutMs: GIT_TIMEOUT_MS,
  })
  if (st.exitCode !== 0) return undefined
  const files = changedPaths(st.stdout)
  const ahead = await $.process.run(
    git(repo.path, 'rev-list', '--count', '@{u}..HEAD'),
    { timeoutMs: GIT_TIMEOUT_MS },
  )
  // No upstream: git exits non-zero, which counts as nothing to push.
  const n = ahead.exitCode === 0 ? Number.parseInt(ahead.stdout.trim(), 10) : 0

  return {
    name: repo.name,
    path: repo.path,
    unsaved: files.length,
    unpushed: Number.isFinite(n) ? n : 0,
    files: files.slice(0, LIST),
  }
}

async function check($: $, cfg: Config): Promise<SaveCheckState> {
  const repos: SaveCheckRepo[] = []
  try {
    for (const repo of await findRepos($, cfg)) {
      const one = await checkRepo($, repo)
      if (one) repos.push(one)
    }
  } catch {
    // git missing or hung: hide the band rather than show a half answer.
    return { isKnown: false, repos: [] }
  }

  return { isKnown: repos.length > 0, repos }
}

let inflight: Promise<SaveCheckState> | undefined

function refresh($: $, cfg: Config): Promise<SaveCheckState> {
  if (inflight) return inflight
  inflight = (async () => {
    try {
      const next = await check($, cfg)
      await update($, status, () => next)

      return next
    } finally {
      inflight = undefined
    }
  })()

  return inflight
}

// ---------------------------------------------------------------- report

const isSaved = (r: SaveCheckRepo) => r.unsaved === 0 && r.unpushed === 0

export function stateWords(r: SaveCheckRepo): string {
  if (isSaved(r)) return 'saved'
  const parts: string[] = []
  if (r.unsaved > 0) parts.push(`${r.unsaved} unsaved`)
  if (r.unpushed > 0) parts.push(`${r.unpushed} unpushed`)

  return parts.join(', ')
}

export function reportText(s: SaveCheckState): string {
  if (!s.isKnown) return 'Could not check: git did not run, or no repo was found.'
  const lines: string[] = []
  if (s.repos.every(isSaved)) lines.push('All saved, safe to close.', '')
  for (const r of s.repos) {
    lines.push(`${r.name}: ${stateWords(r)}`)
    for (const f of r.files) lines.push(`  ${f}`)
    if (r.unsaved > r.files.length)
      lines.push(`  and ${r.unsaved - r.files.length} more`)
  }

  return lines.join('\n').trim()
}

// ------------------------------------------------------- version-bump check
//
// A plugin change is not picked up by `claude plugin update` until its
// version moves. Each Write, Edit or MultiEdit under <plugins folder>/<p>/
// records the version in <p>/.claude-plugin/plugin.json as it stood before
// the session's first edit there. When a main turn ends, a plugin whose files
// changed but whose version is still that one gets a note on the next prompt
// and a line in /saved. A new plugin (no plugin.json before its first edit)
// is skipped. Module variables: a reload starts the record over.

export const WRITE_TOOLS = new Set(['Write', 'Edit', 'MultiEdit'])
export const SHELL_TOOLS = new Set(['Bash', 'PowerShell'])

export const versionOf = (json: string): string | undefined => {
  try {
    const v = (JSON.parse(json) as { version?: unknown }).version
    return typeof v === 'string' ? v : undefined
  } catch {
    return undefined
  }
}

type Touched = { name: string; base: string | undefined; changed: boolean; warned: boolean }
const touched = new Map<string, Touched>()
let pendingNote: string | undefined

const readVersion = async ($: $, dir: string) => {
  try {
    return versionOf(await $.fs.read(`${dir}/.claude-plugin/plugin.json`))
  } catch {
    return undefined
  }
}

/** Plugins changed this session whose version is still the one they started with. */
async function unbumped($: $): Promise<{ dir: string; name: string; version: string }[]> {
  const out: { dir: string; name: string; version: string }[] = []
  for (const [dir, t] of touched) {
    if (!t.changed || t.base === undefined) continue
    if ((await readVersion($, dir)) === t.base) out.push({ dir, name: t.name, version: t.base })
  }
  return out
}

export function bumpNote(list: { name: string; version: string }[]): string {
  return (
    'save-check: these plugins changed this session but kept their version, so installed copies will not update:\n' +
    `${list.map(m => `  - ${m.name} still ${m.version}`).join('\n')}\n` +
    'Bump each version in its .claude-plugin/plugin.json.'
  )
}

/** Plugin folders a shell command names (`<plugins>/<name>/...`, relative or
 *  absolute; on Windows, Git Bash `/c/...` paths read as `C:/...`). Shell
 *  edits (sed -i, a heredoc, Set-Content) are otherwise unseen. */
export function shellPlugins(
  command: string,
  cwd: string,
  pluginsDir: string,
  windows = false,
): { dir: string; name: string }[] {
  const out = new Map<string, { dir: string; name: string }>()
  for (const m of command.matchAll(/[^\s'"`;&|<>()=]+[\\/]/g)) {
    let raw = m[0].replace(/\\/g, '/')
    if (windows) raw = raw.replace(/^\/([a-zA-Z])(?=\/)/, (_, d: string) => `${d.toUpperCase()}:`)
    const p = pluginOf(pluginsDir, `${resolve(cwd, raw)}/x`)
    if (p) out.set(p.dir, { dir: p.dir, name: p.name })
  }
  return [...out.values()]
}

const MANIFEST = /\.claude-plugin\/plugin\.json$/

/** What git shows for the plugin folder beyond its plugin.json: the changed paths
 *  plus the diff, so a shell call is judged by what it changed, not by older
 *  uncommitted work. Undefined when git cannot run there. */
export async function folderState($: $, dir: string): Promise<string | undefined> {
  const st = await $.process.run(git(dir, 'status', '--porcelain', '--untracked-files=all', '--', '.'), { timeoutMs: GIT_TIMEOUT_MS })
  if (st.exitCode !== 0) return undefined
  const paths = changedPaths(st.stdout).filter(p => !MANIFEST.test(p))
  if (paths.length === 0) return ''
  const diff = await $.process.run(git(dir, 'diff', '--no-ext-diff', '--no-color', 'HEAD', '--', '.', ':(exclude).claude-plugin/plugin.json'), {
    timeoutMs: GIT_TIMEOUT_MS,
  })
  return `${paths.join('\n')}\n${diff.exitCode === 0 ? diff.stdout : ''}`
}

const remember = async ($: $, dir: string, name: string) => {
  if (!touched.has(dir)) touched.set(dir, { name, base: await readVersion($, dir), changed: false, warned: false })
  return touched.get(dir)!
}

// -------------------------------------------------------------- register

export const register: Register = (on, options) => {
  const cfg = readOptions(options)

  on('tool.call', async ($, e, next) => {
    const call = e as unknown as Record<string, unknown>
    const tool = String(call.tool)
    const isShell = SHELL_TOOLS.has(tool) && typeof call.command === 'string'
    const isWrite = WRITE_TOOLS.has(tool) && typeof call.file_path === 'string'
    if (!isShell && !isWrite) return next(e)
    const pluginsDir = await pluginsDirOf($, cfg)
    if (pluginsDir === undefined) return next(e)
    const cwd = await cwdOf($)

    if (isShell) {
      const windows = (await $.env.get('OS')) === 'Windows_NT'
      const found = shellPlugins(call.command as string, cwd, pluginsDir, windows)
      if (!found.length) return next(e)
      // Snapshot each folder first: a command that only reads a folder with older
      // uncommitted changes leaves it as it was, so it changes nothing here.
      const before = new Map<string, string | undefined>()
      for (const p of found) {
        const t = await remember($, p.dir, p.name)
        if (!t.changed) before.set(p.dir, await folderState($, p.dir).catch(() => undefined))
      }
      const r = await next(e)
      for (const p of found) {
        const t = touched.get(p.dir)!
        if (t.changed) continue
        const now = await folderState($, p.dir).catch(() => undefined)
        if (now !== undefined && now !== '' && now !== before.get(p.dir)) {
          t.changed = true
          t.warned = false
        }
      }
      return r
    }

    const p = pluginOf(pluginsDir, resolve(cwd, call.file_path as string))
    if (!p) return next(e)
    const t = await remember($, p.dir, p.name)
    const r = await next(e)
    if (!(r as { isError?: boolean }).isError && p.rel !== '.claude-plugin/plugin.json') {
      t.changed = true
      t.warned = false
    }
    return r
  }).catch(($, e, next) => next(e))

  on('classic.UserPromptSubmit', async ($, e, next) => {
    const r = await next(e)
    if (pendingNote === undefined) return r
    const note = pendingNote
    pendingNote = undefined
    return { ...r, additionalContext: [...(r.additionalContext ?? []), note] }
  }).catch(($, e, next) => next(e))

  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await $.command.register({
      name: 'saved',
      description: 'Show whether each repo is committed and pushed, with the first unsaved files',
      immediate: true,
    })
    $.clock.every(EVERY_MS, () => {
      void refresh($, cfg).catch(() => undefined)
    })
    void refresh($, cfg).catch(() => undefined)
    await hintIfMissing($, 'save-check')

    return started
  }).catch(($, e, next) => next(e))

  on('turn.complete', async ($, e, next) => {
    const done = await next(e)
    if (e.agentId !== undefined) return done
    void refresh($, cfg).catch(() => undefined)
    const list = (await unbumped($).catch(() => [])).filter(m => !touched.get(m.dir)!.warned)
    for (const m of list) touched.get(m.dir)!.warned = true
    if (list.length) pendingNote = bumpNote(list)

    return done
  }).catch(($, e, next) => next(e))

  on('command.run', { command: 'saved' }, async $ => {
    const text = reportText(await refresh($, cfg))
    const list = await unbumped($).catch(() => [])
    return { text: list.length ? `${text}\n\n${bumpNote(list)}` : text }
  }).catch(() => ({ text: 'Could not check the repos.' }))

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const beneath = await next(e)
    if (e.props.hasSurvey) return beneath
    const s = await read($, status)
    if (!s.isKnown) return beneath
    const { Box, Text } = $.ui.resolve(e)

    const line = s.repos.every(isSaved) ? (
      <Text dimColor color="success" wrap="truncate-end">
        all saved, safe to close
      </Text>
    ) : (
      <Text dimColor wrap="truncate-end">
        {s.repos.map((r, i) => (
          <Text>
            {i > 0 ? ' · ' : ''}
            {r.name}{' '}
            <Text color={isSaved(r) ? 'success' : 'warning'}>{stateWords(r)}</Text>
          </Text>
        ))}
      </Text>
    )

    return (
      <Box flexDirection="column">
        {beneath}
        <Box key="save-check">{line}</Box>
      </Box>
    )
  }).catch(($, e, next) => next(e))
}
