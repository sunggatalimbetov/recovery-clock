# Proof

**Status: prototype.** Sections 1 to 8 are the frozen exploration prototype (freeze `8de6b1c4`), with numbers from the 6 build matches. Section 9 adds the check-match results from the exploration verifier. Phase 2 changes the model (past-only start velocity, one shared top speed, see `docs/PLAN.md`); this file is updated and the numbers re-locked then.

## 1. The question

When a team loses the ball, which of its players caught upfield could have been back goal-side of the ball in time, and how many seconds did each one give away? This is the video-room question after a counter. No open tool answers it from tracking data (section 5).

## 2. Model

Work in a goal-ward coordinate: `g` grows towards the losing team's own goal. For defender `i` after a loss at `t = 0`:

- `g_i(t)` is his smoothed position, `u_i = g_i'(0)` his goal-ward speed at the loss (backward difference over 0.2 s).
- `b(t)` is the ball's goal-ward position along the real ball path (hindsight), `m = 1 m` the goal-side margin.
- Goal-side at `t` means `g_i(t) >= b(t) + m`. Required displacement: `R_i(t) = b(t) + m - g_i(0)`.

Assumptions:

- A1 (acceleration): `g_i''(t) <= a` with `a = 4.0 m/s^2` (calibrated on build data, section 3).
- A2 (speed): `g_i'(t) <= v_i`, where `v_i` is one shared top speed, `max_speed = 7.9 m/s` by default, unless the caller passes per-player values ([ADR 0004](adr/0004-shared-top-speed.md); the prototype used each player's season `psv99`). Let `w_i = max(v_i, u_i)`.

Envelope (bang-bang reachability):

```
D_i(t) = integral_0^t min(u_i + a s, w_i) ds
       = u_i t + a t^2 / 2                                  if t <= tau_i = (w_i - u_i) / a
       = u_i tau_i + a tau_i^2 / 2 + w_i (t - tau_i)        otherwise
```

Possible time `T*_i = min { t : D_i(t) >= R_i(t) }`. Actual time `T_i = min { t : g_i(t) >= b(t) + m }`, censored at the window end `H` (8 s, or earlier when the losing team wins the ball back). Recovery debt `delta_i = min(T_i, H) - T*_i`.

Properties (they hold whenever A1 and A2 hold; on real data A1 or A2 failed in about 1% of recoveries, so in practice this is a 99%-valid bound, not a guarantee):

- **Theorem 1 (bound).** Under A1 and A2, `T_i >= T*_i`. Proof: A1 and A2 give `g_i'(s) <= min(u_i + a s, w_i)`. Integrating gives `g_i(t) - g_i(0) <= D_i(t)`. At `t = T_i`, `g_i(t) - g_i(0) >= R_i(t)`, so `D_i(T_i) >= R_i(T_i)` and `T*_i <= T_i`. The proof holds on any sample grid because `T*` and `T` are evaluated on the same grid.
- **Theorem 2 (never looser than the textbook bound).** `D_i(t) <= w_i t`, so `T*_i >= T^top_i`, the "distance over top speed" time.
- **Theorem 3 (team clock).** For every `k`, the k-th actual recovery time is at or after the k-th possible one, and `N_actual(t) <= N_possible(t)` for every `t` (order statistics are monotone).
- Monotone: `D_i` is non-decreasing in `a` and in `v_i`. Invariant: a common shift of player and ball leaves every time unchanged.

Property-based tests (hypothesis, `tests/test_envelope_properties.py`, `tests/test_team_clock.py`) check Theorems 1 to 3, the monotonicity, the invariance and continuity at `tau_i`, on random runs that respect A1 and A2 and on random ball paths. 15 tests pass.

Limits: the model is one-dimensional along the goal axis. Lateral motion can only make getting back harder, so the bound stays valid but can be loose. The ball path is the real one, so the clock is a hindsight tool, not a forecast.

## 3. Calibration and the honest rival

The rival is the simplest common-sense method: "a player gets back at a constant speed". Its one parameter (the speed) and the envelope's one parameter (`a`) were both set on build data by the same rule: the tightest value whose violation rate (`T_i < bound`) stays at or under 1% (`uv run recovery-clock-calibrate`). That gives `a = 4.0 m/s^2` and rival speed `5.5 m/s`. A second rival, distance over the player's own top speed, needs no calibration and is always valid, but it is loose.

Calibration grid (build, 595 achieved recoveries):

| a (m/s^2) | envelope violations | envelope mean slack (s) | rival speed (m/s) | rival violations | rival mean slack (s) |
|---|---|---|---|---|---|
| 3.0 | 0.034 | 1.18 | 4.0 | 0.064 | 1.34 |
| 3.5 | 0.012 | 1.31 | 4.5 | 0.030 | 1.57 |
| **4.0** | **0.008** | **1.41** | 5.0 | 0.017 | 1.74 |
| 4.5 | 0.003 | 1.49 | **5.5** | **0.007** | **1.88** |
| 5.0 | 0.000 | 1.57 | 6.0 | 0.000 | 1.99 |

Caveat: the prototype swept the two grids together row by row, so this table pairs values rather than sweeping each parameter on its own (`docs/PLAN.md`, item 5). Phase 2 reruns calibration as two separate sweeps. Read row by row, the envelope was tighter than the rival at each validity level shown.

## 4. Evidence on build matches (`uv run recovery-clock-evaluate --data-dir <build-data> --out out/build`)

Prototype numbers. About 0.17 s of the tightness below comes from the centred smoothing looking ahead (section 9); phase 2 removes it and re-measures.

- 6 matches, 842 losses, 1,821 defender-loss records (defender upfield of the ball at the loss), 595 achieved recoveries. Every reported group has at least 40 events.
- Validity: envelope violations 0.8% [0.2, 1.5]; constant-speed rival 0.7% [0.2, 1.4]; top-speed bound 0.0%.
- Tightness, paired per recovery, match bootstrap 95% CI: the envelope is **0.47 s [0.41, 0.53]** tighter than the rival at the same validity, and **0.87 s [0.83, 0.91]** tighter than the top-speed bound.
- Theorem 2 on data: 0 breaches in 1,509 records. Theorem 3 on data: 0 order-statistic breaches in 271 losses.
- Extrapolation: envelope violations 1.1% for well-detected defenders (443) and 0.0% for mostly extrapolated ones (152). SkillCorner extrapolation is smooth and slow (mean speed 1.5 vs 2.3 m/s, 99th percentile about 5.2 vs 6.8 m/s in every build match). Our hypothesis, not yet tested, is that off-camera recoveries are under-stated.
- Descriptive: of 1,509 recoveries that were physically possible inside the window, 61% [57, 64] never happened; mean debt 2.7 s [2.5, 2.9]. Getting 3 players back took 1.65 s [1.36, 1.90] longer than possible when it happened, and never happened in 66% of those losses.
- **No evidence of a stable player trait on build:** first-half versus second-half split-half reliability is r = -0.03 [-0.35, 0.34] over 54 player-matches. The interval is wide, so this is underpowered rather than a negative. On the check matches it was r = 0.42 (section 9). Phase 3 tests this properly.

## 5. The gap (tools tried; prior work, the script is added to this repo in phase 4)

Gap check script from the exploration (not shipped here), run with kloppy 3.19.1, databallpy 0.8.1, unravelsports 1.2.1 and floodlight 1.2.0 on build match 1886347:

- kloppy 3.19.1 loads SkillCorner tracking (97 columns) but has no detection flag column and no events for this provider. Its only names matching recover/transition/counter are event-data labels (`RecoveryEvent`, `CounterAttackQualifier`) from StatsBomb, Opta and Wyscout feeds.
- databallpy 0.8.1, unravelsports 1.2.1 (`unravel`), floodlight 1.2.0: no function or class mentions recovery, transition, goal-side, turnover, counter, reachability or envelopes. The nearest relatives (unravel `PressingIntensity` time-to-intercept, databallpy pitch control) answer "who reaches which player or which pitch cell first", not "when could this defender be goal-side of the moving ball after a loss" (the gap map ran both on build match 1886347).
- SkillCorner provides `defending_transition` phases and `counter_press` engagements, but nothing on defenders who are not engaging the ball.

## 6. Football moment (prototype figure, to be replaced in phase 4)

Match 1886347, 6:55. After a loss in midfield the opponent shot 7.3 s later. The prototype counted 7 defenders caught upfield who could have been goal-side before the shot; 1 was.

The prototype figure named two players while they were off camera, so player names are left out here. Phase 4 picks a new moment where every named player is seen ([ADR 0007](adr/0007-seen-or-guessed.md)).

## 7. Killed ideas (build data, throwaway prototypes, not shipped)

| # | Idea | Evidence | Why it died |
|---|---|---|---|
| K1 | Rest-defence "race" model (arrival-time margins of defenders and attackers along the ball-goal line) predicting box entry or shot within 10 s of a regain | 842 regains, 73 positives. Leave-one-match-out logistic: ball position only AUC 0.798 / PR-AUC 0.387; rival (ball + players behind / ahead of the ball) 0.822 / 0.363; race variants 0.797 to 0.823 / 0.346 to 0.372; adding line height, space behind, central cover 0.819 / 0.391. SkillCorner EPV at the regain: 0.797 / 0.317, below raw distance to goal (0.803 / 0.415). | The state at the loss adds nothing beyond where the ball is lost. |
| K2 | Same features predicting metres gained by the counter in 10 s | R^2: ball 0.034, rival 0.048, +velocities 0.054, +runway 0.046; gradient boosting worse. | Counter progress is not predictable from the moment of loss. |
| K3 | Reaching the final third after a deep regain (677 regains, 21.6% positive) | ball 0.822, rival 0.833, all features 0.833 AUC. | No gain. |
| K4 | Same, measured 1.5 s after the loss | ball 0.815, all features 0.809. | No gain. |
| K5 | Return-to-shape dynamics towards learned block slots (slot = linear in ball position from block phases) | Slot fit error in blocks 8.3 to 10.6 m; shape error after losses only falls from 12.4 m to 10.3 m over 12 s; recovery metrics split-half r 0.10 to 0.36. | Slots too noisy to be an attractor. |
| K6 | Player "tracking back" effort (goal-ward speed, peak speed / psv99, turn time) | Residualised split-half r 0.45 to 0.68, but within-role r 0.29, correlates with HI distance out of possession (0.33) and psv99 (-0.28). | Mostly role and work rate, which SkillCorner already ships. |
| K7 | Team transition reaction (mean goal-ward speed, time to turn, pressers at 1.5 s) | Team split-half r between -0.03 and 0.23 (12 team-matches). Only state at the loss is stable: players behind the ball r 0.76, loss location r 0.65. | No stable team signal in the response. |
| K8 | Missed recoveries at 3 s as a danger predictor (outcome after 3 s, 726 losses, 65 positives) | ball 0.730, rival with players goal-side 0.721, +missed 0.717 AUC. | Danger follows the actual state, not the counterfactual. |
| K9 | Recovery debt as a player rating | split-half r -0.03 [-0.35, 0.34]. | No evidence of stability on build (underpowered); reopened as pre-registered question 2. |
| K10 | Counter-press success classifier | Not built. | Brief trap (xPress on engagements). |
| K11 | Rest-defence position optimiser | Not built. | Echo of the Cup 1.0 winner. |

## 8. What this does and does not show

On build data it shows a physically grounded, calibrated and tested lower bound on recovery time, valid at the same rate as a constant-speed rival and tighter than it. On the check matches the rival lost validity (2.4%) while the bound held (0.8%). The size of the gain is not final: part of it is look-ahead that phase 2 removes. It does not show that recovery debt predicts danger or ranks players. On build data, none of the features we tried at the moment of a loss beat "where the ball was lost" for predicting the counter.

## 9. Check-match results (prior work: exploration verifier, 14 matches, run once; its rival scripts are added to this repo in phase 4)

Frozen command, run once on the 14 check matches: 1,631 achieved recoveries.

- Violations: envelope 0.8% [0.4, 1.2]; constant-speed rival (5.5 m/s) 2.4% [1.3, 3.5]. The rival did not transfer; the envelope did.
- Tightness: envelope 0.39 s [0.32, 0.45] tighter than the rival, 0.87 s [0.81, 0.92] tighter than the top-speed bound.
- Theorems on data: 0 dominance breaches in 4,048 records, 0 order-statistic breaches in 732 losses.

Verifier rivals (each calibrated on build by the same 1% rule; "oracle" re-tunes the rival on the check matches to the envelope's 0.8%):

| Rival | Envelope gain at build calibration (s) | Envelope gain vs oracle rival (s) |
|---|---|---|
| Constant speed | 0.39 [0.32, 0.45] | 0.62 [0.57, 0.68] |
| Reaction delay + own top speed (unravelsports-style `time_to_intercept`) | 0.70 [0.65, 0.75] | 0.70 [0.65, 0.75] |
| Reaction delay + constant speed | 0.40 [0.34, 0.46] | 0.60 [0.56, 0.66] |
| Envelope with past-only start velocity | 0.11 [0.10, 0.12] | 0.17 [0.15, 0.18] |
| Envelope with one league-median top speed | -0.05 [-0.05, -0.04] | -0.001 [-0.005, 0.004] |

Findings carried into phase 2: about 0.17 s of the tightness comes from the centred smoothing looking 0.25 s ahead; the player's own psv99 adds nothing; the time-level property test misses a 3% under-reach mutant; the bound is 99%-valid, not guaranteed. Player debt split-half reliability was r = 0.42 [0.27, 0.56] on the check matches (n = 138) against -0.03 on build; this was not pre-registered and is tested properly in phase 3.
