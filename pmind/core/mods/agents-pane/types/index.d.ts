export type AgentsPaneStatus = 'running' | 'done' | 'failed'

export type AgentsPaneRow = {
  id: string
  type: string
  description: string
  status: AgentsPaneStatus
  startedAt: number
  endedAt?: number
}

/** One ranked line of the waiting list, config paths.waitingList (open-items.tsx). */
export type OpenItem = {
  /** The rank number as the file writes it ("0", "1", ...). */
  rank: string
  /** The item line after its number, byte for byte. */
  text: string
  /** The first YYYY-MM-DD in the item's `##` heading, or of an "Added
   *  YYYY-MM-DD" line above it in that section, if any. */
  added?: string
}

declare module 'claude-code' {
  interface PluginState {
    'agents-pane': {
      rows: Shaped<AgentsPaneRow[]>
      autoOpened: boolean
      openItems: Shaped<OpenItem[]>
      openItemsSource: string
    }
  }
}
