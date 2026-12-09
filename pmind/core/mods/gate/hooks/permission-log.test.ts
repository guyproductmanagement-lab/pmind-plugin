import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { expect, mock } from 'claude-code/testing'
import { test } from '../tests/fixture'

import { askRuleHit, askRulesOf, patternOf } from './permission-log'
import { FIXTURE } from '../tests/fixture'
import { useConfig } from './data'

useConfig(FIXTURE)

// A fake home: every file lives in `files`, so the live ~/.claude/settings.json is never read or written.
const HOME = '/Users/you'
const LOG = `${HOME}/.claude/permission-watch/log.jsonl`
const SETTINGS = `${HOME}/.claude/settings.json`
// The Windows test engine hands fs handlers native paths; compare drive-less with forward slashes.
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

type World = { files: Record<string, string>; writes: string[]; decide?: boolean }

const world = (on: On, files: Record<string, string> = {}): World => {
  const w: World = { files: { ...files }, writes: [] }
  mock.env(on, { HOME })
  mock.clock(on)
  on('fs.read', (_, e) => {
    const path = norm(e.path)
    if (!path.startsWith(HOME)) throw new Error(`read outside the fake home: ${path}`)
    const text = w.files[path]
    if (text === undefined) throw new Error('ENOENT')
    return { value: text }
  })
  on('fs.write', (_, e) => {
    const path = norm(e.path)
    if (!path.startsWith(HOME)) throw new Error(`write outside the fake home: ${path}`)
    w.files[path] = e.text
    w.writes.push(path)
    return { value: undefined }
  })
  // No decision: the dialog Robin sees. With decide set, the hooks beneath allow it.
  on('classic.PermissionRequest', () => (w.decide ? { decision: { behavior: 'allow' as const } } : {}))
  on('classic.UserPromptSubmit', () => ({}))
  return w
}

const ask = ($: Engine, tool_name: string, tool_input: unknown, session_id = 's1', agent_id?: string) =>
  $.classic.PermissionRequest({ session_id, tool_name, tool_input, ...(agent_id ? { agent_id } : {}) })

const logLines = (w: World) => (w.files[LOG] ?? '').trim().split('\n').filter(Boolean).map(l => JSON.parse(l))
const allow = (w: World): string[] => JSON.parse(w.files[SETTINGS] ?? '{}').permissions?.allow ?? []

test('pattern normalization', () => {
  expect(patternOf('Bash', { command: 'git push origin main' })).toBe('Bash(git push:*)')
  expect(patternOf('Bash', { command: 'git -C /x status' })).toBe('Bash(git:*)')
  expect(patternOf('Bash', { command: '/Applications/Termtool.app/Contents/Resources/bin/termtool set-status x' }))
    .toBe('Bash(/Applications/Termtool.app/Contents/Resources/bin/termtool:*)')
  expect(patternOf('Bash', { command: 'ls -la /tmp' })).toBe('Bash(ls:*)')
  expect(patternOf('Bash', { command: 'cd /repo && npm run build' })).toBe('Bash(npm run:*)')
  expect(patternOf('Bash', { command: 'FOO=1 BAR=2 python3 x.py' })).toBe('Bash(python3:*)')
  expect(patternOf('Bash', { command: 'rm -rf build' })).toBe('Bash(rm:*)')
  expect(patternOf('WebFetch', { url: 'https://Docs.Example.com/a?b=1' })).toBe('WebFetch(domain:docs.example.com)')
  expect(patternOf('mcp__claude_ai_Slack__slack_read_channel', {})).toBe('mcp__claude_ai_Slack__slack_read_channel')
  expect(patternOf('Write', { file_path: '/x' })).toBe('Write')
})

test('the prompt itself is passed through untouched', async ($, on) => {
  world(on)
  // A dialog the decider keeps for the owner (a delete) goes to what lies beneath, untouched.
  const r = await ask($, 'Bash', { command: 'rm a.txt' })
  expect(r.decision).toBeUndefined()
})

test('PowerShell prompts get a prefix rule, never the bare tool', () => {
  expect(patternOf('PowerShell', { command: 'Get-ChildItem C:/x' })).toBe('PowerShell(Get-ChildItem:*)')
  expect(patternOf('PowerShell', { command: 'Set-Location E:/repos; git status' })).toBe('PowerShell(git status:*)')
  expect(patternOf('PowerShell', { command: '' })).toBe('PowerShell')
})

const SP1 = '/private/tmp/claude-501/-Users-robin/11111111-1111-4111-8111-111111111111/scratchpad'
const SP2 = '/private/tmp/claude-501/-Users-robin/22222222-2222-4222-8222-222222222222/scratchpad'

test('setup segments are skipped: the rule comes from the real command', () => {
  expect(patternOf('Bash', { command: `S=${SP1}; mkdir -p $S/x` })).toBe('Bash(mkdir:*)')
  expect(patternOf('Bash', { command: `S=${SP1} && ls -la $S` })).toBe('Bash(ls:*)')
  expect(patternOf('Bash', { command: 'D=$(mktemp -d); mkdir -p $D/hooks $D/tests' })).toBe('Bash(mkdir:*)')
  expect(patternOf('Bash', { command: 'set -e; B=~/Projects/x; BK=~/.claude/backups/y; cp -R a "$BK"' })).toBe('Bash(cp:*)')
  expect(patternOf('Bash', { command: 'cd ~/p && export PATH=~/n/bin:$PATH && pnpm run build' })).toBe('Bash(pnpm run:*)')
  expect(patternOf('Bash', { command: 'TK=~/Projects/acme-app; git -C $TK fetch -q origin' })).toBe('Bash(git:*)')
  expect(patternOf('Bash', { command: 'f="a b.md"; cat "$f"' })).toBe('Bash(cat:*)')
  // A command-prefix assignment still keys on its command, as before.
  expect(patternOf('Bash', { command: 'FOO=1 python3 x.py' })).toBe('Bash(python3:*)')
})

