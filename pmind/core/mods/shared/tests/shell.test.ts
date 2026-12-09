import { expect, test } from 'claude-code/testing'
import { expand, parse, resolve, under, unwrap } from '../shell'

// The shell reader: words, assigns, redirects, groups, here-docs and input redirect targets
// as `inputs`.

test('splits on ; && || | & and newlines, with the operators around each command', () => {
  const s = parse('cd /x && git add a.md; git commit -m "a b" -- a.md | cat\nls &')
  expect(s.map(c => c.words)).toEqual([['cd', '/x'], ['git', 'add', 'a.md'], ['git', 'commit', '-m', 'a b', '--', 'a.md'], ['cat'], ['ls']])
  expect(s[1]!.before).toEqual(['&&'])
  expect(s[2]!.after).toEqual(['|'])
})

test('assignments, output redirects and quotes', () => {
  const [c] = parse(`FOO=1 BAR='x y' echo "hi there" > out.txt 2>>err.log`)
  expect(c!.assigns).toEqual({ FOO: '1', BAR: 'x y' })
  expect(c!.words).toEqual(['echo', 'hi there'])
  expect(c!.redirects).toEqual(['out.txt', 'err.log'])
})

test('subshells and $( ) groups', () => {
  const s = parse('echo $(git rev-parse HEAD) (cd a && rm b)')
  const rm = s.find(c => c.words[0] === 'rm')!
  expect(rm.group).not.toBe('')
  expect(s.find(c => c.words[0] === 'git')!.group).not.toBe('')
})

test('here-doc bodies are never read as commands', () => {
  const s = parse("cat > f.md <<'EOF'\nrm -rf /\nEOF\necho done")
  expect(s.map(c => c.words[0])).toEqual(['cat', 'echo'])
  expect(s[0]!.redirects).toEqual(['f.md'])
})

test('input redirects: `< file` and `<> file` are inputs; here-strings, descriptors and <( ) are not', () => {
  expect(parse('wc -l < notes.md')[0]!.inputs).toEqual(['notes.md'])
  expect(parse('wc -l < notes.md')[0]!.words).toEqual(['wc', '-l'])
  expect(parse('cat <> rw.txt')[0]!.inputs).toEqual(['rw.txt'])
  expect(parse('grep x <<< "a b"')[0]!.inputs).toEqual([])
  expect(parse('grep x <<< "a b"')[0]!.words).toEqual(['grep', 'x'])
  expect(parse('read line <&3')[0]!.inputs).toEqual([])
  expect(parse('diff <(ls a) b').some(c => c.inputs.length > 0)).toBe(false)
})

test('never throws on odd input', () => {
  for (const odd of ['"unclosed', "it's", ')))', '$(', '<<', '\\', '']) expect(() => parse(odd)).not.toThrow()
})

test('unwrap takes off wrappers, keywords and xargs flags', () => {
  expect(unwrap(['sudo', '-E', 'rm', 'f'])).toEqual(['rm', 'f'])
  expect(unwrap(['env', 'A=1', 'git', 'push'])).toEqual(['git', 'push'])
  expect(unwrap(['then', 'git', 'push'])).toEqual(['git', 'push'])
  expect(unwrap(['xargs', '-I', '{}', 'rm', '{}'])).toEqual(['rm', '{}'])
})

test('paths: ~ and $HOME expand, .. folds, under is case-blind', () => {
  expect(expand('~/a', '/h')).toBe('/h/a')
  expect(expand('${HOME}/a', '/h')).toBe('/h/a')
  expect(resolve('../b/./c', '/x/y', '/h')).toBe('/x/b/c')
  expect(resolve('C:\\Work\\a', null, '/h')).toBe('C:/Work/a')
  expect(resolve('$X/a', '/x', '/h')).toBe(null)
  expect(resolve('rel', null, '/h')).toBe(null)
  expect(under('/Work/Brain/notes', ['/work/brain/'])).toBe(true)
  expect(under('/work/brainx', ['/work/brain'])).toBe(false)
  expect(under(null, ['/'])).toBe(false)
})
