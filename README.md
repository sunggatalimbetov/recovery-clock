# recovery-clock

After a ball loss, which defenders could have got back between the ball and their own goal before the chance, and which did?

When a team loses the ball, some outfield players are caught upfield, ahead of the ball. For each, `recovery-clock` gives the earliest he **could** have been goal-side (1 m nearer his own goal than the ball), from his position and speed at the loss and limits on acceleration and speed, and when he **was**. It uses the ball's real path, so it explains a counter after the fact: a hindsight tool for the video room.

Built for the SkillCorner x PySport Analytics Cup 2.0 on SkillCorner's 20 open A-League matches.

## Example: one counter

![Match 2007721: could versus actual recovery clock](docs/figures/moment.png)

Match 2007721, 6:21. CC Mariners lose the ball and Auckland FC reach the box 7.8 s later. Of the 8 defenders caught upfield (1 off camera), all 8 could have been back goal-side by then; 3 got there. The right panel is the team clock of the defenders caught upfield: blue counts who could be back, red who was, and the shaded gap is time given away. Off-camera players are grey and unnamed.

The moment was chosen by a fixed rule, so the players named in it are seen at their worst: among losses followed by a shot or box entry, it has the most on-camera defenders who could have been back in time and were not.

For a club, this turns "should we have got back?" into a measured answer per player in the debrief, from tracking it already receives. In the 6 calibration matches, 61% of physically possible recoveries never happened.

## How it works

Everything is measured along one line, towards the losing team's goal. A defender starts with his real goal-ward speed `u`. He can speed up by at most `a` per second, up to top speed `v` (or `u`, if he is already faster). So by time `t` he can cover at most

```
D(t) = integral of min(u + a·s, max(v, u)) ds from 0 to t
```

He needs to cover the gap to the ball's real path plus the 1 m margin, `R(t)`. His **could** time is the first `t` with `D(t) ≥ R(t)`; his **was** time is when his tracked position first gets there.

If he stays within the limits, the was time cannot come before the could time (Theorem 1 in [`docs/PROOF.md`](docs/PROOF.md), property-tested). The could time is never looser than "distance over top speed" (Theorem 2), and the team clock never shows fewer players able to be back than were (Theorem 3); neither broke on the data.

The acceleration limit was set on 6 matches as the tightest value players beat on at most 1% of recoveries: `a = 5.0 m/s²`. Top speed is a shared 7.9 m/s default ([ADR 0004](docs/adr/0004-shared-top-speed.md)). Both were locked before measuring the other 14 matches ([ADR 0011](docs/adr/0011-phase-2-lock.md)).

## Does it hold on new matches?

![Wrong rate against looseness for four methods on the 14 matches not used to set the limits](docs/figures/proof.png)

On the 14 other matches, run once (1,626 recoveries):

- Players beat their could time on 1.23% of recoveries [0.6, 1.9], narrowly missing the 1% target set before the run: the bound holds on about 99%.
- A constant-speed method, with its speed (5.5 m/s) set by the same 1% rule, is wrong on 2.4% and 0.28 s looser.
- "Distance over top speed" is never wrong but 0.75 s looser.
- A one-direction version of unravelsports' `time_to_intercept` (reaction time 0 s) is 0.10 s tighter but wrong on 14.4%: its turning cost makes it too late for defenders running away from goal at the loss.

Intervals and the 6 calibration matches: [`docs/PROOF.md`](docs/PROOF.md), sections 4 and 11.

## Two tests that failed

Two questions were registered in [`PREREG.md`](PREREG.md) before they ran. Both failed:

- Do missed recoveries predict danger? No: more misses went with less danger (odds ratio 0.75 [0.59, 0.91]). Nothing here claims that missed recoveries cause or forecast chances.
- Is getting back a stable player trait? No sign: it barely repeats from match to match (ICC 0.03 [-0.14, 0.19]). No player is rated or ranked across moments or matches ([ADR 0014](docs/adr/0014-players-in-one-moment.md)).

## Install and reproduce

In a clean Python 3.11+ environment:

```bash
git clone https://github.com/sunggatalimbetov/recovery-clock
cd recovery-clock
python -m venv .venv && source .venv/bin/activate
pip install ".[kloppy,replay]"
bash scripts/fetch_data.sh ~/recovery-data
```

This downloads the 20 matches at a pinned [opendata](https://github.com/SkillCorner/opendata) commit into `build` (6 calibration matches) and `check` (the other 14). Then:

```bash
recovery-clock-calibrate --data-dir ~/recovery-data/build --out out/calibration
recovery-clock-evaluate --data-dir ~/recovery-data/check --out out/check
recovery-clock-proof-figure --results out/check/results.json --out out/proof.png
recovery-clock-figure --data-dir ~/recovery-data/build --out out/moment.png
recovery-clock-replay --data-dir ~/recovery-data/build --out out/replay.gif
recovery-clock-replay --data-dir ~/recovery-data/build ~/recovery-data/check --state got-back --out out/got-back.gif
recovery-clock-replay --data-dir ~/recovery-data/build ~/recovery-data/check --state too-fast --out out/too-fast.gif
```

These reproduce the locked values, results and figures. MP4 replays need [ffmpeg](https://ffmpeg.org/); GIFs do not.

Other providers work through kloppy, given a table of losses (`frame`, `period`, `losing_team_id`, `regain_frame`):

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

Each row is one defender at one loss; `envelope_time` is the could time and `actual_time` the was time.

## Why this is new

kloppy, databallpy, unravelsports, floodlight and SkillCorner's event labels offer pitch control, pressure and intercept times (`mise run gap-check`). None gives each defender, after a loss, a physical limit on when he could be goal-side of the moving ball.

## Limits

- One line only: running sideways makes getting back harder, so the bound stays valid but may be loose.
- The start position is a 0.5 s average centred on the loss, so it uses 0.2 s of tracking after it; the start speed uses none.

## Next

PyPI release and upstream pull requests to kloppy and databallpy ([ADR 0015](docs/adr/0015-unified-reachability-and-slices.md)). Core modules need only numpy and pandas.

MIT licence. Full method: [`docs/PROOF.md`](docs/PROOF.md); decisions: [`docs/adr/`](docs/adr/).
