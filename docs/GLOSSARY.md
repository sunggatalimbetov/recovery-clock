# Glossary

One meaning per word. Code, tests and docs use these words. Entries marked *(phase 2)* describe the design after phase 2; the prototype differs until then (`docs/PLAN.md`).

| Term | Meaning |
|---|---|
| **loss** | A change of team possession that starts with an opponent's recovery or interception (SkillCorner `start_type` recovery or pass_interception). Restarts and set pieces are not losses. Time 0 of a window. |
| **losing team** | The team that lost the ball. Its outfield players are the defenders we track. |
| **defender** | An outfield player of the losing team. Goalkeepers are excluded. |
| **possession timeline** | One match's player possessions, read from the events, checked and sorted once. Losses, attack directions and danger all come from it. |
| **match session** | One match folder opened once: its metadata, tracking, possession timeline, losses and attack directions. Every command starts from one. |
| **danger** | After a loss, the team that won the ball shoots or ends a possession in the penalty box within 15 s, before the losing team wins it back. Each loss has at most one first danger: its frame and whether it was a shot or a box entry. |
| **window** | The time after a loss that we study: up to 8 s, ended early if the losing team wins the ball back, or *(phase 2)* the period ends. Windows shorter than 2 s are skipped. |
| **loss outcome** | What the code made of one loss: its window, its recovery records, and why it was dropped if it was (no attack direction, window shorter than 2 s, or ball missing for the whole window). |
| **goal-ward** | The direction towards the losing team's own goal. Positions are measured along it. |
| **goal-side** | A defender is goal-side when he is at least the margin (1 m) closer to his own goal than the ball. |
| **caught upfield** | A defender who needs to cover at least 0.5 m to be goal-side at the loss. Only these get a recovery record. |
| **could be back** (possible time) | The earliest time the defender could be goal-side if he ran as fast as the limits allow from his real state at the loss. Written `T*`. |
| **was back** (actual time) | The first time the defender was goal-side in the tracking data. Written `T`. Missing if it never happened in the window. |
| **recovery debt** | Seconds given away: actual time (or the window end) minus possible time. |
| **envelope** | The furthest goal-ward distance a player can cover by each time under the acceleration and speed limits. The possible time comes from it. |
| **acceleration limit** | Maximum goal-ward acceleration, `a`. Calibrated, then locked. |
| **top speed** | Maximum goal-ward speed. *(phase 2)* One shared default; callers may pass one per player. |
| **start velocity** | The defender's goal-ward speed at the loss. *(phase 2)* Measured from past positions only. |
| **violation** | A recovery where the actual time is earlier than the possible time. Calibration keeps violations at or under 1% on build (0.7%); on the held-out check matches they were 1.2%. Say "holds on about 99% of recoveries", never "guaranteed". |
| **team clock** | For each time in the window, how many of the defenders caught upfield could be back and how many were back. |
| **seen** | The camera detected the player at that frame (`is_detected`). Each record is marked seen or not at the loss and at the end: the moment he got back, or the window end if he never did. |
| **seen at both** | Seen at the loss and at the end. Only such players are named in figures or player results ([ADR 0007](adr/0007-seen-or-guessed.md)). |
| **guessed** | Not known to be seen: the provider extrapolated the player's position because he was off camera, or the input has no detection flag (kloppy, [ADR 0007](adr/0007-seen-or-guessed.md)). |
| **rival** | A simpler method answering the same question: constant speed, top speed only, and time to intercept (unravelsports `time_to_intercept` in one direction: keep the start speed while reacting, pay a turning cost if running away from goal, then run at top speed). |
| **build matches** | The 6 matches used to set numbers. |
| **check matches** | The other 14 matches. Never used to set a number. |
| **lock** | Fix a number in code and docs before any test that uses it. Never changed after seeing a result. |
| **reachable lens** | The 2D set of pitch positions a defender can reach within a run's horizon under the acceleration limit, top speed and coasting reaction delay: the intersection of the drift disc and the sprint disc. |
| **reaction budget** | The latest coasting reaction delay (in seconds, within the run's horizon) from which a defender's reachable lens still reaches the runner within the reach distance (3.0 m by default). |
| **tracked** | An off-ball run verdict where the nearest actual defender at the critical frame is within the reach distance (3.0 m by default) of the runner. |
| **unreachable** | An off-ball run verdict where the run is not tracked and no defender's reachable lens reaches within the reach distance of the runner at the critical frame (a proven shape problem). |
| **coachable** | An off-ball run verdict where the run is not tracked and at least one defender's reachable lens reaches within the reach distance of the runner at the critical frame, naming the deterministically chosen best-placed seen defender and his reaction budget. |
| **minimum horizon** | The shortest allowed duration (0.5 s by default) between a run's start frame and critical frame; shorter runs are dropped with an explicit drop reason. |

## Names in code and outputs

Aliases, not new terms: some code and output names predate this glossary. They are kept because saved results, scripts and `docs/PROOF.md` read them.

- `envelope_time`: the possible time.
- `max_speed`, `max_acceleration`: the top speed and the acceleration limit (`a`).
- `ci_low`, `ci_high`: the ends of a 95% interval; `n`: the number of units it is computed over; `r`: a correlation.
- `loss_frame`, `frame_number`: the provider's frame number of the loss, an identifier. `start_index`, `end_index`: rows of the tracking arrays. Neither is ever a duration.
