# Proof and validation

This document states the mathematical models, calibration rules, held-out test results, and negative findings behind `recovery-clock`. It is written so a reader unfamiliar with this repository can verify what the tool computes, how its parameters were locked, and what claims the evidence supports.

## Summary of held-out results

All parameters were calibrated on 6 build matches, locked before touching the remaining 14 public SkillCorner matches, and evaluated once on those 14 held-out check matches with zero retuning.

| Slice or test | Held-out sample | Locked result | Baseline comparison |
|---|---|---|---|
| 1D transition recovery envelope | 14 matches, 5,001 defender-loss records, 1,626 achieved recoveries | 1.23% violations [0.6, 1.9], 98.8% valid, 1.49 s mean slack | 0.28 s [0.23, 0.34] tighter than 5.5 m/s constant speed at 2.4% violations; 0.75 s [0.70, 0.80] tighter than top speed at 0.0% violations; 1D `time_to_intercept` fails at 14.4% violations |
| 2D off-ball run reachable lens | 14 matches, 6,334 runs, 4,724 free runs, 69,674 defender-run pairs | 1.08% pair violations, 98.92% pair soundness, 99.88% tracked-run soundness, 22.9% [21.1, 24.9] of free runs unreachable | +12.2 pp [10.9, 13.4] more unreachable than speed-only disc at 10.7%; +1.5 pp [1.2, 1.8] over drift disc at 21.4%; 2D `time_to_intercept` fails at 17.7% pair violations |
| Pre-registered test 1: danger prediction | 14 check matches, 1,867 losses, 200 shots or box entries within 15 s | Failed: odds ratio 0.75 [0.59, 0.91] per extra missed recovery at 3 s | Pass mark required the entire interval above 1 |
| Pre-registered test 2: stable player trait | All 20 matches, 3,284 feasible records, 71 players, 186 player-matches | Failed: match-to-match intraclass correlation 0.03 [-0.14, 0.19] | Pass mark required the entire interval above 0 |

The physics bounds transfer to unseen matches at about 99% validity and beat simple kinematic rivals. The two pre-registered behavioral hypotheses failed, so `recovery-clock` is strictly a hindsight video-room aid. It does not forecast danger or rank players across matches.

## 1. Dataset and evaluation protocol

All experiments use the public SkillCorner open dataset pinned at commit `4340d274572876239c154c90bc507a9b3250a656`. Running `mise run fetch-data <folder>` downloads the 20 matches into `<folder>/build` for the 6 build matches and `<folder>/check` for the 14 held-out check matches, following the split recorded in [ADR 0005](adr/0005-calibrate-then-lock.md). In the commands below, `<build-data>` refers to `<folder>/build` and `<check-data>` refers to `<folder>/check`.

Three protocol rules govern every number in this document:

1. Calibrate on build, lock, then test once on check. Parameters are chosen on the 6 build matches only to keep bound violations at or under 1%, then locked before running on the 14 check matches. No parameter changes after seeing check-match outputs.
2. Strictly past-only start velocity. Both models compute start velocity from a 0.5 s trailing mean and a 0.2 s backward difference so no future tracking frame leaks into the start state. Position at the start uses a centred 0.5 s mean, which spans 0.2 s after the start frame at 10 fps.
3. Explicit camera visibility flags. Broadcast tracking extrapolates off-camera players. Following [ADR 0007](adr/0007-seen-or-guessed.md), every record is tagged as `seen` when detected by camera at both start and end, or `guessed` when extrapolated at either moment. Guessed players remain grey and unnamed in figures.

## 2. Transition recovery bound: 1D envelope

### The football question

When a team loses possession, which defenders caught upfield could have recovered goal-side of the ball in time, and how many seconds did each defender give away? This is a hindsight video-room question after a counter-attack.

### Mathematical model

Work in a 1D goal-ward coordinate `g` that increases toward the losing team's own goal. For defender `i` after a ball loss at `t = 0`:

