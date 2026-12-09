// A PowerShell command line, rewritten as the Bash line it amounts to, so the
// Bash locks read it with the same parser. Git, gh, aws and the rest are the
// same text in both shells; this changes what differs:
//   - backslash paths become forward slashes (Bash reads \ as an escape)
//   - $env:HOME and $env:USERPROFILE become $HOME
//   - the & call operator is dropped
//   - Remove-Item / ri / del / rd / rmdir / erase become rm, -Recurse becomes -r
//   - Set-Content / Out-File / Add-Content / Tee-Object / New-Item onto a
//     file become a > or >> redirect onto it
//   - Copy-Item / Move-Item become cp / mv, named -Path / -Destination ordered
//   - Set-Location / Push-Location / Pop-Location become cd / pushd / popd
//   - [IO.File]::Write*(path, ...) becomes a redirect onto path
//   - pwsh / powershell -Command "x" becomes bash -c "x", rewritten too
// A word the rewrite cannot place stays as it was, so the Bash parser sees
// it and fails closed the way it does for Bash.

const SEP = /^(;|\|\||&&|\||\n)$/

// Words and separators, quotes kept on the word.
function lex(line: string): string[] {
  const out: string[] = []
  let cur = ''
  let q: string | null = null
  const push = () => {
    if (cur) out.push(cur)
    cur = ''
  }
  for (let i = 0; i < line.length; i++) {
    const ch = line[i] as string
    if (q) {
      cur += ch
      if (ch === q) q = null
      continue
    }
    if (ch === "'" || ch === '"') {
      q = ch
      cur += ch
      continue
    }
    if (ch === '`' && i + 1 < line.length) {
      // PowerShell's escape: keep the next character as written.
      cur += line[i + 1]
      i++
      continue
    }
    const two = line.slice(i, i + 2)
    if (two === '&&' || two === '||') {
      push()
      out.push(two)
      i++
      continue
    }
    if (ch === ';' || ch === '|' || ch === '\n') {
      push()
      out.push(ch)
      continue
    }
    if (ch === ' ' || ch === '\t' || ch === '\r') {
      push()
      continue
    }
    cur += ch
  }
  push()
  return out
}

