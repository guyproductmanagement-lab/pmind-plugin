// The question checks' AFK state for this session: true while the owner's latest prompt said
// "afk" or "just run".
export type Afk = boolean

declare module 'claude-code' {
  interface PluginState {
    'reply-check': { afk: Afk }
  }
}