- `g_i` at time `t` is the defender's smoothed goal-ward position using a centred 0.5 s mean. Start velocity `u_i` is the backward difference over 0.2 s of positions averaged over the preceding 0.5 s, using no frame after `t = 0`.
- `b` at time `t` is the ball's goal-ward position along the real hindsight ball path, and `m = 1 m` is the goal-side margin.
- Goal-side at time `t` means `g_i` is at least `b + m`. Required goal-ward displacement is `R_i = b + m - g_i_start`.

Physical assumptions:

- A1, acceleration cap: goal-ward acceleration is at most `a = 5.0 m/s^2`, calibrated on build matches.
- A2, speed cap: goal-ward speed is at most `v_i`. By default every player shares one uncalibrated top speed `max_speed = 7.9 m/s` per [ADR 0004](adr/0004-shared-top-speed.md), unless a caller passes per-player caps. Let `w_i = max` of `v_i` and `u_i`.

Under A1 and A2, the maximum goal-ward displacement achievable by time `t` is the bang-bang reachability envelope:

```text
tau_i  = (w_i - u_i) / a

D_i(t) = u_i * t + 0.5 * a * t^2                             if t <= tau_i
       = u_i * tau_i + 0.5 * a * tau_i^2 + w_i * (t - tau_i) otherwise
```

Possible earliest recovery time `T*_i` is the first grid time `t` where `D_i(t) >= R_i(t)`. Actual recovery time `T_i` is the first grid time `t` where the defender is goal-side, censored at the window end `H`, which is 8 s or earlier if the losing team regains possession. Recovery debt is `min(T_i, H) - T*_i`.

### Theorems and property tests

Whenever A1 and A2 hold, three properties follow analytically. On real tracking data A1 or A2 fails on 0.7% of build recoveries and 1.23% of check-match recoveries, so in practice the bound holds on about 99% of recoveries.

- Theorem 1, lower bound: under A1 and A2, `T_i >= T*_i`. Proof: A1 and A2 imply speed at any instant `s` is at most `min(u_i + a * s, w_i)`. Integrating from `0` to `t` gives `g_i(t) - g_i(0) <= D_i(t)`. At `t = T_i`, displacement is at least `R_i(t)`, so `D_i(T_i) >= R_i(T_i)` and therefore `T*_i <= T_i`. Because `T*` and `T` are evaluated on the same discrete time grid, the proof holds on any sample grid.
- Theorem 2, tighter than top-speed bound: `D_i(t) <= w_i * t`, so `T*_i` is never looser than distance divided by top speed.
- Theorem 3, team clock ordering: for every rank `k`, the k-th actual recovery occurs at or after the k-th possible recovery, and actual players back never exceed possible players back at any `t`, because order statistics are monotone.
- Monotonicity and shift invariance: `D_i` is non-decreasing in `a` and `v_i`, and shifting player and ball together leaves all recovery times unchanged.

Property-based tests in `tests/test_envelope_properties.py` and `tests/test_team_clock.py` verify Theorems 1 to 3, monotonicity, shift invariance, and continuity at `tau_i` using Hypothesis on random trajectories respecting A1 and A2, including flat-out runs and starts up to 1.5 times top speed, plus random ball paths. Those two files contain 11 tests: 9 property tests, including 2 covering the `time_to_intercept` rival, and 2 fixed examples for continuity at `tau_i` and team-clock steps. All pass.

Limitations: the model is 1D along the goal axis. Lateral movement only makes getting back harder, so the bound remains valid but can be loose. Because it uses the realized ball path, it is a hindsight tool and not a forecast.

### Build calibration and rival comparison

Command: `uv run recovery-clock-calibrate --data-dir <build-data> --out out/calibration`

Locked on 30 Nov 2026 per [ADR 0011](adr/0011-phase-2-lock.md). The primary rival is the simplest common-sense baseline: a defender runs back at one constant speed. Both the envelope's acceleration `a` and the rival's constant speed are swept independently on the 6 build matches, 595 achieved recoveries, by the same rule: pick the tightest parameter whose violation rate stays at or below 1%. A second rival, distance over top speed, needs no calibration and has 0% violations, but is loose.

