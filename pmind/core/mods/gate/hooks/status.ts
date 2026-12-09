// Which of the gate's checks a config turns on. Each check
// names the config keys it needs; a check whose keys are all set is on. The lock rows come from
// config `locks` itself, plus the keys their code checks read. Pure, and no runtime import, so
// `node tests/status.mjs <brain.config.json>` runs it on a real config.

type Config = Record<string, unknown>

/** Every gate check the hooks name, with the config keys it needs (dotted; `a|b` is either). */
export const GATE_CHECKS: Record<string, string[]> = {
  // part 1: rule-locks guards, hard blocks
  'git-discard': ['repos.shared|repos.history'],
  'fix-worktree': ['repos.readOnly|repos.pushLocked|repos.codeStaging'],
  'agent-types': ['deniedAgentTypes'],
  'self-private': ['private.brain'],
  'stale-tree-read': ['repos.readOnly'],
  'open-files': [],
  'raw-markdown': [],
  'resume-session': [],
  'commit-cite': ['brainRoot'],
  // build-gate
  'build-go': ['repos.prototypeFolders'],
  'design-system': ['repos.prototypeSource'],
  // part 2: brain-guard
  'source-links': ['brainRoot'],
  'archive-check': ['brainRoot'],
  'index-guard': ['index', 'gate.memoryMirror'],
  'schema-check': ['gate.skillDirs'],
  contributions: ['brainRoot'],
  'one-on-one-agenda': ['brainRoot'],
  'meeting-summary': ['gate.teams'],
  'done-log-by-script': ['generatedFiles'],
  'notes-append-only': ['brainRoot'],
  'shared-data-files': ['testAccounts'],
  // part 3: the send door
  'write-deny': ['writeGates.deny'],
  'write-yes': ['writeGates.ask'],
  'send-receipt': ['receiptsDir', 'draftsDir'],
  'slack-format': ['chat.sendTools'],
  'meta-scan': ['gate.sendTools'],
  placeholder: [],
  'em-dash': [],
  banlist: [],
  'ticket-bullet': ['ticketTool.connectorPrefix'],
  'ticket-fields': ['ticketTool.connectorPrefix'],
  'ticket-read-first': ['ticketTool.connectorPrefix'],
  'ticket-yes': ['ticketTool.connectorPrefix'],
  'ticket-create': ['ticketTool.connectorPrefix'],
  'ticket-title': ['ticketTool.connectorPrefix'],
  'ticket-owner-lines': ['ticketTool.connectorPrefix', 'receiptsDir'],
  'ticket-retitle': ['ticketTool.connectorPrefix'],
  'ticket-readd': ['ticketTool.connectorPrefix'],
  'ticket-target-date': ['ticketTool.connectorPrefix'],
  'no-ticket': ['ticketTool.connectorPrefix'],
  'deck-sync': ['ticketTool.connectorPrefix'],
  'prd-headers': ['templates.prd', 'ticketTool.connectorPrefix'],
  'prd-content': ['templates.prd', 'ticketTool.connectorPrefix'],
  'prd-milestone': ['gate.prd.milestoneName', 'ticketTool.connectorPrefix'],
  'prd-wording': ['gate.prd.wording', 'ticketTool.connectorPrefix'],
  'prd-verify': ['templates.prd', 'ticketTool.connectorPrefix'],
  'ticket-raw-url': ['ticketTool.connectorPrefix'],
  'ticket-remove-where': ['ticketTool.connectorPrefix'],
  'customer-need-maybe': ['ticketTool.connectorPrefix'],
  'owner-label': ['owner.name', 'ticketTool.connectorPrefix'],
  'design-ticket': ['ticketTool.connectorPrefix'],
  'cleanup-remove': [],
}

