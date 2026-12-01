# Pre-registration

**Status: registered 1 Dec 2026, approved by the author choice by choice, before either test ran.** Once merged it is never edited; corrections go in a dated addendum below ([ADR 0006](docs/adr/0006-preregistered-questions.md)). Both tests run once, with the numbers locked in [ADR 0011](docs/adr/0011-phase-2-lock.md): `a = 5.0 m/s^2`, rival `5.5 m/s`, top speed `7.9 m/s`.

Known before writing: on the 6 build matches, missed recoveries did not predict danger (`docs/PROOF.md`, killed idea K8). Player debt split-half reliability was r = -0.03 on build and r = 0.42 [0.27, 0.56] on the 14 check matches. Those split-half numbers have been seen, so they are not the test.

Sample sizes seen on build only, to judge power: 726 losses where the window lasts at least 3 s, of which 83 (11%) led to a shot or box entry within 15 s; 71 player-matches with at least 5 feasible recoveries seen at both moments.

## Question 1: does recovery debt matter?

Does team recovery debt after a loss predict shots or box entries conceded, beyond where the ball was lost?

- **Data.** The 14 check matches only. The build matches already gave K8.
- **Unit.** One possession loss found by the adapter, whose window lasts at least 3 s: `window_seconds >= 3.0`, where the window is the code's (from the loss to the earliest of 8 s, the losing team's next possession and the end of the tracking). A loss with a valid window and no defender caught upfield counts, with debt 0 and upfield count 0. Losses the code drops (no attack side, ball missing at the loss frame, window under 2 s) are excluded; their count is reported.
- **Debt measure.** Missed recoveries at 3 s: the number of that loss's records with `envelope_time <= 3.0` (not missing) and with `actual_time > 3.0` or missing. Guessed defenders count; the share of guessed records is reported. Defenders with a missing track or start speed produce no record, as in the code, and are not counted anywhere.
- **Outcome.** 1 if any `player_possession` row of the regaining team, in the same period, has `frame_start` at or after the loss frame, at most 15 s after it, and before the `frame_start` of the first losing-team `player_possession` row after the loss frame, and has `end_type == "shot"` or `penalty_area_end` equal to the boolean True (missing counts as False); else 0.
- **Baseline covariates.** At the loss frame: goal-ward distance in metres from the ball to the losing team's goal line (half the pitch length from the match metadata minus the ball's goal-ward x), absolute ball y in metres, and the number of records for that loss (outfield defenders caught upfield). Raw values, not scaled.
- **Models.** Unpenalised maximum-likelihood logistic regression with an intercept, fitted by Newton-Raphson (stop when the largest coefficient change is below 1e-8, at most 100 iterations). Baseline: the three covariates. Test model: the three covariates plus the debt measure.
- **Statistic.** The odds ratio `exp(debt coefficient)` of the test model fitted on all 14 matches. Its 95% interval is the 2.5th to 97.5th percentile over 2,000 match-cluster bootstrap resamples (14 matches drawn with replacement, `numpy.random.default_rng(20261201)`). A resample with no outcome events, no variation in debt, or a fit that does not converge is a failed draw. Draws continue until 2,000 valid resamples exist or 2,100 draws have been made; with fewer than 2,000 valid resamples the test is void, not passed. Failed draws are reported over total draws.
- **Pass mark.** The odds ratio and the interval's lower end are both above 1.
- **Also reported, not part of the pass mark.** AUC and log loss of both models on pooled leave-one-match-out predictions.

## Question 2: is it a player trait?

Is player recovery debt stable across matches, beyond role, block depth and possession?