| `a` in m/s^2 | Envelope violations | Envelope mean slack in s |
|---|---|---|
| 4.0 | 0.022 | 1.36 |
| 4.5 | 0.013 | 1.45 |
| **5.0** | **0.007** | **1.52** |
| 5.5 | 0.005 | 1.58 |
| 6.0 | 0.002 | 1.63 |

| Rival speed in m/s | Rival violations | Rival mean slack in s |
|---|---|---|
| 4.5 | 0.030 | 1.57 |
| 5.0 | 0.017 | 1.74 |
| **5.5** | **0.007** | **1.88** |
| 6.0 | 0.000 | 1.99 |

A third rival is the 1D goal-ward form of `unravelsports` `time_to_intercept` version 1.2.1 per [ADR 0013](adr/0013-time-to-intercept-rival-lock.md): the defender keeps his start velocity during reaction time, pays a turning cost equal to his speed in seconds if running away from goal, and then sprints at the shared top speed. Sweeping reaction time from 0 s to 2 s in 0.05 s steps on build produced no value meeting the 1% rule: 0 s gave 14.5% violations and 1.41 s mean slack, 0.15 s gave 17.0%, and 2 s gave 61.3%. Every miss at 0 s was a defender running away from goal at the loss, where the turning term charges a defender jogging upfield at 2.8 m/s a full 2.8 s just to turn. It is locked at 0 s, the closest value to the rule, and reported as failing it. An earlier simplified rival in superseded [ADR 0012](adr/0012-reaction-delay-rival-lock.md) did not match the upstream formula and was replaced.

At the locked values `a = 5.0 m/s^2` and rival speed `5.5 m/s`, both methods have 0.7% violations on build, putting their tightness comparison at identical validity.

### Build evaluation

Command: `uv run recovery-clock-evaluate --data-dir <build-data> --out out/build`

On the 6 build matches, 1,821 defender-loss records and 595 achieved recoveries, with match-bootstrap 95% confidence intervals:

- Validity: envelope violations 0.7% [0.4, 0.9]; constant-speed rival 0.7% [0.2, 1.4]; top-speed bound 0.0%.
- Tightness, paired per recovery: the envelope is **0.37 s [0.31, 0.43]** tighter than the constant-speed rival at the same validity, and **0.76 s [0.72, 0.79]** tighter than the top-speed bound.
- Theorems on data: 0 Theorem 2 breaches across 1,538 records and 0 Theorem 3 order-statistic breaches across 275 losses.
- Camera visibility: of the 595 achieved recoveries, 501 were seen at both loss and recovery with 0.8% envelope violations, and 94 were guessed at one moment with 0.0% violations. Across all 1,821 records, 825 were guessed at loss or window end, mostly defenders who never recovered and stayed off camera.
- Descriptive summary: of 1,538 physically possible recoveries inside the 8 s window, 61% [58, 64] never happened, with mean debt 2.9 s [2.7, 3.1]. Getting 3 players back took 1.79 s [1.49, 2.06] longer than possible when achieved, and never happened in 66% of those losses.
- Split-half player reliability on build: `r = 0.01 [-0.28, 0.35]` over 54 player-matches, too wide to be conclusive and later tested formally in Section 4.

### Held-out check evaluation

Command: `uv run recovery-clock-evaluate --data-dir <check-data> --out out/check`

Before running on the 14 held-out check matches on 1 Dec 2026 at commit `e49302e`, the pass rule was written down: the 99%-valid claim holds only if unrounded `methods.envelope.violation_rate.mean` is at most 0.01; otherwise the README reports the measured rate with no recalibration.

Result: **the 1% target failed narrowly at 1.23%.**

