# Pre-registration

**Status: not yet written.** This file is completed and merged in phase 3, before either test runs ([ADR 0006](docs/adr/0006-preregistered-questions.md)). Once merged it is never edited; corrections go in a dated addendum below.

## Question 1: does recovery debt matter?

Does team recovery debt after a loss predict shots or box entries conceded, beyond where the ball was lost?

To fix before running: outcome and time horizon, the debt measure (which k in the team clock), the baseline model, the data and split, the metric, the confidence-interval method, and the pass mark.

## Question 2: is it a player trait?

Is player recovery debt stable across matches, beyond role, block depth and possession?

To fix before running: unit, minimum events per unit, the controls, the reliability statistic, the data and split, the confidence-interval method, and the pass mark.

## What happens on a fail

- Question 1 fails: the README calls the tool a hindsight video-room tool, not a danger predictor.
- Question 2 fails: only team clocks are shown; players are never ranked.
