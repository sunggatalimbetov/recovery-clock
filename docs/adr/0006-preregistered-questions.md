# 0006: Pre-registered open questions

Status: accepted, 30 Nov 2026. The question 2 consequence is narrowed by [ADR 0014](0014-players-in-one-moment.md).

## Decision

Two open questions are tested once, after their exact method is merged in `PREREG.md`:

1. Does team recovery debt predict shots or box entries conceded, beyond where the ball was lost?
2. Is player recovery debt stable across matches, beyond role, block depth and possession?

Each result is reported as it comes. If question 1 fails, the README calls the tool a hindsight video-room tool, not a danger predictor. If question 2 fails, only team clocks are shown and players are never ranked (narrowed by ADR 0014).

## Consequences

The prototype's killed idea K8 (missed recoveries did not predict danger on build) makes a null on question 1 likely. We accept that.
