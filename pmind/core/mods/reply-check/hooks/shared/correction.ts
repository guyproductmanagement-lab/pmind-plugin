// Whether the owner's prompt reads like a correction. One copy: core/mods/shared/correction.ts, copied
// into each mod by core/scripts/sync_shared.py (it needs ./prompt.ts, which the sync copies with it).
//
// A correction turn: the owner's prompt corrects the model, repeats an earlier instruction, or
// overrides its output. These patterns are those three cases as words. Machine prompts never
// count. Code blocks and inline code are not the owner's words.
import { LEAD_REMINDERS, isMachinePrompt, isOwnerPrompt } from './prompt'

export { isMachinePrompt, isOwnerPrompt }

const CORRECTS =
  /^\s*(?:no+|nope|nono|not|wrong)\b|\b(?:wrong|incorrect|inaccurate|isn'?t accurate|not accurate|makes? no sense|irrelevant|really bad|fucked up|slop)\b/i
const REPEATS = /\bi (?:already |just )?(?:said|told you|asked (?:you|for)|mean|meant)\b|\byou keep\b|\bstill (?:not|isn'?t|aren'?t|doesn'?t|wrong|broken|missing|there)\b/i
const OVERRIDES =
  /\b(?:shouldn'?t|should be|should have|don'?t need|not (?:just|a|an|the|what|part|in|on|for|sending|only)|instead|stop|forget|why (?:would|did|do|are|is) you)\b/i

const ownerWords = (prompt: string): string =>
  prompt.replace(LEAD_REMINDERS, '').replace(/```[\s\S]*?```/g, ' ').replace(/`[^`\n]*`/g, ' ')

export function isCorrection(prompt: string | undefined): boolean {
  if (prompt === undefined || !isOwnerPrompt({ prompt })) return false
  const p = ownerWords(prompt)
  return CORRECTS.test(p) || REPEATS.test(p) || OVERRIDES.test(p)
}
