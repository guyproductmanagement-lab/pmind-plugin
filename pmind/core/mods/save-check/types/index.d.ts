export type SaveCheckRepo = {
  name: string
  path: string
  unsaved: number
  unpushed: number
  files: string[]
}

export type SaveCheckState = {
  /** False before the first check, and when git could not run. */
  isKnown: boolean
  repos: SaveCheckRepo[]
}

declare module 'claude-code' {
  interface PluginState {
    'save-check': {
      status: Shaped<SaveCheckState>
    }
  }
}
