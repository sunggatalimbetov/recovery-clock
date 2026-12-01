# 0014: Players in one moment, never rated across moments

Status: accepted, 1 Dec 2026. Narrows the question 2 consequence in [ADR 0006](0006-preregistered-questions.md) and `PREREG.md`.

## Context

ADR 0006 and `PREREG.md` said that if question 2 failed, "only team clocks are shown; players are never ranked". Question 2 failed (ICC 0.03, `docs/PROOF.md` section 10). But [ADR 0008](0008-figures.md), accepted before the test ran, already planned a moment figure with each defender's "could be back" and "was back" times. The phase 4 moment figure and replay do that: they name each seen player in one moment, and the moment is picked by counting the seen players who could have been back before the danger but were not (phase 5 finding 5). The written promise and the planned figures disagreed from the start, unnoticed until the phase 5 review.

## Decision

The promise is narrowed, after the result, and said so openly:

- No player rating, score or ranking across moments or matches, anywhere: README, figures, video, outputs.
- One moment may show what each seen player could have done and did, with names. Guessed players stay grey and unnamed ([ADR 0007](0007-seen-or-guessed.md)).
- Picking a moment by a count of players in that moment is allowed; it ranks moments, not players.

Question 2 is the reason for the first rule: it found no evidence that debt is a stable player trait, so a per-player average would claim more than the data shows. A single moment is a description of what happened, which is what the video-room tool is for.

## Consequences

`PREREG.md` gets a dated addendum pointing here; its text is not edited. `docs/PROOF.md` section 10 states the narrowed rule. No figure or code changes. The moment is picked as the one with the most seen players who could have been back and were not, so the players named in it are shown at a bad moment for them; the README (phase 6) says how the moment was picked.