- Sample: 14 check matches, 5,001 defender-loss records, 1,626 achieved recoveries.
- Envelope validity: **1.23%** [0.6, 1.9], holding on 98.8% of unseen recoveries, with 1.49 s mean slack.
- Constant-speed rival at 5.5 m/s: **2.4%** [1.3, 3.6] violations, about twice the envelope's rate, while the envelope is **0.28 s [0.23, 0.34]** tighter.
- Top-speed bound: 0.0% violations, and the envelope is **0.75 s [0.70, 0.80]** tighter.
- Camera visibility: 1.3% envelope violations on 1,375 seen-at-both recoveries and 0.8% on 251 guessed recoveries.
- Theorems on data: 0 Theorem 2 breaches across 4,153 records and 0 Theorem 3 breaches across 749 losses.
- 1D `time_to_intercept` rival at commit `ffa7394`, locked at 0 s reaction time: **14.4%** [12.0, 16.6] violations and 1.40 s [1.27, 1.53] mean slack. Players beat it roughly twelve times as often as the envelope, which is 0.10 s [0.03, 0.17] looser on average.
- Superseded ADR 0012 rival at commit `0bca2ef`: 0.4% violations and 2.08 s slack, replaced because it did not match the upstream formula.
- Unregistered within-match split-half reliability printed by the script was `r = 0.37`, superseded by the pre-registered match-to-match test in Section 4.

The proof figure generated by `uv run recovery-clock-proof-figure --results <results.json> --out <png>` plots all four methods side by side.

## 3. Off-ball run reachability: 2D reachable lens

### The football question

When an opponent makes an off-ball run lasting at least 0.5 s and receives free in space, could any defender physically have reached within 3.0 m of the runner by the critical frame, and how much reaction time did the best-placed defender have? The critical frame is the linked targeted `passing_option` end frame when the run is targeted, or the run end frame otherwise. Design decisions are recorded in [ADR 0015](adr/0015-unified-reachability-and-slices.md) and [ADR 0016](adr/0016-runreach-lock.md).

### Mathematical model

Each defender starts at smoothed 2D position `p` with strictly past-only smoothed 2D velocity `v`, using the same `smoothing_seconds = 0.5 s`, `velocity_lag_seconds = 0.2 s`, and uncalibrated top speed `v_max = 7.9 m/s` with `speed_margin = 0.0` and no `psv99` dependency. Let the speed cap be `w = max(v_max, ||v||)`.

For horizon `T` and a coasting reaction delay `d` between `0` and `T`, let active steering time be `s = T - d`. The defender's 2D reachable lens `L(d)` is the intersection of two closed discs:

```text
Drift steering disc:  centre = p + v * T,   radius = 0.5 * A * s^2 + e_v * T + e_p
Sprint disc:          centre = p + v * d,   radius = w * s + e_p
Reachable lens L(d):  intersection of both discs
```

Here `A` is the 2D acceleration cap, `e_v` is the velocity-estimation margin, and `e_p` is the position-estimation margin.

- Distance to lens: the exact Euclidean distance from a target point `q` to `L(d)`. It is `0` if `q` lies inside both discs; otherwise it is the minimum distance over the valid boundary projections onto each disc and the two circle intersection points.
- Reachability: a defender can reach the runner at delay `d` if the distance from the runner's critical-frame position to `L(d)` is at most `3.0 m`.
- Reaction budget: the largest coasting delay `d` in `[0, T]` for which the defender still reaches within `3.0 m`, computed by 40 iterations of bisection. If the defender cannot reach even at `d = 0`, the reaction budget is undefined.
- Run verdicts: `tracked` if any defender finished within `3.0 m` of the runner; `unreachable` if the runner finished free and no defender could reach at `d = 0`; `coachable` if the runner finished free and at least one defender could reach, naming the seen defender with the largest reaction budget.

Seven Hypothesis property tests in `tests/test_runreach_properties.py` verify trajectory soundness, monotonicity in reaction delay, exact lens distance against dense boundary sampling and disc bounds, rigid-motion invariance, concentric-disc accuracy, exact reaction-budget optimality, and permutation invariance under exact budget ties.

### Build calibration

Command: `uv run python scripts/runreach_calibrate.py --data-dir <build-data> --out out/runreach-calibration`

Swept on the 6 build matches only, 2,840 qualifying runs, 2,093 free runs, and 31,240 defender-run pairs, across 80 combinations of `A` in `{5.0, 6.0, 7.0, 8.0}`, `e_v` in `{0.0, 0.25, 0.5, 0.75, 1.0}`, and `e_p` in `{0.1, 0.2, 0.3, 0.5}`. Selection rule: highest unreachable share of free runs among combinations with defender-pair violation rate at or below 1%, breaking ties by smallest `A`, then `e_v`, then `e_p`.

