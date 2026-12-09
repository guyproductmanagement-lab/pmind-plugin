import { memberOf, read } from 'claude-code'
import type {
  EngineInterface,
  PromptOrigin,
  Register,
  RenderElement,
  RenderInput,
} from 'claude-code'

type $ = EngineInterface

/** The theme key the frame is drawn in: the person's accent. */
const FRAME_COLOR = 'claude'

const sentAt = { plugin: 'my-messages', key: 'sentAt' } as const
const sentAtByText = { plugin: 'my-messages', key: 'sentAtByText' } as const
const answeredAt = { plugin: 'my-messages', key: 'answeredAt' } as const

/** Rows the person typed themselves: at the terminal, or through Remote Control. */
export function isTypedByPerson(origin: PromptOrigin): boolean {
  return origin.kind === 'composer' || origin.kind === 'bridge'
}

/** Local wall-clock time, HH:MM. */
export function clockTime(ms: number): string {
  const d = new Date(ms)

  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

/** A short stable key for a prompt's text, whitespace-insensitive. */
export function textKey(text: string): string {
  const s = text.replace(/\s+/g, ' ').trim()
  let h = 5381
  for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0

  return `${s.length.toString(36)}-${h.toString(36)}`
}

/** The engine's row inside a round accent frame, the time dim at top right. */
async function framed(
  $: $,
  e: RenderInput,
  beneath: RenderElement,
  at: number | undefined,
) {
  const { Box, Text } = $.ui.resolve(e)

  return (
    <Box
      borderStyle="round"
      borderColor={FRAME_COLOR}
      paddingX={1}
      flexDirection="row"
    >
      <Box flexDirection="column" flexGrow={1} flexShrink={1}>
        {beneath}
      </Box>
      {at === undefined ? null : (
        <Box flexShrink={0} marginLeft={1}>
          <Text dimColor>{clockTime(at)}</Text>
        </Box>
      )}
    </Box>
  )
}

export const register: Register = on => {
  // Stamp the time each prompt the person typed is stored, by its row id (the id a
  // UserMessage row is drawn under) and by its text (in case it is not).
  on('session.append', { door: 'prompt' }, async ($, e, next) => {
    const stored = await next(e)
    if (!stored.uuid || e.agentId || e.message.isMeta) return stored
    if (!isTypedByPerson(e.origin as PromptOrigin)) return stored
    const at = await $.clock.now()
    const text = e.message.content
      .map(block => (block.type === 'text' ? block.text : ''))
      .join('')
    await $.state.set({ ...sentAt, id: stored.uuid }, at)
    if (text) await $.state.set({ ...sentAtByText, id: textKey(text) }, at)

    return stored
  }).catch(($, e, next) => next(e))

  // Stamp the time the person answered an AskUserQuestion.
  on('tool.call', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    const done = await next(e)
    if ('deny' in done && done.deny !== undefined) return done
    await $.state.set({ ...answeredAt, id: e.tool_use_id }, await $.clock.now())

    return done
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'UserMessage' }, async ($, e, next) => {
    const beneath = await next(e)
    if (!isTypedByPerson(e.props.origin) || e.props.task || e.props.from)
      return beneath
    const at =
      (await read($, memberOf(sentAt, e))) ??
      (await read($, { ...sentAtByText, id: textKey(e.props.text) }))

    return framed($, e, beneath, at)
  }).catch(($, e, next) => next(e))

  on(
    'ui.render',
    { component: 'ToolResult', props: { tool: 'AskUserQuestion' } },
    async ($, e, next) => {
      const beneath = await next(e)
      if (e.props.isErrored) return beneath
      const at = await read($, memberOf(answeredAt, e))

      return framed($, e, beneath, at)
    },
  ).catch(($, e, next) => next(e))
}
