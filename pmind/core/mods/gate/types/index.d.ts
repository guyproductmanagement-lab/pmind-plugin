// Local page keys (scheme://host:port/path, no query or hash) this session
// has opened, main thread and subagents together.
export type Opened = string[]
// True once one of the owner's main-thread prompts this session asked about PM
// self-improvement; unset before.
export type SelfOpen = boolean
// Whether the owner's latest main-thread prompt has an open, show or look word;
// unset before their first prompt.
export type OpenAsked = boolean
// Build go state for this session: 'go' after the owner's go word, 'stop' after
// their good enough, unset before either (was build-gate's).
export type Go = 'go' | 'stop'
// The calls this session the gate asked the owner about (decide.ts askKey), newest last: the
// PermissionRequest decider keeps exactly these for the owner.
export type Asked = string[]
// True once the owner approved one Google Sheets write this session, or their prompt named a sheet with a
// go word: the sheets-write ask then steps aside.
export type SheetsYes = boolean
// The writeGates.ask connector prefixes the owner said yes to this session (the send door's write-yes).
export type WriteYes = string[]
// True from an owner's prompt that says "publish anyway" (or send, post, ship, share) until the next
// prompt or the one publish it lets past the meta-scan blocks.
export type PublishAnyway = boolean

declare module 'claude-code' {
  interface PluginState {
    // The gate plugin's state: open-guards (rule-locks), build-gate's go, the decider's asked set,
    // the sheets yes, the write yes and the publish-anyway pass.
    gate: { opened: Opened; selfOpen: SelfOpen; openAsked: OpenAsked; go: Go; asked: Asked; sheetsYes: SheetsYes; writeYes: WriteYes; publishAnyway: PublishAnyway }
  }
}