Locked before touching check matches at commit `978a0c6` per [ADR 0016](adr/0016-runreach-lock.md): **`A = 5.0 m/s^2`, `e_v = 0.25 m/s`, `e_p = 0.1 m`**.

| `A` in m/s^2 | `e_v` in m/s | `e_p` in m | Pair soundness | Pair violations | Run soundness | Unreachable of free |
|---|---|---|---|---|---|---|
| **5.0** | **0.25** | **0.1** | **0.9908** | **0.0092** | **0.9151** | **0.2083** |
| 5.0 | 0.25 | 0.2 | 0.9922 | 0.0078 | 0.9257 | 0.2050 |
| 5.0 | 0.00 | 0.5 | 0.9932 | 0.0069 | 0.9335 | 0.2016 |
| 5.0 | 0.25 | 0.3 | 0.9933 | 0.0067 | 0.9352 | 0.1973 |
| 5.0 | 0.50 | 0.1 | 0.9935 | 0.0065 | 0.9380 | 0.1954 |

### Build evaluation

Command: `uv run python scripts/runreach_evaluate.py --data-dir <build-data> --out out/runreach-build`

Across the 6 build matches, 3,072 total runs yielded 2,840 judged runs, with 220 dropped for short horizon and 12 dropped for too few defenders. Verdicts: 747 tracked, 436 unreachable, 1,657 coachable, 2,093 free runs.

- Soundness: defender-pair soundness **99.08%** or 0.92% violations, tracked-run soundness **99.73%** [99.44%, 100.0%], all-defenders run soundness **91.51%** [90.47%, 92.59%]. Rival pair soundness: speed-only disc 99.94%, momentum-only drift disc 99.14%, 2D `unravelsports.time_to_intercept` at upstream defaults 0.7 s and 12.0 m/s gave 83.47%.
- Unreachable share of free runs: lens **20.8%** [18.7%, 22.7%] versus speed-only disc **9.6%** [7.8%, 11.2%] for a paired gain of **+11.3 pp** [10.0, 12.6], momentum-only drift disc **19.0%** [17.0%, 21.0%] for a paired gain of **+1.9 pp** [1.2, 2.7], and 2D `time_to_intercept` **37.9%** [35.4%, 40.1%] at 16.5% pair violations.
- Nearest-defender-at-run-start baseline across 1,657 coachable runs: the nearest defender was not best placed on **49.5%** [47.4%, 51.5%] of runs, could not physically reach on **5.9%** [4.8%, 7.1%], and gave away **+0.45 s** [0.41, 0.48] of reaction budget when both reached across 1,559 runs.
- Property checks on build: 0 monotonicity breaches, 0 speed-disc dominance breaches, 0 drift-disc dominance breaches.

### Held-out check evaluation

Command: `uv run python scripts/runreach_evaluate.py --data-dir <check-data> --out out/runreach-check`

Run once on 2 Dec 2026 at locked commit `978a0c6` with zero tuning across 14 held-out check matches: 6,826 total runs yielded 6,334 judged runs, with 450 dropped for short horizon, 35 for too few defenders, and 7 for missing runner. Verdicts: 1,610 tracked, 1,081 unreachable, 3,643 coachable, 4,724 free runs, and 69,674 defender-run pairs.

Headline results for `horizon >= 0.5 s`:

- Soundness: defender-pair soundness **98.92%** or 1.08% violations, narrowly above the 1% build target; tracked-run soundness **99.88%** [99.69%, 100.0%], or 1,608 of 1,610 tracked runs had a reaching defender; all-defenders run soundness **90.45%** [89.60%, 91.27%]. Rival pair soundness: speed-only disc **99.94%**, momentum-only drift disc **98.98%**, 2D `unravelsports.time_to_intercept` **82.30%** or 17.7% pair violations.
- Unreachable share of free runs across 4,724 free runs: lens **22.9%** [21.1%, 24.9%] versus speed-only disc **10.7%** [9.0%, 12.7%] for a paired gain of **+12.2 pp** [10.9, 13.4], momentum-only drift disc **21.4%** [19.7%, 23.3%] for a paired gain of **+1.5 pp** [1.2, 1.8], and 2D `time_to_intercept` **40.3%** [38.3%, 42.7%] at 17.7% pair violations.
- Nearest-defender-at-run-start baseline across 3,643 coachable runs: the nearest defender was not best placed on **45.8%** [44.2%, 47.4%] of runs, could not physically reach on **5.5%** [4.9%, 6.1%], and gave away **+0.41 s** [0.38, 0.43] of reaction budget when both reached across 3,441 runs.
- Property checks on check matches: 0 monotonicity breaches, 0 speed-disc dominance breaches, 0 drift-disc dominance breaches.

