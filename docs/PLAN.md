# Plan

## Destination

By **17 Dec 2026**, submit `recovery-clock` to the SkillCorner x PySport Analytics Cup 2.0. That means a public repo with an MIT licence that installs and runs on SkillCorner's open data in a clean environment, a README of at most 1,000 words with at most two figures, and a video of at most 3 minutes voiced by the author ([ADR 0001](adr/0001-scope-and-done.md)). Under [ADR 0015](adr/0015-unified-reachability-and-slices.md), the submission also includes the independent off-ball run reachability slice (`runreach`), the single-match analyst debrief workflow, a live PyPI release, and upstream PRs to `kloppy` and `databallpy` before submission.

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

Timing of PyPI release and upstream PRs moved ahead of submission by [ADR 0015](adr/0015-unified-reachability-and-slices.md) (superseding [ADR 0009](adr/0009-upstream-target.md) timing).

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

## Phase 5 findings (review of `main` at 125b194, 1 Dec 2026)

Clean install from a fresh clone (`pip install ".[kloppy,replay]"`) passed: all six commands run and reproduce 5.0 / 5.5 / 0.15 (the locked values at 125b194; the rival is now 0 s, ADR 0013), 0.67% and 0.37 s on build. Work each item test-first where code changes, one PR per item, explained to the author before it starts.