test('a prompt from an ask rule is logged under that rule', () => {
  const rules = askRulesOf(['{"permissions":{"ask":["Bash(rm *)","Bash(curl *)","Bash(find * -delete*)","Bash(git push --force*)","Read(x)"]}}', undefined, '{bad'])
  expect(rules).toEqual(['Bash(rm *)', 'Bash(curl *)', 'Bash(find * -delete*)', 'Bash(git push --force*)'])
  expect(askRuleHit('cd x && mkdir -p shots && curl -sfL -o a.png "https://h/a.png"', rules)).toBe('Bash(curl *)')
  expect(askRuleHit(`S=${SP1}; rm -rf $S/new && python3 x.py`, rules)).toBe('Bash(rm *)')
  expect(askRuleHit('echo "$(curl -s https://h)"', rules)).toBe('Bash(curl *)')
  expect(askRuleHit('for u in a b; do curl -s $u; done', rules)).toBe('Bash(curl *)')
  expect(askRuleHit('if [ -f x ]; then rm x; fi', rules)).toBe('Bash(rm *)')
  expect(askRuleHit('find . -name x -delete', rules)).toBe('Bash(find * -delete*)')
  expect(askRuleHit('git push --force origin x', rules)).toBe('Bash(git push --force*)')
  expect(askRuleHit('curl', rules)).toBe('Bash(curl *)')
  for (const c of ['mkdir -p x', 'git rm x', 'curlie x', 'echo rm', 'git push origin x', 'ls -rm'])
    expect(askRuleHit(c, rules)).toBeUndefined()
  expect(askRuleHit('npm x', askRulesOf(['{"permissions":{"ask":["Bash(npm:*)"]}}']))).toBe('Bash(npm:*)')
})

// The gate's decider is the one decider, so nothing is added to
// settings.json; only a dialog that reaches Robin is logged.
test('prompts are logged, and settings.json is never written, at any count', async ($, on) => {
  const w = world(on, { [SETTINGS]: '{"model":"opus"}' })
  // In the gate the decider allows every dialog it does not keep for the owner, so only a kept
  // one (a delete stays manual) reaches the log.
  await ask($, 'Bash', { command: 'rm a.txt' })
  await ask($, 'Bash', { command: 'rm -f b.txt' }, 's1', 'agent-1')
  for (let i = 0; i < 4; i++) await ask($, 'Bash', { command: 'rm a.txt' })
  expect(w.files[SETTINGS]).toBe('{"model":"opus"}')
  expect(w.writes.includes(SETTINGS)).toBe(false)
  const lines = logLines(w)
  expect(lines).toHaveLength(6)
  expect(lines.every(l => l.kind === 'prompt' && l.pattern === 'Bash(rm:*)')).toBe(true)
  expect(lines[1].agent).toBe('agent-1')
  expect(lines[0].tool).toBe('Bash')
  expect(lines[0].session).toBe('s1')
  expect(typeof lines[0].date).toBe('string')
})

test('a dialog the hooks beneath decided is not logged: it never reached Robin', async ($, on) => {
  const w = world(on)
  w.decide = true
  const r = await ask($, 'Bash', { command: 'ls' })
  expect(r.decision?.behavior).toBe('allow')
  expect(w.files[LOG]).toBeUndefined()
})

test('ask-rule prompts are logged under the ask rule', async ($, on) => {
  const w = world(on, { [SETTINGS]: JSON.stringify({ permissions: { allow: [], ask: ['Bash(curl *)', 'Bash(rm *)'] } }) })
  // A delete in the command keeps the dialog for the owner (the decider), so it reaches the log.
  await ask($, 'Bash', { command: `d=${SP2}; mkdir -p $d/t && cd $d/t && curl -s -o a.png "https://h/1" && rm -f old.png` })
  const lines = logLines(w)
  expect(lines).toHaveLength(1)
  expect(lines.every(l => l.kind === 'prompt' && l.pattern === 'Bash(curl *)' && l.detail === 'ask rule')).toBe(true)
  expect(allow(w)).toEqual([])
})

test('a rule an older version added is announced once, in its session', async ($, on) => {
  const old = `${JSON.stringify({ date: '2026-11-20T00:00:00.000Z', session: 's1', kind: 'added', pattern: 'Bash(ls:*)', tool: 'Bash' })}\n`
  const w = world(on, { [LOG]: old })
  const other = await $.classic.UserPromptSubmit({ session_id: 's9', prompt: 'hi', source: 'user' })
  expect(other.additionalContext ?? []).toEqual([])
  const first = await $.classic.UserPromptSubmit({ session_id: 's1', prompt: 'next', source: 'user' })
  expect(first.additionalContext?.length).toBe(1)
  expect(first.additionalContext?.[0]).toContain('`Bash(ls:*)`')
  expect(first.additionalContext?.[0]).toContain('one plain line')
  const second = await $.classic.UserPromptSubmit({ session_id: 's1', prompt: 'more', source: 'user' })
  expect(second.additionalContext ?? []).toEqual([])
  expect(logLines(w).filter(l => l.kind === 'announced').length).toBe(1)
})