/** The keys a lock row's code check reads, by row id (rule-locks/locks.ts WHEN). */
export const LOCK_KEYS: Record<string, string[]> = {
  'git-history': ['repos.history'],
  'rm-brain': ['repos.history'],
  'rm-brain-md': ['repos.history'],
  'shared-repo-discard': ['repos.shared'],
  'mod-remove': ['gate.mods.marketplace'],
  'marketplace-drop': ['gate.mods.marketplaceFile'],
  'strategy-edit': ['gate.strategyFiles'],
  'strategy-bash': ['gate.strategyFiles'],
  'eng-edit': ['repos.readOnly'],
  'eng-bash': ['repos.readOnly'],
  'eng-gh': ['gate.engRepos'],
  'prod-aws': ['gate.prodWords'],
  'prod-cluster': ['gate.prodWords'],
  'personal-data-delete': ['private.personalData|private.personalDataWords'],
  'cpu-priority-only': ['gate.cpuCap'],
  'stage-all': ['repos.history'],
  'hub-index-edit': ['generatedFiles', 'gate.hub.source'],
  'hub-index-bash': ['generatedFiles', 'gate.hub.source'],
  'hub-button-script': ['gate.hub.addButton'],
  'hub-workflow-new': ['generatedFiles'],
  'hub-workflow-bash': ['generatedFiles'],
  'pull-batch-git': ['gate.pullBatch'],
  'staging-write': ['repos.codeStaging'],
  'staging-bash': ['repos.codeStaging', 'gate.staging.exempt'],
  'review-channel': ['gate.closedChannels'],
}

function at(config: Config, path: string): unknown {
  let cur: unknown = config
  for (const part of path.split('.')) {
    if (!cur || typeof cur !== 'object' || Array.isArray(cur)) return undefined
    cur = (cur as Record<string, unknown>)[part]
  }
  return cur
}

/** True when a config value is set: a string with no <placeholder>, a list or object with an entry. */
export function isSet(v: unknown): boolean {
  if (typeof v === 'string') return v.trim() !== '' && !/^<[^>]*>$/.test(v.trim())
  if (typeof v === 'number' || typeof v === 'boolean') return true
  if (Array.isArray(v)) return v.some(isSet)
  if (v && typeof v === 'object') return Object.values(v).some(isSet)
  return false
}

const has = (config: Config, key: string) => key.split('|').some(k => isSet(at(config, k)))

export type Status = { id: string; on: boolean; missing: string[]; rule: string | undefined; kind: 'lock' | 'check' }

/** Every gate check, on or off for this config, with the keys it misses and its rule home. */
export function gateStatus(config: Config): Status[] {
  const ruleOf = (id: string) => {
    const r = at(config, `checks.${id}`)
    const rule = r && typeof r === 'object' ? (r as Record<string, unknown>).rule : undefined
    return typeof rule === 'string' && rule.trim() ? rule.trim() : undefined
  }
  const out: Status[] = []
  for (const [id, keys] of Object.entries(GATE_CHECKS)) {
    const missing = keys.filter(k => !has(config, k))
    out.push({ id, on: missing.length === 0, missing, rule: ruleOf(id), kind: 'check' })
  }
  const machines = at(config, 'machines')
  for (const key of machines && typeof machines === 'object' ? Object.keys(machines) : []) out.push({ id: `machine-${key}`, on: true, missing: [], rule: ruleOf(`machine-${key}`), kind: 'check' })
  const locks = Array.isArray(config.locks) ? config.locks : []
  for (const row of locks) {
    const r = (row ?? {}) as Record<string, unknown>
    const id = typeof r.id === 'string' ? r.id : ''
    if (!id) continue
    const missing = (LOCK_KEYS[id] ?? []).filter(k => !has(config, k))
    if (typeof r.tool !== 'string' && typeof r.bash !== 'string') missing.push(`locks.${id}.tool`)
    out.push({ id, on: missing.length === 0, missing, rule: ruleOf(id) ?? (typeof r.rule === 'string' ? `(row) ${r.rule}` : undefined), kind: 'lock' })
  }
  return out
}
