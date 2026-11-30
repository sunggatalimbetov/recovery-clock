# Pre-registration

**Status: not yet written.** This file is completed and merged in phase 3, before either test runs ([ADR 0006](docs/adr/0006-preregistered-questions.md)). Once merged it is never edited; corrections go in a dated addendum below.

## Question 1: does recovery debt matter?

Does team recovery debt after a loss predict shots or box entries conceded, beyond where the ball was lost?

To fix before running: outcome and time horizon, the debt measure (which k in the team clock), the baseline model, the data and split, the metric, the confidence-interval method, and the pass mark.

## Question 2: is it a player trait?

Is player recovery debt stable across matches, beyond role, block depth and possession?

To fix before running: unit, minimum events per unit, the controls, the reliability statistic, the data and split, the confidence-interval method, and the pass mark.

Known before writing: on the 14 check matches the prototype's first-half versus second-half reliability was r = 0.42 [0.27, 0.56], and on build r = -0.03. That split has been seen, so it cannot be the test. The test must use a design not yet run, for example match-to-match agreement with the controls above.

## What happens on a fail

- Question 1 fails: the README calls the tool a hindsight video-room tool, not a danger predictor.
- Question 2 fails: only team clocks are shown; players are never ranked.
