# Proof

**Status: locked 30 Nov 2026 (phase 2).** Sections 2 to 4 describe the phase 2 model and its numbers on the 6 build matches: `a = 5.0 m/s^2`, rival speed `5.5 m/s`, top speed `7.9 m/s` ([ADR 0011](adr/0011-phase-2-lock.md)). These numbers do not change after any check-match result. Sections 5 and 6 were rerun in this repo in phase 4, section 6 with the locked numbers. Sections 7 and 9 come from the frozen exploration prototype (freeze `8de6b1c4`) and are kept as history. Section 8 sums up what the evidence shows and does not show. Section 10 holds the pre-registered results and section 11 the locked bound on the check matches.

**Data:** SkillCorner open data at commit `4340d274572876239c154c90bc507a9b3250a656`. `mise run fetch-data <folder>` downloads the 20 matches into `<folder>/build` (the 6 build matches) and `<folder>/check` (the other 14 of SkillCorner's 20 open matches), split as in [ADR 0005](adr/0005-calibrate-then-lock.md). In the commands below, `<build-data>` is `<folder>/build` and `<the 14 check matches>` is `<folder>/check`.

## 1. The question

When a team loses the ball, which of its players caught upfield could have been back goal-side of the ball in time, and how many seconds did each one give away? This is the video-room question after a counter. No open tool answers it from tracking data (section 5).

## 2. Model

Work in a goal-ward coordinate: `g` grows towards the losing team's own goal. For defender `i` after a loss at `t = 0`:

- `g_i(t)` is his smoothed position: a centred 0.5 s mean, so his position at the loss, `g_i(0)`, uses frames after the loss (half the window: 0.2 s at 10 fps). `u_i = g_i'(0)` is his start velocity: backward difference over 0.2 s of positions averaged over the previous 0.5 s, so the start velocity uses no frame after the loss.
- `b(t)` is the ball's goal-ward position along the real ball path (hindsight), `m = 1 m` the goal-side margin.
- Goal-side at `t` means `g_i(t) >= b(t) + m`. Required displacement: `R_i(t) = b(t) + m - g_i(0)`.

Assumptions:

- A1 (acceleration): `g_i''(t) <= a` with `a = 5.0 m/s^2` (calibrated on build data, section 3).
- A2 (speed): `g_i'(t) <= v_i`, where `v_i` is one shared top speed, `max_speed = 7.9 m/s` by default, unless the caller passes per-player values ([ADR 0004](adr/0004-shared-top-speed.md); the prototype used each player's season `psv99`). Let `w_i = max(v_i, u_i)`.

Envelope (bang-bang reachability):

```
D_i(t) = integral_0^t min(u_i + a s, w_i) ds
       = u_i t + a t^2 / 2                                  if t <= tau_i = (w_i - u_i) / a
       = u_i tau_i + a tau_i^2 / 2 + w_i (t - tau_i)        otherwise
```

Possible time `T*_i = min { t : D_i(t) >= R_i(t) }`. Actual time `T_i = min { t : g_i(t) >= b(t) + m }`, censored at the window end `H` (8 s, or earlier when the losing team wins the ball back). Recovery debt `delta_i = min(T_i, H) - T*_i`.

Properties (they hold whenever A1 and A2 hold; on real data A1 or A2 failed on 0.7% of build recoveries and 1.2% of check-match recoveries, so in practice the bound holds on about 99% of recoveries, not always):

- **Theorem 1 (bound).** Under A1 and A2, `T_i >= T*_i`. Proof: A1 and A2 give `g_i'(s) <= min(u_i + a s, w_i)`. Integrating gives `g_i(t) - g_i(0) <= D_i(t)`. At `t = T_i`, `g_i(t) - g_i(0) >= R_i(t)`, so `D_i(T_i) >= R_i(T_i)` and `T*_i <= T_i`. The proof holds on any sample grid because `T*` and `T` are evaluated on the same grid.
- **Theorem 2 (never looser than the textbook bound).** `D_i(t) <= w_i t`, so `T*_i >= T^top_i`, the "distance over top speed" time.
- **Theorem 3 (team clock).** For every `k`, the k-th actual recovery time is at or after the k-th possible one, and `N_actual(t) <= N_possible(t)` for every `t` (order statistics are monotone).
- Monotone: `D_i` is non-decreasing in `a` and in `v_i`. Invariant: a common shift of player and ball leaves every time unchanged.

Property-based tests (hypothesis, `tests/test_envelope_properties.py`, `tests/test_team_clock.py`) check Theorems 1 to 3, the monotonicity, the invariance and continuity at `tau_i`, on random runs that respect A1 and A2 (always including the flat-out run, and starts up to 1.5 times top speed) and on random ball paths. The two files hold 11 tests: 9 property tests on random inputs and 2 fixed examples (continuity at `tau_i`, team-clock steps); 2 of the property tests cover the time-to-intercept rival. All pass.

Limits: the model is one-dimensional along the goal axis. Lateral motion can only make getting back harder, so the bound stays valid but can be loose. The ball path is the real one, so the clock is a hindsight tool, not a forecast.

## 3. Calibration and the honest rival

The rival is the simplest common-sense method: "a player gets back at a constant speed". Its one parameter (the speed) and the envelope's one parameter (`a`) are set on build data by the same rule: the tightest value whose violation rate (`T_i < bound`) stays at or under 1% (`uv run recovery-clock-calibrate --data-dir <build-data> --out out/calibration`). Each grid is swept on its own, the other parameter at its default. That gives `a = 5.0 m/s^2` and rival speed `5.5 m/s`. A second rival, distance over top speed, needs no calibration and is always valid, but it is loose.

Calibration grids (build, 595 achieved recoveries, 30 Nov 2026):

| a (m/s^2) | envelope violations | envelope mean slack (s) |
|---|---|---|
| 4.0 | 0.022 | 1.36 |
| 4.5 | 0.013 | 1.45 |
| **5.0** | **0.007** | **1.52** |
| 5.5 | 0.005 | 1.58 |
| 6.0 | 0.002 | 1.63 |

| rival speed (m/s) | rival violations | rival mean slack (s) |
|---|---|---|
| 4.5 | 0.030 | 1.57 |
| 5.0 | 0.017 | 1.74 |
| **5.5** | **0.007** | **1.88** |
| 6.0 | 0.000 | 1.99 |

A third rival is unravelsports `time_to_intercept` (1.2.1) in one goal-ward direction: the player keeps his start speed during the reaction time, pays a turning cost (his speed in seconds if he is running away from goal, none otherwise), then runs at the shared top speed ([ADR 0013](adr/0013-time-to-intercept-rival-lock.md)). Its reaction time was swept on build the same way, 0 to 2 s in 0.05 s steps. **No value meets the 1% rule:** 0 s gives 14.5% violations (mean slack 1.41 s), 0.15 s gives 17.0%, 2 s gives 61.3%. Every miss at 0 s is a defender running away from goal at the loss; the turning cost charges a defender jogging upfield at 2.8 m/s 2.8 s just to turn. It is locked at 0 s, the value closest to the rule, and reported as failing it. An earlier, simpler version (stand still for the reaction time, then top speed; ADR 0012, 0.15 s) was not the upstream formula and is superseded.

At the locked values both methods break on 0.7% of recoveries, so the tightness comparison in section 4 is at the same validity. The prototype used `a = 4.0`; with the past-only start velocity that value breaks on 2.2%, so it no longer meets the rule.

## 4. Evidence on build matches (`uv run recovery-clock-evaluate --data-dir <build-data> --out out/build`)

Phase 2 model, locked numbers, 30 Nov 2026.

- 6 matches, 1,821 defender-loss records (defender upfield of the ball at the loss), 595 achieved recoveries.
- Validity: envelope violations 0.7% [0.4, 0.9]; constant-speed rival 0.7% [0.2, 1.4]; top-speed bound 0.0%.
- Tightness, paired per recovery, match bootstrap 95% CI: the envelope is **0.37 s [0.31, 0.43]** tighter than the rival at the same validity, and **0.76 s [0.72, 0.79]** tighter than the top-speed bound. The prototype's 0.47 s included the look-ahead removed from the start velocity in phase 2.
- Theorem 2 on data: 0 breaches in 1,538 records. Theorem 3 on data: 0 order-statistic breaches in 275 losses.
- Seen or guessed (ADR 0007): of the achieved recoveries, 501 were seen at the loss and when he got back, with 0.8% envelope violations; 94 were guessed at one of the two moments, with 0.0%. Over all records, 825 of 1,821 are guessed at the loss or at the end, mostly defenders who never got back and were off camera at the window end.
- Descriptive: of 1,538 recoveries that were physically possible inside the window, 61% [58, 64] never happened; mean debt 2.9 s [2.7, 3.1]. Getting 3 players back took 1.79 s [1.49, 2.06] longer than possible when it happened, and never happened in 66% of those losses.
- **No evidence of a stable player trait on build:** first-half versus second-half split-half reliability is r = 0.01 [-0.28, 0.35] over 54 player-matches. The interval is wide, so this is underpowered rather than a negative. `PREREG.md` quotes the prototype's r = -0.03 on build. The two come from different models: the phase 2 changes (past-only start velocity, one shared top speed, `a = 5.0`) change every debt value. The pre-registered match-to-match test found no trait either: ICC 0.03 [-0.14, 0.19] (section 10).

## 5. The gap (`mise run gap-check <match folder>`, `scripts/gap_check.py`)

The script installs kloppy 3.19.1, databallpy 0.8.1, unravelsports 1.2.1 and floodlight 1.2.0 in a throwaway environment, never as dependencies of this tool, and searches every public function and class for recover, transition, goal-side, turnover, counter, reachability, envelope, intercept, pitch control, pressing, pressure and time-to. It also lists SkillCorner's own transition and counter-press labels in the match files. Run on 1 Dec 2026 on build match 1886347:

- kloppy (46 names): event-data labels such as `RecoveryEvent`, `InterceptionEvent`, `PressureEvent` and `CounterAttackQualifier` for StatsBomb, Opta, Wyscout and Impect feeds, plus one unrelated `Counter` helper. Its SkillCorner tracking keeps coordinates, distance and speed per player, with no detection flag.
- databallpy (15 names): pitch control (who reaches each pitch cell first) and a pressure model on the ball carrier.
- unravelsports (18 names): `PressingIntensity` and `time_to_intercept`, the time to reach a target: a turning cost, a reaction time with the start velocity kept, then top speed in a straight line. Pointed at a goal-side target in one direction it becomes the third rival (sections 3 and 11). It is the only relative, and it is not a valid bound for this question: players beat it on 14.4% of check-match recoveries (on build, every such miss was a defender running away from goal at the loss).
- floodlight: no matching names.
- SkillCorner's files label `transition` and `defending_transition` phases and `counter_press` engagements, but nothing on defenders who are not engaging the ball.

None of these gives, for each defender after a loss, a physical bound on when he could be goal-side of the moving ball.

## 6. Football moment (`recovery-clock-figure`, `recovery-clock-replay`)

Chosen on the build matches by rule: among losses followed by a shot or box entry inside the drawn window, the one with the most defenders seen at both moments who could have been back before the danger but were not. Match 2007721, 6:21: CC Mariners lose the ball; Auckland FC reach the box 7.8 s later. 8 of the 8 players caught upfield could have been back goal-side by then (1 off camera); 3 got there. Guessed players are grey and unnamed ([ADR 0007](adr/0007-seen-or-guessed.md)).

## 7. Killed ideas (build data, throwaway prototypes, not shipped)

Exploration history: these prototypes are not in this repo, so no command here reruns them.

| # | Idea | Evidence | Why it died |
|---|---|---|---|
| K1 | Rest-defence "race" model (arrival-time margins of defenders and attackers along the ball-goal line) predicting box entry or shot within 10 s of a regain | 842 regains, 73 positives. Leave-one-match-out logistic: ball position only AUC 0.798 / PR-AUC 0.387; rival (ball + players behind / ahead of the ball) 0.822 / 0.363; race variants 0.797 to 0.823 / 0.346 to 0.372; adding line height, space behind, central cover 0.819 / 0.391. SkillCorner EPV at the regain: 0.797 / 0.317, below raw distance to goal (0.803 / 0.415). | The state at the loss adds nothing beyond where the ball is lost. |
| K2 | Same features predicting metres gained by the counter in 10 s | R^2: ball 0.034, rival 0.048, +velocities 0.054, +runway 0.046; gradient boosting worse. | Counter progress is not predictable from the moment of loss. |
| K3 | Reaching the final third after a deep regain (677 regains, 21.6% positive) | ball 0.822, rival 0.833, all features 0.833 AUC. | No gain. |
| K4 | Same, measured 1.5 s after the loss | ball 0.815, all features 0.809. | No gain. |
| K5 | Return-to-shape dynamics towards learned block slots (slot = linear in ball position from block phases) | Slot fit error in blocks 8.3 to 10.6 m; shape error after losses only falls from 12.4 m to 10.3 m over 12 s; recovery metrics split-half r 0.10 to 0.36. | Slots too noisy to be an attractor. |
| K6 | Player "tracking back" effort (goal-ward speed, peak speed / psv99, turn time) | Residualised split-half r 0.45 to 0.68, but within-role r 0.29, correlates with HI distance out of possession (0.33) and psv99 (-0.28). | Mostly role and work rate, which SkillCorner already ships. |
| K7 | Team transition reaction (mean goal-ward speed, time to turn, pressers at 1.5 s) | Team split-half r between -0.03 and 0.23 (12 team-matches). Only state at the loss is stable: players behind the ball r 0.76, loss location r 0.65. | No stable team signal in the response. |
| K8 | Missed recoveries at 3 s as a danger predictor (outcome after 3 s, 726 losses, 65 positives) | ball 0.730, rival with players goal-side 0.721, +missed 0.717 AUC. | Danger follows the actual state, not the counterfactual. K8's outcome was measured after the 3 s mark (its exact definition went with the throwaway script); `PREREG.md` counts any shot or box entry within 15 s of the loss, and finds 83 positives in the same 726 losses. The gap is not broken down further. |
| K9 | Recovery debt as a player rating | split-half r -0.03 [-0.35, 0.34]. | No evidence of stability on build (underpowered); reopened as pre-registered question 2, which failed (section 10). |
| K10 | Counter-press success classifier | Not built. | Brief trap (xPress on engagements). |
| K11 | Rest-defence position optimiser | Not built. | Echo of the Cup 1.0 winner. |

## 8. What this does and does not show

On build data it shows a physically grounded, calibrated and tested lower bound on recovery time, valid at the same rate as a constant-speed rival and tighter than it. On the check matches the locked bound's violation rate was 1.23%, narrowly failing the 1% rule, against the constant-speed rival's 2.4%, and was 0.28 s tighter (section 11). Phase 2 removed the look-ahead from the start velocity; the gain on build is 0.37 s (section 4). The prototype's earlier check-match rate of 0.8% (section 9) is superseded. It does not show that recovery debt predicts danger or ranks players, and both pre-registered tests in section 10 failed their pass marks. On build data, none of the features we tried at the moment of a loss beat "where the ball was lost" for predicting the counter.

## 9. Check-match results (prior work: exploration verifier, 14 matches, run once; the locked model and its rivals are rerun on these matches in section 11)

Exploration history: these results used the prototype model with `a = 4.0 m/s^2`, before the phase 2 lock, and no command in this repo reruns them. The locked bound's validity on the check matches is in section 11.

Frozen command, run once on the 14 check matches: 1,631 achieved recoveries.

- Violations: envelope 0.8% [0.4, 1.2]; constant-speed rival (5.5 m/s) 2.4% [1.3, 3.5]. The rival did not transfer; the envelope did.
- Tightness: envelope 0.39 s [0.32, 0.45] tighter than the rival, 0.87 s [0.81, 0.92] tighter than the top-speed bound.
- Theorems on data: 0 dominance breaches in 4,048 records, 0 order-statistic breaches in 732 losses.

Verifier rivals (each calibrated on build by the same 1% rule; "oracle" re-tunes the rival on the check matches to the envelope's 0.8%):

| Rival | Envelope gain at build calibration (s) | Envelope gain vs oracle rival (s) |
|---|---|---|
| Constant speed | 0.39 [0.32, 0.45] | 0.62 [0.57, 0.68] |
| Reaction delay + own top speed (the verifier's simplification, not upstream `time_to_intercept`) | 0.70 [0.65, 0.75] | 0.70 [0.65, 0.75] |
| Reaction delay + constant speed | 0.40 [0.34, 0.46] | 0.60 [0.56, 0.66] |
| Envelope with past-only start velocity | 0.11 [0.10, 0.12] | 0.17 [0.15, 0.18] |
| Envelope with one league-median top speed | -0.05 [-0.05, -0.04] | -0.001 [-0.005, 0.004] |

Findings carried into phase 2: about 0.17 s of the tightness comes from the centred smoothing looking 0.25 s ahead; the player's own psv99 adds nothing; the time-level property test misses a 3% under-reach mutant; the bound is 99%-valid, not guaranteed (superseded by the measured rates in section 11). Player debt split-half reliability was r = 0.42 [0.27, 0.56] on the check matches (n = 138) against -0.03 on build; this was not pre-registered. The pre-registered match-to-match test on all 20 matches gave ICC 0.03 [-0.14, 0.19] (section 10).

## 10. Pre-registered results (1 Dec 2026, run once)

Method: `PREREG.md`, frozen before the run. Script: `recovery-clock-open-questions` at commit `9f8c0f8`, recorded in the PREREG addendum before it ran. Locked numbers from ADR 0011. Both questions fail their pass marks.

**Question 1: does recovery debt predict danger? No: pass mark failed.** 14 check matches, 1,867 losses with a window of at least 3 s (189 dropped by the code for a window under 2 s, 152 below 3 s), 200 followed by a shot or box entry within 15 s. 49% of the defender records in these losses are guessed at the loss or at the end.

- Odds ratio per extra missed recovery at 3 s, controlling for where the ball was lost and how many defenders were caught upfield: **0.75 [0.59, 0.91]** (match bootstrap, 0 of 2,000 draws failed). The pass mark needed the odds ratio and the whole interval above 1. The interval lies wholly below 1: more missed recoveries went with less danger.
- Untested reading, not part of the test: defenders may sprint back hardest when the counter is dangerous, so debt follows danger rather than causing it.
- Second untested reading, not part of the test: the odds ratio can fall below 1 partly by construction. Goal-side is measured against the real ball path (hindsight, section 2). On a fast counter the ball moves goal-ward quickly, so a defender's possible time is more often past 3 s, and he cannot count as a missed recovery. Fast counters may well be the dangerous ones, so they could show fewer missed recoveries for that reason alone.
- Leave-one-match-out, also not part of the test: AUC 0.772 without debt and 0.779 with it; log loss 0.291 and 0.288.

**Question 2: is recovery debt a player trait? No: pass mark failed.** All 20 matches, 3,284 feasible records seen at both moments (none dropped for controls), 186 player-matches from 71 players with at least 2 qualifying matches.

- Match-to-match ICC(1) of controlled debt: **0.03 [-0.14, 0.19]** (player bootstrap, 0 of 2,000 draws failed). The pass mark needed the interval above 0.

**What the claims become** ([ADR 0006](adr/0006-preregistered-questions.md)):

- The tool is a hindsight video-room tool: for one lost ball, who could have been back and when. It is not a danger predictor, and the README must not say or imply that debt causes or forecasts chances.
- No player is rated, scored or ranked across moments or matches, in the README, the figures, the video or the outputs. One moment may show what each seen player could have done and did. This narrows the pre-registered "only team clocks are shown" after the result, said openly in [ADR 0014](adr/0014-players-in-one-moment.md) and a PREREG addendum.
- The physics bound, its violation rate on build (0.7%) and its 0.37 s gain over the rival (section 4) are unaffected by these results.

## 11. Locked bound on the check matches (rule written 1 Dec 2026, before the run)

The locked model (ADR 0011: `a = 5.0 m/s^2`, rival `5.5 m/s`, top speed `7.9 m/s`) runs once on the 14 check matches with `uv run recovery-clock-evaluate --data-dir <the 14 check matches> --out out/check`, from the commit that adds this rule. Nothing is tuned.

- **Holds** if the envelope's violation rate is at most 0.01, unrounded: the share of achieved recoveries whose actual time is before the possible time, as `recovery-clock-evaluate` reports it (`methods.envelope.violation_rate.mean`). An achieved recovery with no possible time inside the window counts as a violation. The interval is reported and does not decide.
- **Above 0.01:** the "99%-valid" claim fails on the check matches, and the README states the measured rate instead. No recalibration, per ADR 0005.
- Also reported, with match-bootstrap intervals: the constant-speed rival's violation rate, the paired gain over the rival and over the top-speed bound, and the seen-versus-guessed split.

Result (run once, 1 Dec 2026, commit `e49302e`): **the 1% rule fails narrowly.**

- 14 check matches, 5,001 defender-loss records, 1,626 achieved recoveries.
- Envelope violations **1.23%** [0.6, 1.9] (deciding value 0.0123, above 0.01). The bound held on 98.8% of recoveries on matches it was never tuned on. The README (phase 6) will state this rate, not "99%-valid".
- Constant-speed rival violations 2.4% [1.3, 3.6], about twice the envelope's rate (the intervals overlap; no test on the difference was registered), and the envelope is **0.28 s [0.23, 0.34]** tighter.
- Top-speed bound: 0.0% violations; the envelope is 0.75 s [0.70, 0.80] tighter.
- Seen at both moments: 1.3% envelope violations (1,375); guessed: 0.8% (251).
- Theorem 2 on data: 0 breaches in 4,153 records. Theorem 3: 0 order-statistic breaches in 749 losses.
- Time-to-intercept rival (ADR 0013, reaction time 0 s locked on build before this measurement, run once at commit `ffa7394`): violations **14.4%** [12.0, 16.6], mean slack 1.40 s [1.27, 1.53], against the envelope's 1.2% and 1.49 s. Players beat it about twelve times as often as the envelope, which is 0.10 s [0.03, 0.17] looser on average. On build the misses all came from the turning cost, which makes the rival too late for defenders running upfield. The envelope is the only method near the 1% target that is also tighter than the constant-speed rival. The proof figure (`uv run recovery-clock-proof-figure --results <results.json> --out <png>`) shows all four methods.
- Superseded: the earlier reaction-delay rival (ADR 0012, stand still 0.15 s then top speed, run once at commit `0bca2ef`) gave 0.4% violations and 2.08 s slack. It was not the upstream formula.
- The evaluation report also prints a within-match split-half player reliability (r = 0.37). It is not pre-registered and is superseded by the registered match-to-match test in section 10 (ICC 0.03).

## 12. Off-ball run reachability (`recovery_clock.runreach`, [ADR 0015](adr/0015-unified-reachability-and-slices.md), [ADR 0016](adr/0016-runreach-lock.md))

The independent off-ball run slice answers the 2D physical counterfactual for every qualifying SkillCorner `off_ball_run` (`horizon >= 0.5 s`; critical frame is the linked targeted `passing_option` end frame when targeted, else run end): given each defender's smoothed 2D position and strictly past-only smoothed 2D velocity at run start, could any defender physically have reached within `3.0 m` of the runner at the critical frame?

It uses the shared `7.9 m/s` top speed default ([ADR 0004](adr/0004-shared-top-speed.md), not calibrated), `speed_margin = 0.0`, and the shared past-only velocity pipeline (`smoothing_seconds = 0.5 s`, `velocity_lag_seconds = 0.2 s`), with zero `psv99` dependency. Seven Hypothesis property tests (`tests/test_runreach_properties.py`) verify trajectory soundness, monotonicity in reaction delay, exact lens distance against dense boundary sampling and disc bounds, rigid-motion invariance, concentric-disc accuracy, exact reaction-budget optimality, and permutation invariance under exact budget ties.

### Build-only calibration (`uv run python scripts/runreach_calibrate.py --data-dir <build-data> --out out/runreach-calibration`)

Swept on the 6 build matches only (2,840 qualifying runs, 2,093 free runs, 31,240 defender-run pairs) across `max_acceleration in (5.0, 6.0, 7.0, 8.0)`, `velocity_margin in (0.0, 0.25, 0.5, 0.75, 1.0)`, and `position_margin in (0.1, 0.2, 0.3, 0.5)` (80 combinations). Pick rule: highest `unreachable_of_free` share among combinations with defender-pair violation rate `<= 0.01`, ties broken by smallest `(max_acceleration, velocity_margin, position_margin)`.

Locked before touching the 14 check matches ([ADR 0016](adr/0016-runreach-lock.md), commit `978a0c6`): **`max_acceleration = 5.0 m/s^2`, `velocity_margin = 0.25 m/s`, `position_margin = 0.1 m`**.

Top valid grid points on build (defender-pair violation rate `<= 0.01`):

| A (m/s^2) | e_v (m/s) | e_p (m) | pair soundness | pair violations | run soundness | unreachable of free |
|---|---|---|---|---|---|---|
| **5.0** | **0.25** | **0.1** | **0.9908** | **0.0092** | **0.9151** | **0.2083** |
| 5.0 | 0.25 | 0.2 | 0.9922 | 0.0078 | 0.9257 | 0.2050 |
| 5.0 | 0.00 | 0.5 | 0.9932 | 0.0069 | 0.9335 | 0.2016 |
| 5.0 | 0.25 | 0.3 | 0.9933 | 0.0067 | 0.9352 | 0.1973 |
| 5.0 | 0.50 | 0.1 | 0.9935 | 0.0065 | 0.9380 | 0.1954 |

### Build evaluation (`uv run python scripts/runreach_evaluate.py --data-dir <build-data> --out out/runreach-build`)

6 matches, 3,072 runs (2,840 judged; 232 dropped: 220 horizon too short, 12 too few defenders; 747 tracked, 436 unreachable, 1,657 coachable; 2,093 free runs):

- Soundness: defender-pair soundness **99.08%** (0.92% violations), tracked-run soundness **99.73%** [99.44%, 100.0%], all-defenders run soundness **91.51%** [90.47%, 92.59%]. Rivals' pair soundness: speed-only disc 99.94%, momentum-only drift disc 99.14%, 2D `unravelsports.time_to_intercept` (defaults 0.7 s, 12.0 m/s) 83.47%.
- Unreachable share of free runs: lens **20.8%** [18.7%, 22.7%] versus speed-only disc **9.6%** [7.8%, 11.2%] (paired gain **+11.3 pp** [10.0, 12.6]), momentum-only drift disc **19.0%** [17.0%, 21.0%] (paired gain **+1.9 pp** [1.2, 2.7]), and 2D `time_to_intercept` **37.9%** [35.4%, 40.1%] (at 16.5% pair violations).
- SkillCorner nearest-defender-at-run-start baseline (1,657 coachable runs): nearest defender is not best-placed on **49.5%** [47.4%, 51.5%], cannot physically reach on **5.9%** [4.8%, 7.1%], and gives away **+0.45 s** [0.41, 0.48] reaction budget when both reach (`n = 1,559`).
- Property checks on build: **0** monotonicity breaches, **0** speed-disc dominance breaches, **0** drift-disc dominance breaches.

### Held-out check evaluation (`uv run python scripts/runreach_evaluate.py --data-dir <the 14 check matches> --out out/runreach-check`)

Run once on the 14 held-out check matches on 2 Dec 2026 at locked commit `978a0c6` with zero tuning: 6,826 total runs (6,334 judged; 492 dropped: 450 horizon too short, 35 too few defenders, 7 runner missing; 1,610 tracked, 1,081 unreachable, 3,643 coachable; 4,724 free runs; 69,674 defender-run pairs).

- **Headline (`horizon >= 0.5 s`):**
  - Soundness: defender-pair soundness **98.92%** (1.08% violations, narrowly above the 1% build target; holds on about 99% of defender-run pairs), tracked-run soundness **99.88%** [99.69%, 100.0%] (1,608 of 1,610 tracked runs had a reaching defender), all-defenders run soundness **90.45%** [89.60%, 91.27%]. Rivals' pair soundness: speed-only disc **99.94%**, momentum-only drift disc **98.98%**, 2D `unravelsports.time_to_intercept` **82.30%** (17.7% pair violations).
  - Unreachable share of free runs (`n = 4,724`): lens **22.9%** [21.1%, 24.9%] versus speed-only disc **10.7%** [9.0%, 12.7%] (paired gain **+12.2 pp** [10.9, 13.4]), momentum-only drift disc **21.4%** [19.7%, 23.3%] (paired gain **+1.5 pp** [1.2, 1.8]), and 2D `time_to_intercept` **40.3%** [38.3%, 42.7%] (at 17.7% pair violations).
  - SkillCorner nearest-defender-at-run-start baseline (`n = 3,643` coachable runs): nearest defender is not best-placed on **45.8%** [44.2%, 47.4%], cannot physically reach on **5.5%** [4.9%, 6.1%], and gives away **+0.41 s** [0.38, 0.43] reaction budget when both reach (`n = 3,441`).
  - Property checks on check matches: **0** monotonicity breaches, **0** speed-disc dominance breaches, **0** drift-disc dominance breaches.
- **Longer-horizon subset (`horizon >= 1.0 s`, `n = 5,508` runs, `4,137` free runs, `60,588` pairs):**
  - Defender-pair soundness **99.37%** (0.63% violations), tracked-run soundness **99.93%** [99.77%, 100.0%] (1,370 of 1,371).
  - Unreachable share of free runs: lens **16.7%** [15.0%, 18.7%] versus speed-only disc **8.1%** [6.4%, 10.1%] (paired gain **+8.6 pp** [7.5, 9.6]) and momentum-only drift disc **15.0%** [13.4%, 16.8%] (paired gain **+1.7 pp** [1.3, 2.1]).
  - Nearest defender not best-placed on **47.2%** [45.6%, 48.9%], cannot reach on **5.1%** [4.5%, 5.7%], paired budget gain **+0.43 s** [0.40, 0.45] (`n = 3,270`); 0 property-check breaches.
- **Seen-only breakdown (ADR 0007):**
  - All 11 defenders and runner seen at run start (`all_seen_at_start`, `n = 211` runs, `128` free runs, `2,321` pairs): pair soundness **99.10%** (0.90% violations), tracked-run soundness **100.0%** (83 of 83), unreachable share **21.9%** [16.7%, 25.8%] (paired gain **+13.3 pp** [9.6, 16.4] vs speed disc, **+0.8 pp** [0.0, 2.5] vs drift disc), nearest defender not best-placed on **46.0%** [36.9%, 58.0%] (`n = 100`), 0 property-check breaches.
  - Focal defender seen at both start and critical frame (`seen_at_both`, `n = 4,337` runs: `1,410` tracked, `2,907` coachable, `20` all-seen unreachable): pair soundness **99.14%**, tracked-run soundness **99.86%** (1,408 of 1,410), nearest defender not best-placed on **43.3%** [41.8%, 44.9%], cannot reach on **5.3%** [4.7%, 5.9%], paired budget gain **+0.35 s** [0.33, 0.38] (`n = 2,754`), 0 property-check breaches.
