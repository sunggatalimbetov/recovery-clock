# Plan

## Destination

By **17 Dec 2026**, submit `recovery-clock` to the SkillCorner x PySport Analytics Cup 2.0. That means a public repo with an MIT licence that installs and runs on SkillCorner's open data in a clean environment, a README of at most 1,000 words with at most two figures, and a video of at most 3 minutes voiced by the author. The upstream PR to databallpy and the PyPI release come after submission ([ADR 0001](adr/0001-scope-and-done.md)).

## How we work

- Phases run in order. Each ends with a **check**. The next phase starts only after the check passes and the author approves.
- Inside a phase, work is small vertical slices: one test-first PR per change, each in its own worktree.
- Each PR gets a separate read-only review. Findings are fixed in the same PR. The PR merges once CI is green ([ADR 0010](adr/0010-workflow.md)).
- Every claim in the README must trace to a test, a property check or a pre-registered result.

## Phases

| # | Phase | Dates | Work | Check |
|---|---|---|---|---|
| 1 | Set up | 1 Dec | Repo, documents, quality gates and CI, prototype imported. | CI green on `main`. |
| 2 | Fix | 2 to 3 Dec | Past-only start velocity, one shared top speed, "99%-valid bound" wording with a stronger time-level test, seen-or-guessed marking. Each fix starts with a failing test. Recalibrate on the 6 build matches and lock the numbers. | All tests green. Locked numbers recorded in `docs/PROOF.md`. |
| 3 | Answer | 4 to 6 Dec | Write `PREREG.md` in full, merge it, then run both open-question tests once. | Results written in `docs/PROOF.md`. Claims narrowed if a test failed ([ADR 0006](adr/0006-preregistered-questions.md)). |
| 4 | Build out | 7 to 10 Dec | kloppy adapter with a parity test, the moment figure, the proof figure, the animated replay. Add the gap-check script and the rival scripts so `docs/PROOF.md` sections 5 and 9 can be rerun from this repo. | Real-data CI run green. Both figures final. |
| 5 | Review | 11 to 12 Dec | Independent review agent on the whole repo, clean install from scratch, coding-rules sweep. | No open must-fix findings. |
| 6 | Ship | 13 to 17 Dec | README, video recorded by the author, repo made public, submission. | Submitted. |

After submission: databallpy PR, PyPI release ([ADR 0009](adr/0009-upstream-target.md)).

## Known problems carried into phase 2

From the exploration verifier, on the 14 held-out matches:

1. The centred 0.5 s smoothing uses up to 0.25 s of positions after the loss. About 0.17 s of the claimed tightness comes from that. Fixed in PR #9: start velocity is past-only. The start position still comes from the centred track.
2. The player's own season top speed (psv99) adds nothing over one league value. Fixed in PR #10: one shared top speed, 7.9 m/s by default.
3. "Guaranteed" overstates it: the bound held on 99.2% of recoveries. The time-level property test misses a 3% under-reach. Fixed in PR #12: docs say "99%-valid bound"; the property tests always include the flat-out run.
4. Off-camera players are not marked, and the prototype figure names two of them. Fixed in PR #11: records carry seen at the loss and at the end.

From the review of the imported code (PR #1):

5. Calibration steps through the acceleration and rival-speed grids in lockstep, so the last two rival speeds are never tried. It also crashes when no value meets the 1% rule. Fixed in PR #4.
6. Loss detection: the first possession of period 2 can count as a loss, a missing first-in-possession flag counts as true, and a missing attacking side becomes -1. None of these occurs in the 20 open-data matches; the adapter now stops on blank or unknown values and never pairs possessions across half time. Fixed in PR #5.
7. Windows are not cut at the period end, so defenders near half time are silently dropped. Skipped by the author's decision (30 Nov): at most 2 of 3050 losses in the 20 open-data matches have a window that crosses half time.
8. The team clock counts only defenders caught upfield. Decided 30 Nov: the count stays. The README and every figure must say "of the defenders caught upfield", as the glossary does.
9. The figure tool picks the first shot by either team and can crash when a window is too short. Checked 30 Nov on the 20 matches: no crash, and only the regaining team has the ball inside a window. The real issue: the picked shot is not found in 4 matches and falls after the 8 s window in 6 more. Moved to phase 4: the new moment figure requires the shot inside the window. Fixed in PR #20: the figure picks a counter whose shot or box entry falls inside the drawn window.
10. Two different "well detected" thresholds (0.5 and 0.8). Replaced by the seen-or-guessed rule ([ADR 0007](adr/0007-seen-or-guessed.md)). Fixed in PR #11: records carry seen at the loss and at the end.
11. The aggregates folder layout is hard-coded outside the adapter. Goes away with the shared top speed ([ADR 0004](adr/0004-shared-top-speed.md)). Fixed in PR #10: the aggregates file is no longer read.
12. `matplotlib.use("Agg")` runs on import and changes the backend for every user. Move it into the figure command. Fixed in PR #7.
13. The property tests never start a player above his top speed, so that branch of the envelope is untested. Fixed in PR #8.

## Out of scope

- Off-ball run blame (exploration entry D). It shares the reach maths and may become a later PR.
- Any predictive claim not in `PREREG.md`.
- Body pose, broadcast video, any data beyond SkillCorner's open data.

## Risks

- The outcome test may be null. The exploration already found that danger after a loss follows where the ball is lost (`docs/PROOF.md`, killed idea K8). If so, the tool ships as a hindsight video-room tool.
- The 14 held-out matches have been looked at once. They were never used to choose a number, but new claims must be pre-registered.
- Video recording needs the author's time in phase 6.
