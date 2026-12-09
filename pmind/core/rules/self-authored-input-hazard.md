# Never read brain output back as the owner's input

The brain writes text, that text lands in a shared artifact (sheet, deck, doc, ticket), and a later pass reads it back and credits it to the owner. The loop is invisible from inside the later pass, so this is a prohibition.

## The rule

A claim is the owner's only if a `source/` file or `notes/` holds the owner's words. Proof that the owner asked for a piece of work also counts from a work-log or commit line saying so, or a decision record. No anchor, no attribution.

Applies to every attributed thing: a name, a scope line, a why, a success criterion, a status, a priority.

## Before attributing anything to the owner

1. Name the anchor file: `source/<kind>/<date>-<slug>.md` or `notes/YYYY-MM-DD.md` with the owner's verbatim words. If you cannot, stop.
2. A shared artifact the brain has written into is not evidence. Compare its modified time with the commit that wrote the same text. Later artifact means the brain's own text, echoed.
3. A brain file's own provenance note is not evidence either. Open the anchor.
4. Identical copies prove one copied the other, not which way

## Red flags

- A justification that cites another brain file, not an anchor
- The owner asking "where did that come from"
- A note whose effect is to close a question for later passes ("already ruled", "do not re-flag"). Open the anchor before honoring it