Longer-horizon subset for `horizon >= 1.0 s`, covering 5,508 runs, 4,137 free runs, and 60,588 pairs:

- Defender-pair soundness **99.37%** or 0.63% violations; tracked-run soundness **99.93%** [99.77%, 100.0%], or 1,370 of 1,371.
- Unreachable share of free runs: lens **16.7%** [15.0%, 18.7%] versus speed-only disc **8.1%** [6.4%, 10.1%] for a paired gain of **+8.6 pp** [7.5, 9.6], and momentum-only drift disc **15.0%** [13.4%, 16.8%] for a paired gain of **+1.7 pp** [1.3, 2.1].
- Nearest defender not best placed on **47.2%** [45.6%, 48.9%], cannot reach on **5.1%** [4.5%, 5.7%], paired budget gain **+0.43 s** [0.40, 0.45] across 3,270 runs, and 0 property-check breaches.

Camera-visibility breakdowns per [ADR 0007](adr/0007-seen-or-guessed.md):

- All 11 defenders and runner seen at run start, `all_seen_at_start`, covering 211 runs, 128 free runs, and 2,321 pairs: pair soundness **99.10%** or 0.90% violations, tracked-run soundness **100.0%** or 83 of 83, unreachable share **21.9%** [16.7%, 25.8%] with paired gains of **+13.3 pp** [9.6, 16.4] over speed disc and **+0.8 pp** [0.0, 2.5] over drift disc, nearest defender not best placed on **46.0%** [36.9%, 58.0%] across 100 runs, and 0 property-check breaches.
- Focal defender seen at both start and critical frame, `seen_at_both`, covering 4,337 runs with 1,410 tracked, 2,907 coachable, and 20 all-seen unreachable: pair soundness **99.14%**, tracked-run soundness **99.86%** or 1,408 of 1,410, nearest defender not best placed on **43.3%** [41.8%, 44.9%], cannot reach on **5.3%** [4.7%, 5.9%], paired budget gain **+0.35 s** [0.33, 0.38] across 2,754 runs, and 0 property-check breaches.

## 4. Pre-registered negative results and claim boundaries

Two behavioral hypotheses were pre-registered in [PREREG.md](../PREREG.md) before running `recovery-clock-open-questions` at commit `9f8c0f8` on 1 Dec 2026 using the locked ADR 0011 parameters. Both failed their pass marks.

### Question 1: does recovery debt predict danger?

No, pass mark failed. Across 14 check matches, 1,867 losses had a window of at least 3 s, after dropping 189 losses with windows under 2 s and 152 under 3 s, and 200 were followed by a shot or box entry within 15 s. In these losses, 49% of defender records were guessed at the loss or at the end.

- Odds ratio per extra missed recovery at 3 s, controlling for where the ball was lost and how many defenders were caught upfield: **0.75 [0.59, 0.91]** from 2,000 match-bootstrap draws with 0 failures. The pass mark required the point estimate and full interval above 1. Instead, the entire interval lies below 1: more missed recoveries coincided with less danger.
- First untested explanation: defenders may sprint back hardest when a counter is already dangerous, so debt reacts to danger rather than causing it.
- Second untested explanation: the odds ratio can drop below 1 by construction because goal-side is measured against the real ball path. On a fast, dangerous counter, the ball moves goal-ward quickly, pushing possible recovery times past 3 s so fewer defenders qualify as missed recoveries at 3 s.
- Unregistered leave-one-match-out check: AUC was 0.772 without debt and 0.779 with debt; log loss was 0.291 and 0.288.

