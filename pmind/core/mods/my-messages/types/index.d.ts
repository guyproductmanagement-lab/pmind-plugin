declare module 'claude-code' {
  interface PluginState {
    'my-messages': {
      /** When a prompt row was stored, epoch ms, by the row's uuid. */
      sentAt: StateFamily<number>
      /** The same, by a hash of the prompt's text: the fallback lookup. */
      sentAtByText: StateFamily<number>
      /** When an AskUserQuestion call was answered, by tool_use_id. */
      answeredAt: StateFamily<number>
    }
  }
}

/** Epoch ms of a sent prompt or an answer. */
export type MyMessagesSentAt = number
