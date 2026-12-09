import { isReadTool, section, strings, toolSuffix, toolWords } from '../shared/brain-config'
import { config, gateKeys } from '../data'

// Which tool a call is, for the send door: the ticket tool (config ticketTool.connectorPrefix),
// the chat (chat.connectorPrefix, chat.sendTools), the other send tools (gate.sendTools) and the
// write gates (writeGates.ask, writeGates.deny). Every name comes from config; a missing key
// matches nothing.

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** A connector prefix from config, '' when unset or a placeholder. */
export const prefixOf = (key: 'ticketTool' | 'chat'): string => {
  const p = section(config(), key).connectorPrefix
  return typeof p === 'string' && p.trim() && !p.includes('<') ? p.trim() : ''
}

/** The connector's server word: `mcp__claude_ai_Linear__` gives "linear". Any connector whose
 *  server name ends with it is the same tool (a plugin connector such as mcp__plugin_x_linear__). */
export function serverWord(prefix: string): string {
  const m = /^mcp__(.+?)__$/.exec(prefix)
  if (!m) return ''
  return (m[1]!.split('_').filter(Boolean).pop() ?? '').toLowerCase()
}

/** The ticket tool's name as people write it (from the connector), else "the ticket tool". */
export function ticketName(): string {
  const m = /^mcp__(.+?)__$/.exec(prefixOf('ticketTool'))
  const w = m ? (m[1]!.split('_').filter(Boolean).pop() ?? '') : ''
  return w ? w[0]!.toUpperCase() + w.slice(1) : 'the ticket tool'
}

const NEVER = /(?!)/
let cache: { from: unknown; rx: Record<string, RegExp> } | undefined

// The Atlassian Rovo MCP server's Jira writes that create an issue, edit its fields or move its
// status (support.atlassian.com/atlassian-rovo-mcp-server/docs/supported-tools/). Linear's
// save_issue and save_project do all three in one tool.
const JIRA_WRITE = '(?:createJiraIssue|editJiraIssue|transitionJiraIssue)'

/** Patterns over the ticket tool, any connector and any case. */
export function ticketRx(): Record<'save' | 'read' | 'any' | 'guarded' | 'create' | 'project' | 'milestone' | 'issue' | 'transition' | 'statusUpdate' | 'doc' | 'delete', RegExp> {
  const p = prefixOf('ticketTool')
  if (cache && cache.from === p) return cache.rx as never
  const w = serverWord(p)
  const at = (tail: string) => (w ? new RegExp(`^mcp__.*${esc(w)}__${tail}$`, 'i') : NEVER)
  const rx = {
    save: at(`(?:save_\\w+|${JIRA_WRITE})`),
    read: at('(?:get|list)_\\w+'),
    any: at('\\w+'),
    guarded: at(`(?:save_(?:issue|project|milestone|initiative|release|status_update)|${JIRA_WRITE})`),
    create: at('(?:save_(?:issue|project)|createJiraIssue)'),
    project: at('save_project'),
    milestone: at('save_milestone'),
    issue: at('(?:save_issue|createJiraIssue|editJiraIssue)'),
    transition: at('transitionJiraIssue'),
    statusUpdate: at('save_status_update'),
    doc: at('(?:save|create|update)_document'),
    delete: at('delete_\\w+'),
  }
  cache = { from: p, rx }
  return rx
}

/** A chat text send: chat.sendTools, plus any `<word>_send_message_draft` or schedule of the chat. */
export function isChatSend(tool: string): boolean {
  const chat = section(config(), 'chat')
  const prefix = prefixOf('chat')
  const tools = strings(chat.sendTools).filter(s => !s.includes('<'))
  if (tools.some(t => t === tool || (t.endsWith('*') && tool.startsWith(t.slice(0, -1))))) return true
  const w = serverWord(prefix)
  return w !== '' && new RegExp(`^mcp__.*${esc(w)}__${esc(w)}_(send_message|send_message_draft|schedule_message)$`, 'i').test(tool)
}

/** A tool in gate.sendTools (an exact name or a `prefix*`), Artifact included when listed. */
export function isListedSend(tool: string): boolean {
  return strings(gateKeys().sendTools).some(t => t === tool || (t.endsWith('*') && t.length > 1 && tool.startsWith(t.slice(0, -1))))
}

// A docs tool write that puts text on a page: Notion notion-create-pages and notion-update-page,
// Confluence createConfluencePage, Google Drive create_file and update_file. A delete, a read or a
// search is not one.
const DOCS_WRITE_WORDS = new Set(['create', 'update', 'append', 'insert', 'replace', 'edit', 'write', 'save', 'publish', 'duplicate', 'copy'])
const DOCS_NOT = new Set(['delete', 'trash', 'archive', 'get', 'list', 'read', 'fetch', 'search', 'query', 'download'])

/** A page create or update under a gate.docsPrefixes prefix (the Docs and specs tool), case-blind. */
export function isDocsWrite(tool: string): boolean {
  const prefix = strings(gateKeys().docsPrefixes).find(p => p && !p.includes('<') && tool.toLowerCase().startsWith(p.toLowerCase()))
  if (!prefix || isReadTool(tool, prefix)) return false
  const words = toolWords(toolSuffix(tool, prefix))
  return !words.some(w => DOCS_NOT.has(w)) && words.some(w => DOCS_WRITE_WORDS.has(w))
}

/** The writeGates prefixes, lower case. */
export const gatePrefixes = (kind: 'ask' | 'deny'): string[] =>
  strings(section(config(), 'writeGates')[kind]).filter(p => p && !p.includes('<'))

/** The writeGates prefix a tool sits under, case-blind, or undefined. */
export const gateOf = (tool: string, kind: 'ask' | 'deny'): string | undefined =>
  gatePrefixes(kind).find(p => tool.toLowerCase().startsWith(p.toLowerCase()))
