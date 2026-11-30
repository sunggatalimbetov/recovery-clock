# Pre-registration

**Status: registered 1 Dec 2026, approved by the author choice by choice, before either test ran.** Once merged it is never edited; corrections go in a dated addendum below ([ADR 0006](docs/adr/0006-preregistered-questions.md)). Both tests run once, with the numbers locked in [ADR 0011](docs/adr/0011-phase-2-lock.md): `a = 5.0 m/s^2`, rival `5.5 m/s`, top speed `7.9 m/s`.

Known before writing: on the 6 build matches, missed recoveries did not predict danger (`docs/PROOF.md`, killed idea K8). Player debt split-half reliability was r = -0.03 on build and r = 0.42 [0.27, 0.56] on the 14 check matches. Those split-half numbers have been seen, so they are not the test.

Sample sizes seen on build only, to judge power: 726 losses where the window lasts at least 3 s, of which 83 (11%) led to a shot or box entry within 15 s; 71 player-matches with at least 5 feasible recoveries seen at both moments.

## Question 1: does recovery debt matter?

Does team recovery debt after a loss predict shots or box entries conceded, beyond where the ball was lost?

- **Data.** The 14 check matches only. The build matches already gave K8.
- **Unit.** One possession loss whose window lasts at least 3 s (the regaining team keeps the ball that long). Losses with no defender caught upfield count, with debt 0.
- **Debt measure.** Missed recoveries at 3 s: the number of the losing team's outfield defenders caught upfield whose possible time is at most 3 s and whose actual time is later than 3 s or never. Guessed defenders count; the share guessed is reported.
- **Outcome.** 1 if the regaining team has a player possession that ends in a shot or ends in the penalty area, starting from the loss up to 15 s after it and before the losing team's next possession; else 0.
- **Baseline model.** Logistic regression of the outcome on where the ball was lost: goal-ward distance from the ball to the losing team's goal line, absolute lateral position, and the number of the losing team's outfield players caught upfield.
- **Test model.** The baseline plus the debt measure.
- **Statistic.** Odds ratio per extra missed recovery, with a 95% interval from a match-cluster bootstrap (2,000 resamples of matches, seed 20261201).
- **Pass mark.** The odds ratio is above 1 and the interval's lower end is above 1.
- **Also reported, not part of the pass mark.** Change in out-of-sample log loss and AUC under leave-one-match-out.

## Question 2: is it a player trait?

Is player recovery debt stable across matches, beyond role, block depth and possession?

- **Data.** All 20 matches. Match-to-match agreement has not been run on any of them.
- **Records.** Feasible recoveries (possible time inside the window) seen at both moments ([ADR 0007](docs/adr/0007-seen-or-guessed.md)).
- **Debt.** `min(actual time, window end) - possible time`, in seconds.
- **Controls.** Fitted on all records at once by least squares, debt on: role group from the lineup (centre back, full back, defensive midfield, central or attacking midfield, winger, forward), required distance at the loss, the team's block depth (`last_defensive_line_x_start` of the regaining possession, goal-ward), and the losing team's share of possessions in that match. The residual is the controlled debt.
- **Unit.** Player-match: the mean controlled debt over at least 5 records. Players with at least 2 qualifying matches enter the test.
- **Statistic.** Intraclass correlation ICC(1) across matches, with a 95% interval from a player-cluster bootstrap (2,000 resamples of players, seed 20261201).
- **Pass mark.** The interval's lower end is above 0.

## What happens on a fail

- Question 1 fails: the README calls the tool a hindsight video-room tool, not a danger predictor.
- Question 2 fails: only team clocks are shown; players are never ranked.

## Addenda

None.