const unq = (w: string) => w.replace(/^(['"])(.*)\1$/s, '$2')

const RM = new Set(['remove-item', 'ri', 'del', 'erase', 'rd', 'rmdir', 'rm'])
const WRITE = new Map([
  ['set-content', '>'], ['sc', '>'], ['out-file', '>'], ['add-content', '>>'], ['ac', '>>'],
  ['tee-object', '>'], ['tee', '>'], ['new-item', '>'], ['ni', '>'],
])
const COPY = new Map([
  ['copy-item', 'cp'], ['cpi', 'cp'], ['copy', 'cp'], ['cp', 'cp'],
  ['move-item', 'mv'], ['mi', 'mv'], ['move', 'mv'], ['mv', 'mv'],
  ['rename-item', 'mv'], ['rni', 'mv'], ['ren', 'mv'],
])
const CD = new Map([
  ['set-location', 'cd'], ['sl', 'cd'], ['chdir', 'cd'], ['cd', 'cd'],
  ['push-location', 'pushd'], ['pushd', 'pushd'], ['pop-location', 'popd'], ['popd', 'popd'],
])
const PATH_FLAG = /^-(path|literalpath|lp|pspath|filepath|fp)$/i
const DEST_FLAG = /^-(destination|dest|newname)$/i
// Switches with no value, dropped from cmdlet words.
const SWITCH = /^-(force|confirm(:\S*)?|whatif|passthru|nonewline|append|noclobber|container|verbose|erroraction|ea)$/i
const VALUED = /^-(value|encoding|itemtype|type|filter|include|exclude|inputobject|erroraction|ea|stream|width)$/i

// Positional operands of a cmdlet: named path / destination first, then the
// rest in order; switches and their values dropped.
function cmdletArgs(ws: string[]): { paths: string[]; dest?: string; rest: string[]; recurse: boolean } {
  const paths: string[] = []
  const rest: string[] = []
  let dest: string | undefined
  let recurse = false
  for (let i = 0; i < ws.length; i++) {
    const w = ws[i] as string
    if (PATH_FLAG.test(w)) {
      for (const p of (ws[i + 1] ?? '').split(',')) if (p) paths.push(p)
      i++
    } else if (DEST_FLAG.test(w)) {
      dest = ws[i + 1]
      i++
    } else if (/^-r(e(c(u(r(s(e)?)?)?)?)?)?$/i.test(w)) recurse = true
    else if (VALUED.test(w)) i++
    else if (SWITCH.test(w) || /^-\w+:/.test(w)) continue
    else if (/^-/.test(w)) rest.push(w)
    else rest.push(...w.split(',').filter(Boolean))
  }
  return { paths, dest, rest, recurse }
}

function segment(ws: string[]): string[] {
  if (ws[0] === '&' || ws[0] === '.') ws = ws.slice(1)
  const head = unq(ws[0] ?? '').replace(/\.exe$/i, '')
  const name = head.toLowerCase()
  const args = ws.slice(1)
  if (name === 'pwsh' || name === 'powershell') {
    const ci = args.findIndex(a => /^-(c|command|co|com|comm|comma|comman)$/i.test(a))
    if (ci >= 0) {
      const inner = unq(args.slice(ci + 1).join(' '))
      return ['bash', '-c', `'${toBash(inner).replace(/'/g, `'\\''`)}'`]
    }
    return ws
  }
  if (RM.has(name)) {
    const a = cmdletArgs(args)
    const ops = [...a.paths, ...a.rest.filter(r => !r.startsWith('-'))]
    const flags = a.rest.filter(r => r.startsWith('-') && !/^-r$/i.test(r))
    return ['rm', ...(a.recurse || args.some(r => /^-rf?$|^-fr$/i.test(r)) ? ['-r'] : []), ...flags.filter(f => !/^-f$/i.test(f)), ...ops]
  }
  const op = WRITE.get(name)
  if (op) {
    const a = cmdletArgs(args)
    const target = a.paths[0] ?? a.rest.find(r => !r.startsWith('-'))
    if (name === 'new-item' || name === 'ni') {
      const t = args.findIndex(r => /^-(itemtype|type)$/i.test(r))
      if (t >= 0 && /directory/i.test(args[t + 1] ?? '')) return ['mkdir', '-p', ...(target ? [target] : [])]
    }
    const append = op === '>>' || args.some(r => /^-append$/i.test(r))
    return target ? ['true', append ? '>>' : '>', target] : ws
  }
  const cp = COPY.get(name)
  if (cp) {
    const a = cmdletArgs(args)
    const ops = [...a.paths, ...a.rest.filter(r => !r.startsWith('-'))]
    if (a.dest) ops.push(a.dest)
    return [cp, ...(a.recurse ? ['-r'] : []), ...ops]
  }
  const cd = CD.get(name)
  if (cd) {
    const a = cmdletArgs(args)
    return [cd, ...[...a.paths, ...a.rest.filter(r => !r.startsWith('-'))].slice(0, 1)]
  }
  return [head, ...args]
}

export function toBash(command: string): string {
  let t = command
    .replace(/\$env:(HOME|USERPROFILE)\b/gi, '$HOME')
    .replace(/\$null\b/gi, '/dev/null')
    .replace(/\\/g, '/')
  // [IO.File]::WriteAllText('p', ...) and friends write p.
  t = t.replace(/\[(?:System\.)?IO\.File\]::(Write|Append)\w*\(\s*(['"])([^'"]+)\2[^)]*\)/gi, (_m, verb: string, _q: string, p: string) =>
    `true ${/append/i.test(verb) ? '>>' : '>'} '${p}'`)
  const out: string[] = []
  let seg: string[] = []
  const flush = () => {
    if (seg.length) out.push(segment(seg).join(' '))
    seg = []
  }
  for (const w of lex(t)) {
    if (SEP.test(w)) {
      flush()
      out.push(w === '\n' ? ';' : w)
    } else seg.push(w)
  }
  flush()
  return out.join(' ')
}
