# recovery-clock

After a possession loss, coaches want to know which defenders caught upfield could have recovered goal-side in time. When an opponent makes an off-ball run and receives free in space, they want to know whether any defender could have physically reached the runner. `recovery-clock` answers both questions from tracking data with one physics model, separating unreachable situations from missed recoveries without black-box training or player rankings.

Watch the [1:55 video walkthrough](https://youtu.be/W_GMn-a7ZpQ).

## The football question

Watching video alone rarely settles either question. After a turnover, it is hard to see which upfield defenders could have recovered before the box entry; on an off-ball run, the nearest defender at run start often gets blamed even when his momentum made reaching the runner impossible.

Open football libraries like `kloppy`, `databallpy`, `unravelsports`, and `floodlight` cover pitch control, ball-carrier pressure, and straight-line `time_to_intercept`, while SkillCorner labels transition phases and on-ball engagements. None gives a calibrated physical lower bound on defender recovery or 2D off-ball run reachability.

## How the physics works

Both slices share past-only start velocity, computed from a 0.5 s trailing mean and a 0.2 s backward difference, plus one uncalibrated top speed default of 7.9 m/s. Acceleration limits are calibrated on 6 build matches to keep violations at or under 1%, then locked before touching the 14 held-out check matches.

After a loss such as an opponent recovery or interception, a defender is goal-side when he is at least 1 m closer to his own goal than the ball. For every defender caught upfield, a 1D acceleration-and-speed envelope gives the **possible earliest time** he could be back along the real ball path, against the **actual time** he was back inside an 8s window. **Recovery debt is actual time minus possible time**. Stacking all upfield defenders yields the team clock: how many of the defenders caught upfield could be back at each second versus how many were back.

For an opponent's off-ball run lasting at least 0.5 s, `runreach` computes each defender's 2D reachable lens by the **linked pass end** which was selected as a critical frame. A **reachable lens** is the overlap of two discs: how far the defender can steer from his coasting momentum under `a = 5.0 m/s^2` and how far he can sprint at 7.9 m/s. Shrinking that lens with coasting delay gives each defender's reaction budget: the longest he could wait and still finish within 3.0 m of the runner. Every run gets one verdict:

- `tracked`: a defender finished within 3.0 m of the runner.
- `unreachable`: the runner finished free and no defender's reachable lens reached within 3.0 m.
- `coachable`: the runner finished free and at least one defender's lens reached within 3.0 m, naming the best-placed seen defender and his reaction budget.

Players detected by camera at both start and end, marked `seen at both`, can be named in one moment. Extrapolated off-camera players, marked `guessed`, stay grey and unnamed.

![Two build-match moments: a transition team clock and a zoomed runreach off-ball run](https://raw.githubusercontent.com/sunggatalimbetov/recovery-clock/main/docs/figures/moment.png)

Both moments come deterministically from the 6 build matches: the transition with the most seen upfield defenders who could have recovered before the box entry but did not, and the targeted seen run with the largest reaction budget where the nearest defender at start could not reach.

## Held-out proof

Locked parameters ran once on the 14 held-out check matches with zero tuning.

![Held-out check-match comparison for transition recovery and runreach](https://raw.githubusercontent.com/sunggatalimbetov/recovery-clock/main/docs/figures/proof.png)

On transition recovery across 5,001 defender-loss records and 1,626 achieved recoveries, the envelope holds on 98.8% of recoveries, a 1.23% [0.6, 1.9] violation rate, with 1.49 s mean slack. That is 0.28 s [0.23, 0.34] tighter than the calibrated 5.5 m/s constant-speed rival at 2.4% violations and 1.77 s slack, and 0.75 s [0.70, 0.80] tighter than top speed only at 0.0% violations and 2.24 s slack. 1D `time_to_intercept` fails the 1% rule at 14.4% violations and 1.40 s slack.

On off-ball runs with `runreach` across 6,334 judged runs, 4,724 free runs, and 69,674 defender-run pairs, the reachable lens holds on 98.92% of defender-run pairs, a 1.08% violation rate, and 99.88% of tracked runs while proving 22.9% [21.1, 24.9] of free runs unreachable. That beats the speed-only disc at 10.7% unreachable by 12.2 pp and the momentum drift disc at 21.4% by 1.5 pp, while 2D `time_to_intercept` fails at 17.7% pair violations and 40.3% unreachable. On the 3,643 coachable check-match runs, the nearest defender at run start was not best-placed on 45.8% [44.2, 47.4] of runs, could not physically reach on 5.5% [4.9, 6.1], and gave away 0.41 s [0.38, 0.43] of reaction budget when both the nearest and best-placed defenders could reach.

Both pre-registered tests in [PREREG.md](https://github.com/sunggatalimbetov/recovery-clock/blob/main/PREREG.md) and [docs/PROOF.md](https://github.com/sunggatalimbetov/recovery-clock/blob/main/docs/PROOF.md) failed. Missed recoveries at 3 s did not predict shots or box entries beyond loss location across 1,867 check-match losses, with an odds ratio of 0.75 [0.59, 0.91]. Controlled recovery debt was not a stable player trait across 71 players in 20 matches, with an ICC of 0.03 [-0.14, 0.19]. This tool is a hindsight video-room aid; it never forecasts danger or ranks players across moments.

## How to run

Walk through both slices in [submission.ipynb](https://github.com/sunggatalimbetov/recovery-clock/blob/main/submission.ipynb), or install on Python 3.11+:

```bash
pip install "recovery-clock[kloppy,replay]"
```

From a local clone with [mise](https://mise.jdx.dev/) and [uv](https://docs.astral.sh/uv/):

```bash
mise run setup
mise run real-data
```

Generate a single-match debrief as a Markdown shortlist, JSON, and Sportscode/Metrica CSV, or generate the moment figure:

```bash
uv run recovery-clock-debrief --match-dir <match-folder> --out out/debrief
uv run recovery-clock-figure --data-dir <build-folder> --with-run --out docs/figures/moment.png
```

Full calibration tables, property tests, and killed ideas live in [docs/PROOF.md](https://github.com/sunggatalimbetov/recovery-clock/blob/main/docs/PROOF.md), terms in [docs/GLOSSARY.md](https://github.com/sunggatalimbetov/recovery-clock/blob/main/docs/GLOSSARY.md), and decisions in [docs/adr/](https://github.com/sunggatalimbetov/recovery-clock/tree/main/docs/adr).
