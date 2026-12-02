# recovery-clock

After a ball loss or an off-ball run, which defenders **could** physically have got there in time, and which **did**?

`recovery-clock` is a provider-free physical reachability engine for football tracking data, built for the SkillCorner x PySport Analytics Cup 2.0 on SkillCorner's 20 open A-League matches. From each defender's start position, start speed, acceleration limit, and top speed, it answers two video-room hindsight questions:

1. **Transition recovery (1D goal-ward):** for each outfield defender caught upfield at a ball loss, the earliest he **could** have been goal-side (1 m nearer his own goal than the moving ball) versus when he **was**.
2. **Off-ball run reachability (2D):** for each off-ball run, whether any defender **could** physically have reached within 3 m of the runner at the critical frame, and his **reaction budget** (how long he could delay before losing reach).

For a club, this separates "could he have got back?" from "should he have?" in the video debrief, from tracking it already receives. It rules out a physical excuse when a defender had seconds to spare, and protects him when getting goal-side or reaching a run was physically impossible.

## Examples: one transition and one off-ball run

![Panel A: Match 2007721 transition recovery clock; Panel B: Match 1986691 off-ball run 2D reachable lenses](docs/figures/moment.png)

- **Panel A (Transition):** Match 2007721, 6:21. CC Mariners lose the ball; Auckland FC reach the box 7.8 s later. Of 8 defenders caught upfield (1 **guessed**, off camera), all 8 could have been back goal-side; 3 got there. The shaded gap in the team clock of the defenders caught upfield is time given away.
- **Panel B (Off-ball run):** Match 1986691, 22:36. Auckland FC run ahead of the ball (1.5 s horizon; 3.5 m actual gap). The nearest Western Sydney defender at run start (2, dashed orange lens) cannot reach the 3 m ring, while the best-placed defender (1, solid blue lens) has a 1.50 s reaction budget. Six guessed defenders are grey and unnamed ([ADR 0007](docs/adr/0007-seen-or-guessed.md)).

Both clips come from fixed rules, so named **seen** (on-camera) players appear at their worst: Panel A has the most seen defenders who could have been back before a shot or box entry and were not; Panel B has the largest reaction budget among targeted coachable runs (`>= 1.2 s`) with seen runner, best-placed and nearest defender where the nearest cannot reach ([ADR 0014](docs/adr/0014-players-in-one-moment.md)).

## How it works

Both slices share a strictly past-only smoothed start velocity (`0.5 s` window, `0.2 s` lag) and a shared `7.9 m/s` top-speed default ([ADR 0004](docs/adr/0004-shared-top-speed.md), not calibrated).

- **Transitions:** towards goal, a defender starting at speed `u` with max acceleration `a` covers at most `D(t) = integral of min(u + a·s, max(v, u)) ds` from `0` to `t`. His **possible time** is the first `t` reaching the ball plus 1 m. On 6 calibration matches, `a = 5.0 m/s²` was locked at `<= 1%` violations ([ADR 0011](docs/adr/0011-phase-2-lock.md)). Theorems 1–3 (`docs/PROOF.md`) never broke on data.
- **Off-ball runs:** over horizon `T >= 0.5 s`, a defender's 2D reachable set is the **reachable lens** intersecting his momentum drift disc and sprint disc. On the same 6 matches, `a = 5.0 m/s²`, `velocity_margin = 0.25 m/s`, and `position_margin = 0.1 m` were locked at `<= 1%` pair violations ([ADR 0016](docs/adr/0016-runreach-lock.md)), classifying each run as `tracked`, `unreachable`, or `coachable`.

## Does it hold on new matches?

![Panel A: 14-match holdout proof for transitions; Panel B: 14-match holdout proof for off-ball runs](docs/figures/proof.png)

Run once on the 14 held-out matches:

- **Transitions (1,626 recoveries):** players beat their possible time on **1.23%** [0.6, 1.9] (narrowly above the 1% target; holds on about 99%). Constant speed (`5.5 m/s`, calibrated): 2.4% wrong, 0.28 s looser. Top speed only: 0% wrong, 0.75 s looser. 1D `unravelsports` `time_to_intercept` (`0 s`, failing the 1% rule): 14.4% wrong, 0.10 s tighter.
- **Off-ball runs (6,334 judged, 4,724 free, 69,674 pairs):** pair violations are **1.08%** (holds on about 99%); tracked-run soundness is **99.88%** [99.69, 100.0]. The lens proves **22.9%** [21.1, 24.9] of free runs unreachable versus speed-only disc 10.7% (+12.2 pp), drift disc 21.4% (+1.5 pp), and 2D `time_to_intercept` 40.3% at 17.7% pair violations. On coachable runs (3,643), the nearest defender at run start is not best-placed on **45.8%** [44.2, 47.4] and cannot reach on **5.5%** [4.9, 6.1].

Two pre-registered tests (`PREREG.md`) failed: missed recoveries did not predict danger (odds ratio 0.75 [0.59, 0.91]), and getting back did not repeat as a player trait (ICC 0.03 [-0.14, 0.19]). No player is rated or ranked across moments ([ADR 0014](docs/adr/0014-players-in-one-moment.md)).

## Club workflow

SkillCorner Game Intelligence, Hudl Sportscode, and Metrica Play already surface, tag, and visualize clips. `recovery-clock` sits between tracking data and the video room, adding the physical counterfactual layer absent from `kloppy`, `databallpy`, `unravelsports`, `floodlight`, and SkillCorner labels (`mise run gap-check`), and exporting a single-match shortlist plus a Sportscode/Metrica-ready `timeline.csv` (`start_seconds,end_seconds,category,summary`).

## Install and reproduce

In Python 3.11+ (core modules need only `numpy` and `pandas`):

```bash
git clone https://github.com/sunggatalimbetov/recovery-clock && cd recovery-clock
python -m venv .venv && source .venv/bin/activate
pip install ".[kloppy,replay]"
bash scripts/fetch_data.sh ~/recovery-data
recovery-clock-evaluate --data-dir ~/recovery-data/check --out out/check
python scripts/runreach_evaluate.py --data-dir ~/recovery-data/check --out out/runreach-check
recovery-clock-proof-figure --results out/check/results.json --runreach-results out/runreach-check/results.json --out out/proof.png
recovery-clock-figure --data-dir ~/recovery-data/build --with-run --out out/moment.png
recovery-clock-debrief --match-dir ~/recovery-data/build/1886347 --out out/debrief
recovery-clock-replay --data-dir ~/recovery-data/build --out out/replay.gif
```

Both slices import independently from `recovery_clock` (with `kloppy_adapter` for other providers).

## Limits

- **Physical, not tactical:** answers whether a defender could get goal-side or reach a run in time, not whether his role was to track back, hold shape, or mark another player.
- **Smoothing & 1D line:** start positions use a `0.5 s` centred average (`0.2 s` after onset); start speeds use none. Transition reach is 1D goal-ward, so sideways movement keeps the bound valid but may loosen it.
- **Camera coverage:** guessed players are grey and never named ([ADR 0007](docs/adr/0007-seen-or-guessed.md)).

MIT licence. Full method: [`docs/PROOF.md`](docs/PROOF.md); decisions: [`docs/adr/`](docs/adr/).