### Question 2: is recovery debt a stable player trait?

No, pass mark failed. Across all 20 matches, 3,284 feasible records were seen at both moments, yielding 186 player-matches from 71 players with at least 2 qualifying matches.

- Match-to-match one-way intraclass correlation of controlled debt: **0.03 [-0.14, 0.19]** from 2,000 player-bootstrap draws with 0 failures. The pass mark required the full interval above 0.

### Resulting claim boundaries

Per [ADR 0006](adr/0006-preregistered-questions.md) and [ADR 0014](adr/0014-players-in-one-moment.md):

- `recovery-clock` is a hindsight video-room tool for inspecting individual moments, not a danger forecast model.
- No player is rated, scored, or ranked across moments or matches in outputs, figures, or documentation. One single moment may show what each seen defender could have done and did.
- The negative results do not affect the validity or tightness of the physics bounds in Sections 2 and 3.

## 5. Comparison with existing open football libraries

Command: `mise run gap-check <match folder>` running `scripts/gap_check.py`

The script installs `kloppy` 3.19.1, `databallpy` 0.8.1, `unravelsports` 1.2.1, and `floodlight` 1.2.0 in an isolated environment and searches every public function and class for recovery, transition, goal-side, turnover, counter, reachability, envelope, intercept, pitch control, pressing, pressure, and time-to. It also inspects SkillCorner's own transition and counter-press labels. Run on 1 Dec 2026 on build match 1886347:

- `kloppy`, 46 matching names: event-data labels such as `RecoveryEvent`, `InterceptionEvent`, `PressureEvent`, and `CounterAttackQualifier` across StatsBomb, Opta, Wyscout, and Impect feeds, plus one unrelated `Counter` helper. Its SkillCorner tracking loader keeps coordinates, distance, and speed per player, without a camera detection flag.
- `databallpy`, 15 matching names: spatial pitch control and a defensive pressure model on the ball carrier.
- `unravelsports`, 18 matching names: `PressingIntensity` and `time_to_intercept`. As shown in Sections 2 and 3, `time_to_intercept` is the closest relative but is not a valid physical bound here, with 14.4% violations in 1D and 17.7% pair violations in 2D.
- `floodlight`: no matching names.
- SkillCorner match files: label `transition` and `defending_transition` phases plus `counter_press` engagements, with nothing on off-ball defenders who do not engage the ball carrier.

None of these libraries provides a calibrated physical lower bound on goal-ward defender recovery or 2D off-ball run reachability.

## 6. Reproducible football moment

Commands: `recovery-clock-figure` and `recovery-clock-replay`

The showcase transition moment is chosen deterministically on the 6 build matches: among losses followed by a shot or box entry inside the drawn window, select the loss with the most defenders seen at both moments who could have recovered before the danger but did not. That selects match 2007721 at 6:21, where CC Mariners lose possession and Auckland FC reach the box 7.8 s later. All 8 defenders caught upfield, including 1 off camera, could have been back goal-side in time, and 3 made it back. Guessed players are rendered grey and unnamed per [ADR 0007](adr/0007-seen-or-guessed.md).

## Appendix A. Killed exploration ideas

These 11 prototypes were tested on the 6 build matches during early exploration and discarded. Their throwaway scripts are not shipped in this repository.

