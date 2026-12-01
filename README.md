# recovery-clock

**After a ball loss, who could have been back goal-side before the chance, and who was?**

`recovery-clock` gives every defender caught upfield at a ball loss two times: the earliest he *could* have been goal-side of the ball, from a physics bound on his real state at the loss, and when he *was*. It is a hindsight tool for the video room. It explains a counter that already happened; it does not forecast danger or rate players (see "What it is not").

Built for the SkillCorner x PySport Analytics Cup 2.0 on SkillCorner's open A-League tracking data.

## Example: one counter

![Match 2007721: could versus actual recovery clock](docs/figures/moment.png)

Match 2007721, 6:21. CC Mariners lose the ball and Auckland FC reach the box 7.8 s later. All 8 defenders caught upfield could have been back goal-side by then; 3 got there. The right panel is the team clock: blue counts who could be back, red who was, and the shaded gap is time given away. Off-camera players, whose positions SkillCorner extrapolates, are grey and never named.

A fixed rule picked this moment on the build matches: among losses followed by a shot or box entry, the one with the most seen defenders who could have been back before the danger and were not. The players named in it are shown at a bad moment by design.

## How it works

Work along one axis: towards the losing team's own goal. For a defender with goal-ward speed `u` at the loss, the furthest he can cover by time `t` is

```
D(t) = integral of min(u + a·s, v) ds from 0 to t
```

with acceleration limit `a` and top speed `v` (or `u`, if he is already faster). He has to cover the gap to the ball's real path plus a 1 m margin, `R(t)`. His possible time is the first `t` with `D(t) ≥ R(t)`; his actual time is when his tracked position first gets there.

If no player beats the two limits, the actual time can never be earlier than the possible time (Theorem 1 in [`docs/PROOF.md`](docs/PROOF.md)). Property tests check it on random runs and ball paths. The bound is never looser than "distance over top speed", and the team clock inherits it (Theorems 2 and 3, 0 breaches on the data).

Two numbers were calibrated on 6 build matches by one rule, the tightest value with at most 1% violations, then locked and never tuned on the other 14: `a = 5.0 m/s²` and a shared top speed of 7.9 m/s ([ADR 0011](docs/adr/0011-phase-2-lock.md)).

## Does the bound hold?

![Violation rate against looseness for four methods on 14 held-out matches](docs/figures/proof.png)

On the 14 held-out matches, run once with the locked numbers (1,626 recoveries):

- Players beat the envelope's possible time on 1.23% of recoveries [0.6, 1.9]. That narrowly misses the 1% rule written before the run, so the bound holds on about 99% of recoveries, not on all of them.
- A constant-speed rival calibrated the same way (5.5 m/s) is beaten on 2.4%, and the envelope is 0.28 s tighter.
- "Distance over top speed" is never beaten, but it is 0.75 s looser than the envelope.
- A one-direction version of unravelsports' `time_to_intercept` is beaten on 14.4%: its turning cost is too slow for defenders running upfield at the loss.

Intervals and build results: [`docs/PROOF.md`](docs/PROOF.md), sections 4 and 11.

## What it is not

Two questions were pre-registered in [`PREREG.md`](PREREG.md) before they ran, and both failed their pass marks:

- Do missed recoveries predict danger? No. The odds ratio per extra missed recovery was 0.75 [0.59, 0.91]: more misses went with less danger. Nothing here claims that debt causes or predicts chances.
- Is recovery debt a player trait? We found no evidence: match-to-match ICC 0.03 [-0.14, 0.19]. No player is rated, scored or ranked across moments or matches ([ADR 0014](docs/adr/0014-players-in-one-moment.md)).

## Install and reproduce

In a clean Python 3.11+ environment:

```bash
git clone https://github.com/sunggatalimbetov/recovery-clock
cd recovery-clock
python -m venv .venv && source .venv/bin/activate
pip install ".[kloppy,replay]"
bash scripts/fetch_data.sh ~/recovery-data
```

`fetch_data.sh` downloads the 20 open matches at a pinned commit of SkillCorner's [opendata](https://github.com/SkillCorner/opendata) repo and splits them into `build` (6) and `check` (14) as in [ADR 0005](docs/adr/0005-calibrate-then-lock.md). Then:

```bash
recovery-clock-calibrate --data-dir ~/recovery-data/build --out out/calibration
recovery-clock-evaluate --data-dir ~/recovery-data/check --out out/check
recovery-clock-proof-figure --results out/check/results.json --out out/proof.png
recovery-clock-figure --data-dir ~/recovery-data/build --out out/moment.png
recovery-clock-replay --data-dir ~/recovery-data/build --out out/replay.gif
```

These reproduce the locked numbers, the held-out results and both figures. MP4 replays need [ffmpeg](https://ffmpeg.org/); GIFs do not. `recovery-clock-open-questions` reruns the pre-registered tests (question 2 reads all 20 matches from one folder).

Any tracking that kloppy reads works too, given a table of losses (`frame`, `period`, `losing_team_id`, `regain_frame`):

```python
from recovery_clock.kloppy_adapter import (
    attack_signs_from_goalkeepers,
    losses_from_table,
    match_tracking_from_kloppy,
)
from recovery_clock.match_model import RecoverySettings
from recovery_clock.recovery import match_recovery_records

match = match_tracking_from_kloppy(dataset, match_id="my-match")
records = match_recovery_records(
    match, losses_from_table(losses), attack_signs_from_goalkeepers(match), RecoverySettings()
)
```

Each row is one defender at one loss, with `envelope_time` (possible) and `actual_time`.

## Why this is new

We searched kloppy, databallpy, unravelsports, floodlight and SkillCorner's event labels (`mise run gap-check`). They have pitch control, pressure and intercept times. None gives each defender, after a loss, a physical bound on when he could be goal-side of the moving ball, and `time_to_intercept` is not a valid one (above).

## Limits

- One dimension: sideways running only makes getting back harder, so the bound stays valid but may be loose.
- The start position is smoothed over a centred 0.5 s window, so it uses 0.2 s of frames after the loss; the start speed uses none.
- Data read through kloppy has no camera flag, so every player counts as guessed and none is named.

## Next

After the cup: a pull request adding the core to databallpy as a features module, and a PyPI release ([ADR 0009](docs/adr/0009-upstream-target.md)). The core needs only numpy and pandas.

MIT licence. Method and decisions: [`docs/PROOF.md`](docs/PROOF.md), [`docs/adr/`](docs/adr/), [`docs/GLOSSARY.md`](docs/GLOSSARY.md).
