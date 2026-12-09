// The part of a title rules file that goes to Haiku. Pure, no imports, so a plain node run
// can check it against a real rules file.

const HEADING = /^(#{1,6})\s+(.*?)\s*#*\s*$/

/**
 * The part of a title rules file Haiku reads: the section headed "Session title rules" (to the
 * next heading of its level or higher), else the whole file; front matter dropped. Under an
 * "Examples" heading only the last `kept` bullet lines stay (undefined: all), since new examples
 * are added at the bottom.
 */
export const titleRules = (text: string, kept?: number): string => {
  let lines = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').split('\n')
  if (lines[0]?.trim() === '---') {
    const end = lines.findIndex((l, i) => i > 0 && l.trim() === '---')
    if (end > 0) lines = lines.slice(end + 1)
  }
  const start = lines.findIndex(l => HEADING.exec(l)?.[2]?.toLowerCase() === 'session title rules')
  if (start >= 0) {
    const level = HEADING.exec(lines[start]!)![1]!.length
    const rest = lines.slice(start + 1).findIndex(l => {
      const m = HEADING.exec(l)
      return m !== null && m[1]!.length <= level
    })
    lines = rest < 0 ? lines.slice(start) : lines.slice(start, start + 1 + rest)
  }
  if (kept !== undefined) {
    const at = lines.findIndex(l => /^examples\b/i.test(HEADING.exec(l)?.[2] ?? ''))
    if (at >= 0) {
      const level = HEADING.exec(lines[at]!)![1]!.length
      const after = lines.slice(at + 1).findIndex(l => {
        const m = HEADING.exec(l)
        return m !== null && m[1]!.length <= level
      })
      const end = after < 0 ? lines.length : at + 1 + after
      const body = lines.slice(at + 1, end)
      const bullets = body.map((l, i) => (/^\s*[-*]\s/.test(l) ? i : -1)).filter(i => i >= 0)
      const drop = new Set(bullets.slice(0, Math.max(0, bullets.length - kept)))
      lines = [...lines.slice(0, at + 1), ...body.filter((_, i) => !drop.has(i)), ...lines.slice(end)]
    }
  }
  return lines.join('\n').trim()
}
