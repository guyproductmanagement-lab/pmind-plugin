import { expect, mock, test } from 'claude-code/testing'
import type { On, PromptOrigin, RenderElement } from 'claude-code'
import type { Engine } from 'claude-code/testing'

import { clockTime } from './register'

const SURFACES = ['terminal', 'desktop'] as const
// 09:05 local time, whatever zone the test runs in.
const SENT = new Date(2026, 9, 28, 9, 5).getTime()

const userRow = (text: string, origin: PromptOrigin, requestId = 'u1') =>
  ({
    plugin: 'my-messages',
    component: 'UserMessage',
    requestId,
    props: { text, origin, isExpanded: false },
  }) as const

/** The engine beneath the plugin: its own rows are one Text each. */
function engine(on: On, toolIds: string[] = []) {
  mock.clock(on, { now: SENT })
  mock.session(on)
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.call', (_, e) => {
    toolIds.push(e.tool_use_id)

    return { result: {} }
  })
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>{`engine ${e.component}`}</Text>
  })
}

const start = ($: Engine) =>
  $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

const typed = ($: Engine, text: string, uuid: string) =>
  $.session.append({
    message: { type: 'user', role: 'user', content: [{ type: 'text', text }] },
    door: 'prompt',
    origin: { kind: 'composer' },
    uuid,
  })

function isFrame(tree: RenderElement): boolean {
  return (
    tree.type === 'Box' &&
    (tree.props as { borderStyle?: string }).borderStyle === 'round' &&
    (tree.props as { borderColor?: string }).borderColor === 'claude'
  )
}

test('clock time is local HH:MM', () => {
  expect(clockTime(SENT)).toBe('09:05')
})

test('a prompt the person typed gets a frame and the time it was sent', async ($, on) => {
  engine(on)
  await start($)
  await typed($, 'check the deck', 'u1')
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      ...userRow('check the deck', { kind: 'composer' }),
      surface,
    })
    expect(isFrame(await ui.drawn())).toBe(true)
    expect((await ui.find({ type: 'Text', text: /engine/ }))?.text).toBe(
      'engine UserMessage',
    )
    expect((await ui.find({ type: 'Text', text: /^\d\d:\d\d$/ }))?.text).toBe(
      '09:05',
    )
    await ui.unmount()
  }
})

test('a row drawn under another id still finds its time by text', async ($, on) => {
  engine(on)
  await start($)
  await typed($, 'ship it', 'stored-id')
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      ...userRow('ship it', { kind: 'composer' }, 'drawn-id'),
      surface,
    })
    expect((await ui.find({ type: 'Text', text: /^\d\d:\d\d$/ }))?.text).toBe(
      '09:05',
    )
    await ui.unmount()
  }
})

test('a prompt from before the mod loaded is framed without a time', async ($, on) => {
  engine(on)
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      ...userRow('old prompt', { kind: 'composer' }, 'old'),
      surface,
    })
    expect(isFrame(await ui.drawn())).toBe(true)
    expect(await ui.find({ type: 'Text', text: /^\d\d:\d\d$/ })).toBeUndefined()
    await ui.unmount()
  }
})

test('a task notification is left as the engine draws it', async ($, on) => {
  engine(on)
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      plugin: 'my-messages',
      component: 'UserMessage',
      requestId: 'n1',
      props: {
        text: 'Agent finished',
        origin: { kind: 'task-notification' },
        isExpanded: false,
        task: { id: 't1', status: 'completed', durationMs: 1000 },
      },
      surface,
    })
    const tree = await ui.drawn()
    expect(isFrame(tree)).toBe(false)
    expect(tree).toMatchObject({ type: 'Text' })
    await ui.unmount()
  }
})

test('an assistant reply is left as the engine draws it', async ($, on) => {
  engine(on)
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      plugin: 'my-messages',
      component: 'AssistantMessage',
      requestId: 'a1',
      props: { text: 'Done.', isFirstOfReply: true },
      surface,
    })
    const tree = await ui.drawn()
    expect(isFrame(tree)).toBe(false)
    expect(tree).toMatchObject({ type: 'Text' })
    await ui.unmount()
  }
})

test('a peer message is left as the engine draws it', async ($, on) => {
  engine(on)
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      ...userRow('from the other session', { kind: 'peer' }, 'p1'),
      surface,
    })
    expect(isFrame(await ui.drawn())).toBe(false)
    await ui.unmount()
  }
})

test('an AskUserQuestion answer gets a frame and the time', async ($, on) => {
  const ids: string[] = []
  engine(on, ids)
  await start($)
  await $.tool.call({
    tool: 'AskUserQuestion',
    questions: [
      {
        question: 'Which deck?',
        header: 'Deck',
        multiSelect: false,
        options: [
          { label: 'A', description: 'cycle deck' },
          { label: 'B', description: 'board deck' },
        ],
      },
    ],
  } as Parameters<Engine['tool']['call']>[0])
  const id = ids[0] ?? ''
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      plugin: 'my-messages',
      component: 'ToolResult',
      requestId: id,
      props: { tool_use_id: id, tool: 'AskUserQuestion', output: {}, isErrored: false },
      surface,
    })
    expect(isFrame(await ui.drawn())).toBe(true)
    expect((await ui.find({ type: 'Text', text: /^\d\d:\d\d$/ }))?.text).toBe(
      '09:05',
    )
    await ui.unmount()
  }
})

test('another tool result is left as the engine draws it', async ($, on) => {
  engine(on)
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({
      plugin: 'my-messages',
      component: 'ToolResult',
      requestId: 'b1',
      props: { tool_use_id: 'b1', tool: 'Bash', output: {}, isErrored: false },
      surface,
    })
    expect(isFrame(await ui.drawn())).toBe(false)
    await ui.unmount()
  }
})
