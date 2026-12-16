import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import { brainRoots, isLiveDraftsPath, PATH_RULES } from '../../hooks/brain-guard/paths'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

// brain-guard's one table of path rules (paths.ts): each rule covers its sample path and not its
// near miss, under the Mac and the Windows brain root alike.
const HOME = '/Users/user'
const ROOTS = brainRoots(HOME)

test('every path rule covers its sample and not its near miss, on each brain root', () => {
  expect(PATH_RULES.length).toBe(12)
  for (const r of PATH_RULES)
    for (const root of [`${HOME}/Projects/team-brain`, 'E:/repos/team-brain']) {
      expect([r.rule, r.covers(`${root}/${r.sample}`, ROOTS, HOME)]).toEqual([r.rule, true])
      expect([r.rule, r.covers(`${root}/${r.nearMiss}`, ROOTS, HOME)]).toEqual([r.rule, false])
    }
})

// Hard blocks only for sends, writes and private files. Only the frozen source/ archive,
// append-only notes, private data in shared data files and the script-built done log deny;
// every other rule warns.
test('only source-preserved, notes-append-only, shared-data-files and done-log-by-script deny', () => {
  expect(PATH_RULES.filter(r => /\bdenies\b/.test(r.does)).map(r => r.rule).sort()).toEqual(['done-log-by-script', 'notes-append-only', 'shared-data-files', 'source-preserved'])
})

test('every former mod has its rows', () => {
  const mods = new Set(PATH_RULES.map(r => r.module))
  expect([...mods].sort()).toEqual(['archive-check', 'data-handoff', 'done-log', 'index-guard', 'notes-append', 'schema-check', 'source-links'])
})

test('live drafts links: drafts/ yes; archive/drafts/ and drafts-archive/ no', () => {
  expect(isLiveDraftsPath('../../drafts/2026-11-01-x.md')).toBe(true)
  expect(isLiveDraftsPath('../../archive/drafts/2026-11/2026-11-01-x.md')).toBe(false)
  expect(isLiveDraftsPath('../../drafts-archive/2026-11-01-x.md')).toBe(false)
  expect(isLiveDraftsPath('knowledge/x.md')).toBe(false)
})
