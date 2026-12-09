import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { warnBefore } from './warn'
import { owners, ruleNote } from '../data'
import { isNotesFile } from './paths'
export { isNotesFile } from './paths'

// Note taking: the owner's words go verbatim into notes/YYYY-MM-DD.md; never change, de-slop,
// tighten, correct, summarize or reorder them. So a notes file only grows:
// an Edit must keep its old_string whole inside new_string (text added around it), a MultiEdit
// each of its edits, and a Write over an existing notes file must still hold all of its text.
// A new file passes. classic.PreToolUse fires for the main thread and every subagent.

const DENY_EDIT = (path: string, i?: number) =>
  `NOTES-APPEND: ${path} is a notes file and notes are append only (${owners()} words verbatim, never changed or reordered).${ruleNote('notes-append-only')}` +
  ` The ${i === undefined ? 'edit' : `edit #${i + 1}`} drops or rewrites existing text: its old_string is not kept whole in new_string.` +
  ' Append instead: put old_string unchanged in new_string and add the new lines after it.'
const DENY_WRITE = (path: string) =>
  `NOTES-APPEND: ${path} already exists and notes are append only ${ruleNote('notes-append-only')}. This Write does not keep the file's current text whole.` +
  ' Use Edit to append, or write the full current text first and add the new lines after it.'
export const DENY_FAILED =
  'NOTES-APPEND: the append-only check on a notes file could not read this edit. Append with Edit, keeping old_string whole in new_string.'

// A brain notes file: <brain>/notes/<name>.md (isNotesFile, paths.ts).

export const keptWhole = (oldString: string, newString: string): boolean => newString.includes(oldString)

// Line endings are not the owner's words: a CRLF notes file rewritten whole with LF still keeps every line.
const lf = (s: string) => s.replace(/\r\n/g, '\n')

type Edit = { old_string?: unknown; new_string?: unknown }

// Shell writes that replace or drop a notes file: a single > redirect, sed -i, Set-Content or
// Out-File without -Append, and rm, mv, Remove-Item or Move-Item of it. >> and Add-Content append
// and pass. Before this, any shell rewrite of a notes file went unchecked.
const NOTES_TOKEN = /["']?((?:[A-Za-z]:)?[^\s'"`;&|<>()]*notes[\\/][^\s'"`;&|<>()\\/]+\.md)["']?/gi
export function shellRewrites(command: string, cwd: string | null): string[] {
  const out = new Set<string>()
  for (const seg of command.split(/&&|\|\||[;|\n]/)) {
    for (const m of seg.matchAll(NOTES_TOKEN)) {
      const p = m[1]!
      if (!isNotesFile(p, cwd)) continue
      const at = m.index!
      const before = seg.slice(0, at)
      const truncates = /(?:^|[^>])>\s*$/.test(before) // `> file`, not `>> file`
      const verb = seg.trimStart().split(/\s+/)[0]!.toLowerCase()
      const rewrites =
        (/^sed$/.test(verb) && /\s-i/.test(seg)) ||
        (/^(?:set-content|sc|out-file)$/.test(verb) && !/\s-append\b/i.test(seg)) ||
        /^(?:rm|mv|del|remove-item|ri|move-item|mi|move|truncate)$/.test(verb) ||
        (verb === 'tee' && !/\s(?:-a|--append)\b/.test(seg))
      if (truncates || rewrites) out.add(p)
    }
  }
  return [...out]
}
export const DENY_SHELL = (paths: string[]) =>
  `NOTES-APPEND: this command would rewrite, truncate or remove ${paths.join(', ')}, and notes are append only${ruleNote('notes-append-only')}.` +
  ' Append with >> or Add-Content, or use Edit keeping old_string whole in new_string.'

// Registered by the merged register, chained with the other module's hook on 'classic.PreToolUse'.
export async function notesPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  if ((tool === 'Bash' || tool === 'PowerShell') && typeof call.command === 'string') {
    if (!/notes[\\/]/i.test(call.command)) return next(e)
    const cwd = (await $.session.cwd()) ?? null
    const hits: string[] = []
    // A file that does not exist yet is a new notes file: creating it with > is fine.
    for (const p of shellRewrites(call.command, cwd)) {
      const abs = /^([A-Za-z]:)?[\\/]/.test(p) || !cwd ? p : `${cwd.replace(/\\/g, '/')}/${p}`
      if (await $.fs.exists(abs)) hits.push(p)
    }
    return hits.length ? warnBefore(e, next, DENY_SHELL(hits)) : next(e)
  }
  if (tool !== 'Edit' && tool !== 'MultiEdit' && tool !== 'Write') return next(e)
  if (typeof call.file_path !== 'string') return next(e)
  const cwd = (await $.session.cwd()) ?? null
  if (!isNotesFile(call.file_path, cwd)) return next(e)
  const path = call.file_path

  if (tool === 'Write') {
    if (!(await $.fs.exists(path))) return next(e)
    const current = await $.fs.read(path)
    const content = typeof call.content === 'string' ? call.content : ''
    return lf(content).includes(lf(current)) ? next(e) : warnBefore(e, next, DENY_WRITE(path))
  }
  const edits: Edit[] = tool === 'Edit' ? [call as Edit] : Array.isArray(call.edits) ? (call.edits as Edit[]) : []
  for (let i = 0; i < edits.length; i++) {
    const { old_string, new_string } = edits[i]!
    if (typeof old_string !== 'string' || typeof new_string !== 'string') return warnBefore(e, next, DENY_FAILED)
    if (!keptWhole(old_string, new_string)) return warnBefore(e, next, DENY_EDIT(path, tool === 'Edit' ? undefined : i))
  }
  return next(e)
}
export function notesPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next(e)
}