- **Data.** All 20 matches. Match-to-match agreement has not been run on any of them.
- **Records.** Records with `envelope_time` not missing and at most `window_seconds` (feasible inside the window), seen at the loss and at the end ([ADR 0007](docs/adr/0007-seen-or-guessed.md)), with the code's windows of at least 2 s (no 3 s filter).
- **Debt.** `min(actual_time, window_seconds) - envelope_time`, with a missing `actual_time` treated as `window_seconds`.
- **Role group.** From the player's `player_role.acronym` in that match's metadata: CB, LCB, RCB are centre back; LB, RB, LWB, RWB are full back; DM, LDM, RDM are defensive midfield; CM, LCM, RCM, AM, LAM, RAM are central or attacking midfield; LW, RW, LM, RM are winger; CF, LF, RF, ST are forward. SUB marks unused substitutes, who have no tracking and so no records (checked on the 20 lineups: none of the 96 SUB entries played). Any other acronym is excluded and counted.
- **Block depth.** `last_defensive_line_x_start` of the regaining team's `player_possession` row that starts at the loss frame (the losing team's last line), used as given: SkillCorner reports it with the possessing team attacking towards positive x, so it is already goal-ward for the losing team. Checked on build match 1886347 only: it lies within 3 m of the losing team's deepest outfield player in 127 of 140 losses. The convention is not rechecked on the check matches.
- **Possession share.** The losing team's `player_possession` rows divided by all `player_possession` rows in that match.
- **Controls.** Records with any missing control (no regaining row at the loss frame, missing line, missing role group) are dropped before the fit; the count is reported. One ordinary least-squares fit with an intercept on all remaining records from all 20 matches, including players with fewer than 5 records in a match: debt on role group (dummies, centre back as reference), `required_start`, block depth and possession share. Main effects only. The residual is the controlled debt. The controls are not refitted inside the bootstrap.
- **Unit.** Player-match: the mean controlled debt over at least 5 records. A player is one SkillCorner `player_id` across matches. Players with at least 2 qualifying matches enter the test.
- **Statistic.** One-way ICC(1) with each player-match as one observation: `(MSB - MSW) / (MSB + (k0 - 1) MSW)`, with `k0 = (N - sum(n_i^2) / N) / (a - 1)` for `a` players, `n_i` matches per player and `N` player-matches. Negative values are kept. Its 95% interval is the 2.5th to 97.5th percentile over 2,000 player-cluster bootstrap resamples (players drawn with replacement, `numpy.random.default_rng(20261201)`, a redrawn player's matches kept together). A resample with fewer than 2 distinct players is a failed draw. Draws continue until 2,000 valid resamples exist or 2,100 draws have been made; with fewer than 2,000 valid resamples the test is void. Failed draws are reported over total draws.
- **Pass mark.** The interval's lower end is above 0.

## Process

The analysis script is written after this file is merged. It is committed and its commit hash is recorded in a dated addendum before it runs on the check matches. A crash may be fixed and rerun; the method above may not change, and a crash fix may not change which records or losses are included. Each test's result is written to `docs/PROOF.md` as it comes.

## What happens on a fail

- Question 1 fails: the README calls the tool a hindsight video-room tool, not a danger predictor.
- Question 2 fails: only team clocks are shown; players are never ranked.

## Addenda

### 1 Dec 2026: analysis script

The analysis script is `recovery-clock-open-questions` (`src/recovery_clock/open_questions_cli.py` and `src/recovery_clock/open_questions.py`) at commit `9f8c0f8d2e56eb7f7da949524e394014aa113fcc` (merge of PR #15). It has not run on the check matches. Question 1 ran on the 6 build matches as a dry run (not part of the test); question 2 ran on them with `--counts-only`. The single run uses this commit:

- Question 1: `--question 1 --data-dir <the 14 check matches>`
- Question 2: `--question 2 --data-dir <all 20 matches>`

### 1 Dec 2026: question 2 consequence narrowed after the result

Written after both tests ran. This loosens the consequence above: "Only team clocks are shown; players are never ranked" becomes: no player rating, score or ranking across moments or matches; one moment may show what each seen player could have done and did, with names. The moment figure planned before the test (ADR 0008) already did this. Reason and rules: [ADR 0014](docs/adr/0014-players-in-one-moment.md). The method and both results are unchanged.