1. **Must-fix. Decision (author, 1 Dec): replace the rival with a faithful one-dimensional goal-ward version of `time_to_intercept`; renaming the current one was rejected.** The reaction-delay rival is not unravelsports `time_to_intercept` (1.2.1). The real formula is `t = |u|·angle/π + τ + |d2 − (p1 + v1·τ)| / v_max`: the player keeps his start velocity during the reaction time, pays a turning term, then runs at top speed in a straight line. Ours stands still for τ. Build a faithful one-dimensional goal-ward version, calibrate τ on the 6 build matches only by the 1% rule (tightest value with at most 1% violations, ADR 0005), lock it in a new ADR (superseding ADR 0012's description), measure it once on the check matches, and redo PROOF sections 3, 5 and 11 and the proof figure. Until then, no document may call the current rival `time_to_intercept`. **Done 1 Dec (PRs #27 to #29): no reaction time met the 1% rule on build, so it is locked at 0 s and reported as failing (ADR 0013); on the check matches it misses on 14.4%.**
2. PROOF section 10, question 1 (does debt predict danger): add a second untested reading next to the existing one. The debt measure uses the hindsight ball path, so fast counters push the possible time past 3 s and fewer recoveries can count as missed; the odds ratio can fall below 1 partly by construction. **Done 1 Dec (PR #30).**
3. PROOF consistency: make section 8 say 1.23% on the check matches, matching section 11 (it still says the bound held at 0.8%); the header calls sections 5 to 8 prototype history though 5 and 6 are rerun; section 2 says no frame after the loss is used, but the start position comes from the centred track (disclose it there, not only in item 1 above). **Done 1 Dec (PR #31).**
4. Reproducibility: the section 3 command lacks `--out`; add a script that downloads the 20 matches at a pinned opendata commit and builds the build and check folders from the ADR 0005 split; record that commit in PROOF; label sections 7 and 9 as exploration history with no command in this repo. **Done 1 Dec (PR #32).**
5. Figures and the replay list named players with "could, did" times and the picker scores moments by failures, while PROOF section 10 says players are never ranked or scored in figures or the video. Reword the commitment: no player rating or ranking across moments; one moment may show what each seen player did. **Done 1 Dec (PR #33, ADR 0014).**
6. Proof figure: the title hard-codes "held-out matches"; take the description and the method settings from `results.json`, not `RecoverySettings()`. **Done 1 Dec (PR #34): settings and counts come from `results.json`; the title says "N matches" and the caption names which.**
7. `pyproject.toml`: add `license`, `license-files`, `authors` and `urls`; document that MP4 output needs a system ffmpeg (GIF does not). **Done 1 Dec (PR #35).**
8. Nit: kloppy input marks every player not seen, so reports call 100% guessed; ADR 0007 promised "unknown". Add an ADR 0007 note or report it as unknown. **Done 1 Dec (PR #36): ADR 0007 note, kloppy input stays all guessed.**
9. Nit: the `not-iterable` type-check override for `figure_cli.py` is stale; remove it, and drop the "fixed in phase 2" baseline comments that no longer apply. **Done 1 Dec (PR #37): all three type-check exceptions removed, the code fixed instead.**
10. Nits: PROOF section 2 says 9 property tests (7 use hypothesis); PREREG quotes the prototype's build split-half r = -0.03 while section 4 now says 0.01 (add one line to PROOF section 4 explaining the gap; PREREG itself is frozen); K8's 65 positives against PREREG's 83 on the same 726 losses need one line on the different outcome definitions; add a test that an achieved recovery with no possible time counts as a violation (the rule section 11 relies on). **Done 1 Dec (PR #38).**

Coding-rules sweep (1 Dec 2026): two read-only agents checked the code against the rules tooling cannot check. Long functions were split with every output on the build matches byte-identical (PRs #39, #40); ruff now caps functions at 15 statements. Not changed, by the author's decision: frame numbers inside the code (every duration in settings and outputs is already in seconds; frame numbers only name moments, and the rule now says so) and output key names (mapped in the glossary instead). Remaining judgement-only findings were left as they are.

Phase 6 README (1 Dec 2026, PR #42): 993 words with both figures under `docs/figures/`; every command checked in a clean environment.

## Unified reachability expansion ([ADR 0015](adr/0015-unified-reachability-and-slices.md), issue #52)

Execution order, one small test-first PR per ticket with read-only review:

1. Governance and slice isolation (#53): [ADR 0015](adr/0015-unified-reachability-and-slices.md), [ADR 0010](adr/0010-workflow.md) new test points (`match_run_verdicts`, `match_debrief`), updated plan and glossary, and `import-linter` mutual slice isolation between the transition slice and `runreach`.
2. Rebase and land PR #44 (#54): 3-state transition replay picker (`time-given-away`, `got-back`, `too-fast`).
3. Off-ball run reachability core slice (#56): 2D reachable lens, exact distance, bisected reaction budget, and `match_run_verdicts` with Hypothesis property tests and hand-computed small-match tests.
4. SkillCorner off-ball runs, rivals, calibration and holdout proof (#57): SkillCorner `off_ball_run` / `passing_option` loading, four honest rivals, build-only calibration locked in ADR 0016, single 14-match check run, and `docs/PROOF.md` update.
5. Public top-level API and `kloppy` parity (#58): package-root exports for both slices, `kloppy` loss derivation from `ball_owning_team`, and `kloppy` runs-table loader.
6. Single-match analyst debrief (#59): `match_debrief` and `recovery-clock-debrief` CLI writing a structured shortlist and Sportscode/Metrica-compatible CSV timeline without player rankings ([ADR 0014](adr/0014-players-in-one-moment.md)).
7. Two-panel README figures and final README (#60): upgraded two-panel figures and final README of at most 1,000 words with at most two figures.
8. Live open-source release (#55, #61): upstream `kloppy` PR preserving `is_detected`, PyPI publication of `recovery-clock`, and upstream `databallpy` PR.
9. Final submission (#62): 3-minute author-voiced video, clean-environment pre-flight check, public repo, submission.

## Out of scope

- Any predictive claim not in `PREREG.md` ([ADR 0006](adr/0006-preregistered-questions.md)).
- Cross-moment or cross-match player ratings, leaderboards or rankings ([ADR 0014](adr/0014-players-in-one-moment.md)).
- Recalibrating or modifying any locked Recovery Clock parameter (`a = 5.0 m/s^2`, rival `5.5 m/s`, rival reaction time `0 s`, top speed `7.9 m/s`) or editing `PREREG.md` outside dated addenda.
- Aerial control, interception tubes, body pose, broadcast video, or any data beyond SkillCorner's open data.

## Risks

- The outcome test may be null. The exploration already found that danger after a loss follows where the ball is lost (`docs/PROOF.md`, killed idea K8). If so, the tool ships as a hindsight video-room tool.
- The 14 held-out matches have been looked at once. They were never used to choose a number, but new claims must be pre-registered.
- Video recording needs the author's time in phase 6.