| ID | Idea | Evidence on build matches | Why it was dropped |
|---|---|---|---|
| K1 | Rest-defence race model of defender and attacker arrival margins predicting box entry or shot within 10 s of a regain | 842 regains, 73 positives. Leave-one-match-out logistic AUC and PR-AUC: ball position only 0.798 / 0.387; ball plus players ahead and behind 0.822 / 0.363; race variants 0.797 to 0.823 / 0.346 to 0.372; line height, space behind, central cover 0.819 / 0.391; SkillCorner EPV 0.797 / 0.317 vs raw distance to goal 0.803 / 0.415. | State at the loss adds nothing beyond loss location. |
| K2 | Same features predicting metres gained by the counter in 10 s | R^2: ball 0.034, rival 0.048, plus velocities 0.054, plus runway 0.046; gradient boosting worse. | Counter progress is not predictable from the moment of loss. |
| K3 | Predicting final-third entry after a deep regain across 677 regains, 21.6% positive | AUC: ball 0.822, rival 0.833, all features 0.833. | No gain over simple baseline. |
| K4 | Same prediction measured 1.5 s after the loss | AUC: ball 0.815, all features 0.809. | No gain. |
| K5 | Return-to-shape dynamics toward learned linear block slots | Block slot fit error 8.3 to 10.6 m; post-loss shape error only drops from 12.4 m to 10.3 m over 12 s; split-half `r` 0.10 to 0.36. | Learned slots are too noisy to serve as an attractor. |
| K6 | Player tracking-back effort from goal-ward speed, peak speed over `psv99`, and turn time | Residualised split-half `r` 0.45 to 0.68, within-role `r` 0.29, correlated with high-intensity out-of-possession distance at 0.33 and `psv99` at -0.28. | Mostly captures role and work rate, which SkillCorner already provides. |
| K7 | Team transition reaction from mean goal-ward speed, turn time, and pressers at 1.5 s | Team split-half `r` between -0.03 and 0.23 across 12 team-matches; only loss-moment state was stable, with players behind ball `r = 0.76` and loss location `r = 0.65`. | No stable team signal in the reaction. |
| K8 | Missed recoveries at 3 s predicting danger after 3 s across 726 losses, 65 positives | AUC: ball 0.730, rival with players goal-side 0.721, plus missed recoveries 0.717. | Danger followed actual state rather than counterfactual debt. Pre-registered Question 1 later tested any shot or box entry within 15 s on the same 726 build losses, finding 83 positives, and failed on check matches. |
| K9 | Recovery debt as a player rating | Build split-half `r = -0.03 [-0.35, 0.34]`. | Underpowered on build; formally tested and rejected in Section 4. |
| K10 | Counter-press success classifier | Not built. | Overlaps with expected-pressing models on engagements. |
| K11 | Rest-defence position optimiser | Not built. | Duplicates prior hackathon work. |

## Appendix B. Pre-lock prototype check-match history

Before locking the production model in Section 2, an exploration prototype at freeze `8de6b1c4` used `a = 4.0 m/s^2`, centred start velocity with 0.25 s look-ahead, and per-player `psv99` top speed. It ran once on the 14 check matches across 1,631 achieved recoveries. These numbers are superseded by Section 2 and kept only to document why three design changes were made before locking:

- Prototype violations: envelope 0.8% [0.4, 1.2], constant-speed rival at 5.5 m/s had 2.4% [1.3, 3.5].
- Prototype tightness: envelope was 0.39 s [0.32, 0.45] tighter than constant speed and 0.87 s [0.81, 0.92] tighter than top speed, with 0 Theorem 2 breaches in 4,048 records and 0 Theorem 3 breaches in 732 losses.

Ablation table from the exploration verifier, where each rival was calibrated on build by the 1% rule and the oracle column retuned the rival on check matches to match the prototype's 0.8% rate:

| Rival | Envelope gain at build calibration in s | Envelope gain vs oracle rival in s |
|---|---|---|
| Constant speed | 0.39 [0.32, 0.45] | 0.62 [0.57, 0.68] |
| Reaction delay plus own top speed, verifier simplification | 0.70 [0.65, 0.75] | 0.70 [0.65, 0.75] |
| Reaction delay plus constant speed | 0.40 [0.34, 0.46] | 0.60 [0.56, 0.66] |
| Envelope with past-only start velocity | 0.11 [0.10, 0.12] | 0.17 [0.15, 0.18] |
| Envelope with one league-median top speed | -0.05 [-0.05, -0.04] | -0.001 [-0.005, 0.004] |

Three findings from this prototype shaped the locked model: centred smoothing contributed about 0.17 s of artificial tightness from look-ahead and was replaced with past-only start velocity; per-player `psv99` added essentially zero gain over one shared top speed and was removed; and unregistered check-match split-half player reliability of `r = 0.42 [0.27, 0.56]` across 138 player-matches motivated pre-registered Question 2, which then found ICC `0.03 [-0.14, 0.19]`.
