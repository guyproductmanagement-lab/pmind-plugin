// The SessionStart brain pull on throwaway git clones, under plain `node` (24 or newer). The
// selftest `pull` row runs it.
//
//   node mods/context/tests/pull.mjs [--scratch <dir>]
//
// An origin, a writer clone and the brain clone, all in a new temp folder. The brain falls behind
// (pulled), keeps only an upstream remote (skipped), gets origin back (pulled), then has a dirty file (skipped, the file untouched), then a local commit (diverged,
// skipped), then an origin it cannot reach (offline, skipped). The config sits outside the brain
// clone, so it never makes the tree dirty. Exit 0 when every case passes, 1 otherwise.
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { spawnSync } from 'node:child_process'
import { session, tempHome } from './disk.mjs'

const args = process.argv.slice(2)
const sAt = args.indexOf('--scratch')
const scratch = fs.mkdtempSync(path.join(sAt >= 0 && args[sAt + 1] ? args[sAt + 1] : os.tmpdir(), 'context-pull-'))
const slash = (p) => p.replace(/\\/g, '/')
// A made-up identity for the throwaway commits (built from parts so the leaks scan reads no address).
const ID = ['test', 'example.invalid'].join('@')
const env = { ...process.env, GIT_AUTHOR_NAME: 'test', GIT_AUTHOR_EMAIL: ID, GIT_COMMITTER_NAME: 'test', GIT_COMMITTER_EMAIL: ID, GIT_TERMINAL_PROMPT: '0' }

function git(cwd, ...a) {
  const r = spawnSync('git', a, { cwd, env, encoding: 'utf8' })
  if (r.status !== 0) throw new Error(`git ${a.join(' ')}: ${r.stderr}`)
  return r.stdout.trim()
}
function commit(dir, file, text) {
  fs.writeFileSync(path.join(dir, file), text)
  git(dir, 'add', '--', file)
  git(dir, 'commit', '-q', '-m', `edit ${file}`, '--', file)
}

const origin = path.join(scratch, 'origin.git')
const writer = path.join(scratch, 'writer')
const brain = path.join(scratch, 'brain')
git(scratch, 'init', '-q', '--bare', '-b', 'main', origin)
git(scratch, 'clone', '-q', origin, writer)
commit(writer, 'a.md', 'one\n')
git(writer, 'push', '-q', 'origin', 'HEAD:main')
git(scratch, 'clone', '-q', origin, brain)

const config = path.join(scratch, 'brain.config.json')
fs.writeFileSync(config, JSON.stringify({ brainRoot: slash(brain) }))
const start = async () => {
  const s = session({ cwd: slash(brain), home: tempHome(scratch, config) })
  return (await s.sessionStart({ source: 'startup' })).filter(l => l.startsWith('brain pull'))
}

const results = []
const check = (name, ok, detail = '') => results.push([name, ok, detail])

// Behind by 2: fast-forwarded.
commit(writer, 'a.md', 'two\n')
commit(writer, 'b.md', 'b\n')
git(writer, 'push', '-q', 'origin', 'HEAD:main')
{
  const lines = await start()
  check('behind: pulled', lines[0] === 'brain pulled: 2 commits from origin/main' && git(brain, 'rev-parse', 'HEAD') === git(writer, 'rev-parse', 'HEAD'), lines.join(' | '))
}
// Current: silent.
check('current: no line', (await start()).length === 0)

// The public repo kept as upstream, no origin: skipped, never pulled from upstream.
git(brain, 'remote', 'rename', 'origin', 'upstream')
commit(writer, 'c.md', 'c\n')
git(writer, 'push', '-q', 'origin', 'HEAD:main')
{
  const head = git(brain, 'rev-parse', 'HEAD')
  const lines = await start()
  check('upstream only: skipped, HEAD untouched', lines[0] === 'brain pull skipped: no remote named origin' && git(brain, 'rev-parse', 'HEAD') === head, lines.join(' | '))
}
// Both: origin is pulled, upstream left alone.
git(brain, 'remote', 'add', 'origin', origin)
{
  const lines = await start()
  check('origin beside upstream: pulled from origin', lines[0] === 'brain pulled: 1 commit from origin/main' && git(brain, 'rev-parse', 'HEAD') === git(writer, 'rev-parse', 'HEAD'), lines.join(' | '))
}
git(brain, 'remote', 'remove', 'upstream')

// Dirty: skipped, nothing moved, the edit kept.
commit(writer, 'a.md', 'three\n')
git(writer, 'push', '-q', 'origin', 'HEAD:main')
fs.writeFileSync(path.join(brain, 'a.md'), 'my edit\n')
{
  const head = git(brain, 'rev-parse', 'HEAD')
  const lines = await start()
  check(
    'dirty: skipped, HEAD and the edit untouched',
    lines[0] === 'brain pull skipped: dirty tree (a.md); commit or move it, then pull' && git(brain, 'rev-parse', 'HEAD') === head && fs.readFileSync(path.join(brain, 'a.md'), 'utf8') === 'my edit\n' && git(brain, 'stash', 'list') === '',
    lines.join(' | '),
  )
}

// Diverged: a local commit on top, the origin one ahead: skipped.
git(brain, 'commit', '-q', '-m', 'local', '--', 'a.md')
{
  const head = git(brain, 'rev-parse', 'HEAD')
  const lines = await start()
  check('diverged: skipped, HEAD untouched', lines[0] === 'brain pull skipped: diverged from origin/main (1 ahead, 1 behind); merge it by hand' && git(brain, 'rev-parse', 'HEAD') === head, lines.join(' | '))
}

// Offline: an origin it cannot reach.
git(brain, 'remote', 'set-url', 'origin', path.join(scratch, 'no-such-origin.git'))
{
  const lines = await start()
  check('offline: skipped', (lines[0] ?? '').startsWith('brain pull skipped: offline, fetch failed'), lines.join(' | '))
}

for (const [name, ok, detail] of results) console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? `: ${detail}` : ''}`)
const failed = results.filter(r => !r[1]).length
console.log(failed ? `pull: ${failed} of ${results.length} cases failed` : `pull: ${results.length} cases pass on throwaway clones`)
process.exit(failed ? 1 : 0)
