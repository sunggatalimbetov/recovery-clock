# RESPONSIBILITIES

One line per function or class. Core modules know nothing about SkillCorner; only `skillcorner_adapter.py` reads SkillCorner files.

## src/recovery_clock/envelope.py (core maths)
- `reachable_goalward_distance`: furthest a player can move towards his own goal by each time, given start speed, max acceleration and max speed.
- `constant_speed_distance`: distance covered at one constant speed (the rival bounds).
- `time_to_intercept_distance`: furthest goal-ward reach under a one-direction unravelsports `time_to_intercept`: keep the start speed while reacting, pay the turning cost, then run at top speed.
- `first_time_reaching`: first time a reachable distance covers the required distance, or NaN.
- `first_goal_side_time`: first time a real track is goal-side of the ball by the margin, or NaN.
- `required_goalward_distance`: how far a player must move towards goal, at each time, to be goal-side of the moving ball.

## src/recovery_clock/team_clock.py (core maths)
- `goal_side_counts`: how many defenders have reached goal-side by each time.
- `kth_recovery_time`: time at which the k-th defender reaches goal-side, or NaN.

## src/recovery_clock/record_measures.py
- `seen_at_both`: whether each record was seen at the loss and at the end.
- `recovery_debt`: seconds each record gave away: actual time, or the window end, minus possible time.
- `could_be_back_by`: whether each record could be back by a time; a missing possible time never counts.
- `was_back_by`: whether each record was back by a time; a missing actual time never counts.
- `could_be_back_count`: how many records could be back by a time.
- `was_back_count`: how many records were back by a time.
- `could_be_back_counts`: how many records could be back by each of several times.
- `was_back_counts`: how many records were back by each of several times.

## src/recovery_clock/attack_direction.py
- `AttackDirection`: which way the losing team attacks in one period, as a sign on x.
- `goalward`: turns raw x into distance towards the losing team's own goal.
- `display`: flips raw x and y together so the losing team defends the left goal in drawings.
- `MissingAttackDirectionError`: a loss that must have an attack direction has none.
- `loss_attack_direction`: the attack direction of a loss's losing team in its period, or None when unknown.
- `known_attack_direction`: the attack direction of a loss that must have one, or a clear error.

## src/recovery_clock/kinematics.py
- `seconds_to_frames`: converts a duration in seconds to a whole number of frames (at least one).
- `smooth_positions`: centred moving average of positions over a window given in seconds.
- `trailing_smooth_positions`: moving average of positions over the previous window in seconds, never using later frames.
- `backward_velocity`: velocity from the displacement over the previous lag in seconds.
- `interpolate_gaps`: fills missing values linearly.

## src/recovery_clock/match_model.py
- `MatchTracking`: provider-agnostic tracking arrays for one match.
- `PossessionLoss`: one loss of the ball, its period, the losing team and when the window must end.
- `RecoverySettings`: all tunable constants in seconds, metres and metres per second.
- `TransitionWindow`: goal-ward tracks of the losing team and the ball after one loss.
- `blank_tracking_arrays`: a blank tracking grid for a frame span and a player count: frame numbers, periods 0, positions NaN, nobody seen.

## src/recovery_clock/runreach/lens.py (off-ball run core maths)
- `RunReachSettings`: tunable and locked constants for 2D off-ball run reachability.
- `ReachLens`: the drift disc and sprint disc whose intersection is each defender's reachable 2D lens.
- `DefenderLensInputs`: defender positions, velocities, speed caps, horizon and settings bundled for delay evaluation.
- `speed_caps`: each defender's speed cap from the shared or per-player top speed, current speed and speed margin.
- `reachable_lens`: each defender's drift disc and sprint disc after a coasting reaction delay over a horizon.
- `inside_disc`: whether each 2D point lies inside its disc within tolerance.
- `project_onto_disc`: radial projection of each 2D point onto its disc.
- `inside_lens`: whether each 2D point lies inside both discs of the reachable lens.
- `circle_crossings`: boundary intersection points of non-concentric drift and sprint circles, guarded against concentric degeneracy.
- `candidate_distance`: Euclidean distance to boundary candidates where valid, or infinity otherwise.
- `distance_to_lens`: exact Euclidean distance from each 2D point to the reachable lens.
- `delay_reaches_target`: whether each defender's lens at a given reaction delay reaches within the reach distance of the target.
- `reaction_budgets`: bisected latest reaction delay within the horizon from which each defender can still reach the target, or NaN.

## src/recovery_clock/runreach/verdicts.py (off-ball run verdicts)
- `OffBallRun`: one off-ball run with its start frame, critical frame, runner, attacking team and metadata.
- `SmoothedTracking2D`: a match with centred smoothed 2D positions and past-only smoothed 2D velocities.
- `RunMoment`: validated defender and runner positions, past-only velocities, top speeds, seen flags and horizon for one run.
- `smooth_match_2d`: smooths 2D positions once per match and computes strictly past-only 2D velocities.
- `player_column`: tracking column index for a player ID, or None when absent.
- `frame_indices`: start and critical array indices for a run, or None when out of bounds.
- `runner_positions`: smoothed 2D runner positions at start and critical frames, or None when missing.
- `valid_defender_columns`: opponent columns with finite start position, start velocity and critical position.
- `defender_kinematics`: onset positions, past-only onset velocities and critical positions for valid defenders.
- `defender_top_speeds`: top speed array for valid defenders using caller overrides or the shared default.
- `pack_run_moment`: assembles a validated `RunMoment` with seen flags and horizon.
- `build_run_moment`: builds a `RunMoment` for one run, or returns its explicit drop reason.
- `closest_defender_index`: defender index with smallest distance, breaking ties by smallest defender ID.
- `choose_best_defender`: deterministic best-placed reaching defender (outfield preferred over goalkeeper; ties broken by budget, reach gap, critical distance, defender ID).
- `classify_run`: classifies a run as `tracked`, `unreachable` or `coachable`.
- `verdict_seen_flags`: per-verdict and summary `seen` flags at run start and critical frame.
- `base_run_fields`: run identity, metadata and horizon fields shared by kept and dropped rows.
- `dropped_run_row`: output row for a dropped run with `verdict=None` and its `drop_reason`.
- `moment_distances_and_lens`: zero-delay reachable lens plus reach gaps, critical distances and start distances.
- `evaluated_run_row`: full verdict, gaps, reaction budget, best defender, soundness counts and seen flags for a kept run.
- `single_run_row`: evaluates or drops one off-ball run.
- `match_run_verdicts`: evaluates every off-ball run in a match into a one-row-per-run table.

## src/recovery_clock/runreach/rivals.py (off-ball run rivals)
- `speed_disc_gaps`: distance from 2D points to each defender's speed-only disc.
- `drift_disc_gaps`: distance from 2D points to each defender's momentum-only drift disc.
- `unravel_time_to_intercept`: exact 2D unravelsports `time_to_intercept` arrival times.
- `monotonicity_breaches`: counts decreases in reach gap across increasing reaction delays for one run.
- `rival_run_fields`: soundness, unreachable flags and monotonicity breaches for all off-ball run rivals on one run.

## src/recovery_clock/runreach/calibration.py (off-ball run calibration)
- `NoValidRunReachParameterError`: raised when no `(max_acceleration, velocity_margin, position_margin)` tuple meets the violation target.
- `runreach_parameter_grid`: Cartesian grid of candidate `(max_acceleration, velocity_margin, position_margin)` settings.
- `extract_match_run_moments`: extracts validated `RunMoment` instances from one match for calibration.
- `moment_candidate_counts`: per-run soundness and unreachable counts for one candidate setting.
- `evaluate_grid_candidate`: aggregates soundness and unreachable share across moments for one candidate setting.
- `sweep_runreach_grid`: evaluates every candidate in the calibration grid.
- `pick_calibrated_parameters`: picks the tightest valid `(max_acceleration, velocity_margin, position_margin)` within the 1% pair-violation target.

## src/recovery_clock/runreach/evaluation.py (off-ball run evaluation)
- `empty_rival_fields`: default rival fields for dropped runs.
- `dropped_evaluation_row`: output row for a dropped run including default rival fields.
- `single_evaluation_row`: evaluates one off-ball run together with rival metrics and monotonicity checks.
- `match_run_evaluation_rows`: evaluates every off-ball run in a match with rival columns.
- `bootstrap_or_empty`: match-bootstrap mean and 95% interval, or NaN summary when empty.
- `soundness_summary`: pair soundness, run soundness and tracked-run soundness across the lens and rivals.
- `unreachable_summary`: unreachable share of free runs and paired gains versus speed disc, drift disc and 2D time to intercept.
- `nearest_defender_summary`: comparison of SkillCorner's nearest-at-start defender against the best-placed defender on coachable runs.
- `property_checks_summary`: monotonicity and lens-vs-disc dominance breach counts on data.
- `summarize_runreach_subset`: complete evidence summary for one subset of kept runs.
- `build_runreach_evidence`: headline (`>= 0.5 s`), `>= 1.0 s` horizon, and seen-only evidence summaries.

## src/recovery_clock/recovery.py
- `LossOutcome`: one loss with its window rows, its records and why the code dropped it (no attack direction, window too short, ball missing for the whole window), or None when kept.
- `SmoothedTracking`: a match with smoothed x positions and x velocities.
- `smooth_match`: smooths positions once per match; start velocities use only earlier frames.
- `window_frame_range`: start and end rows of the window after a loss, or None when too short.
- `losing_team_outfield_columns`: columns of the losing team's outfield players.
- `window_from_frames`: the transition window's goal-ward tracks, start velocities and seen flags over a found frame range.
- `seen_at_end`: whether the defender was seen when he got back, or at the window end if he never did.
- `seen_flags`: two flags: whether the defender was seen at the loss and when he got back.
- `bound_times`: when each bound (envelope, top speed, constant speed, time to intercept) first covers the required distance.
- `defender_recovery_record`: actual, envelope and rival goal-side times for one defender, or None when already goal-side.
- `window_recovery_records`: records for every defender in one window, each with his own top speed if given, else the shared one.
- `tag_loss_records`: stamps match, loss frame, period and team onto the records of one loss, in place.
- `window_outcome`: the outcome of one loss with a window: dropped when the ball is missing for the whole window, else kept with its records.
- `loss_outcome`: the outcome of one loss, dropped when it has no attack direction or its window is too short.
- `match_loss_outcomes`: the outcome of every loss in one match.
- `match_recovery_records`: records for every loss in one match, gathered from the outcomes.

## src/recovery_clock/skillcorner_adapter.py (SkillCorner only)
- `discover_match_directories`: finds match folders under `<data-dir>/matches`.
- `read_match_metadata`: reads `<id>_match.json`.
- `read_dynamic_events`: reads `<id>_dynamic_events.csv`.
- `stream_tracking_frames`: yields in-play frames from the tracking JSONL one at a time.
- `match_frame_span`: first and last frame of the match periods.
- `frame_rate_from_metadata`: frames per second from the period durations.
- `player_columns`: player ids, team ids and goalkeeper flags in column order.
- `fill_frame`: writes one tracking frame into the arrays.
- `load_match_tracking`: builds a `MatchTracking` from the tracking file and the already-read metadata.
- `UnexpectedEventValueError`: an event column holds a value the adapter does not know.
- `PossessionTimeline`: one match's player possessions, checked and sorted once.
- `Danger`: the frame a danger ends and whether it was a shot or a box entry.
- `MatchSession`: one opened match folder: metadata, tracking, possession timeline, losses and attack signs.
- `check_column_values`: stops with a clear message when a column holds an unknown or blank value.
- `possession_timeline`: the possession timeline of a match: player-possession events, checked and sorted by start frame.
- `attack_signs`: which way each team attacks in each period.
- `is_regain`: whether a possession is an open-play regain by the other team in the same half.
- `next_possession_frame`: last frame before the losing team next has the ball, or None when it never does.
- `regain_row_numbers`: rows of the possessions table that are regains.
- `find_possession_losses`: all possession losses of a match.
- `possession_loss_moments`: clock time, regaining team and shot flag of each loss.
- `player_short_names`: player id to short name, from a match session.
- `team_short_names`: team id to short name, from a match session.
- `pitch_half_dimensions`: half pitch length and width, from a match session.
- `role_group`: the pre-registered role group of a lineup acronym, or None.
- `player_role_groups`: role group of every player in a match session.
- `losing_team_regain_frame`: first frame the losing team has the ball again in the period, or None.
- `starts_before`: which possessions start before a frame; all of them when there is no frame.
- `shot_or_box_possessions`: the possessions that end in a shot or in the box.
- `danger_possessions`: the regaining team's possessions that end in a shot or the box within 15 s, before the losing team wins the ball back.
- `first_danger`: when the first of those possessions ends and whether it was a shot or a box entry, or None.
- `possession_shares`: each team's share of player possessions in a match.
- `block_depth_at_loss`: the losing team's last defensive line at the loss, goal-ward.
- `open_match_session`: opens a match folder once: reads the metadata, tracking and events and finds the losses and attack signs.
- `event_flag_series`: fills missing boolean event flags with False.
- `targeted_pass_frames`: maps each targeted off-ball run event ID to its linked passing option's end frame.
- `off_ball_run_from_row`: builds an `OffBallRun` from one SkillCorner dynamic-event row and pass-frame lookup.
- `find_off_ball_runs`: extracts all `off_ball_run` events from a SkillCorner dynamic-events table with pass-frame critical frames.
- `load_match_off_ball_runs`: reads a match folder's dynamic events and returns its off-ball runs.

## src/recovery_clock/kloppy_adapter.py (kloppy only)
- `integer_identifier`: a kloppy player or team id as an integer, or a clear error if it is not numeric.
- `metric_centred_dataset`: any kloppy dataset in metres from the pitch centre, with real playing directions per period.
- `dataset_players`: every player of both teams, in a fixed order.
- `is_goalkeeper`: whether a kloppy player starts in goal.
- `fill_kloppy_frame`: copies one kloppy frame into the arrays.
- `required_frame_rate`: the dataset frame rate, or a clear error when it has none.
- `dataset_frame_span`: first frame id and number of frames of a dataset.
- `match_tracking_from_kloppy`: any kloppy tracking dataset as match tracking; every player is marked not seen, since kloppy drops the flag.
- `attack_signs_from_goalkeepers`: attack side of each team in each period, from where its goalkeeper stands.
- `loss_from_row`: one loss from a row of the loss table.
- `losses_from_table`: losses from a table of frame, period, losing team and the frame the ball is won back.
- `find_window_end_frame`: frame before the losing team regains possession, play goes dead or the period ends, or None.
- `loss_at_switch`: builds one `PossessionLoss` with its window end at a live possession switch.
- `losses_from_ball_owning_team`: derives possession losses from live `ball_owning_team` switches, resetting on dead balls and period changes.
- `optional_string`: reads an optional string column from a table row, defaulting to an empty string when absent or missing.
- `optional_flag`: reads an optional boolean column from a table row, defaulting to False when absent or missing.
- `run_from_row`: one off-ball run from a row of a runs table.
- `runs_from_table`: off-ball runs from a table of run identity, frames, runner, attacking team and optional metadata.

## src/recovery_clock/pipeline.py
- `match_directory_records`: records for one match folder.
- `data_directory_records`: records for every match found in a data folder.

## src/recovery_clock/evaluation.py
- `achieved_recoveries`: records where the defender did get goal-side.
- `bound_time_or_window`: a bound's time, or just past the window when the bound says never.
- `add_slack_columns`: slack and violation flags for each bound.
- `method_summary`: violation rate and mean slack per bound with match bootstrap intervals.
- `paired_tightness`: mean paired slack gain of the envelope over one rival.
- `dominance_check`: counts records where the envelope is earlier than the top-speed bound (must be zero).
- `mean_or_nan`: mean of a series, or NaN when it is empty.
- `seen_split`: violation rates for seen versus guessed defenders.
- `feasible_recoveries`: records with a possible time, with their recovery debt in seconds and whether they never got back.

## src/recovery_clock/evidence.py
- `debt_summary`: average debt and share of feasible recoveries never made.
- `split_half_reliability`: first-half versus second-half agreement of player debt.
- `loss_team_clock`: possible and actual time for the k-th defender after one loss.
- `team_clock_summary`: team-level clock gaps, order-statistic breaches and how many records were guessed.
- `records_per_match`: record counts per match.
- `build_evidence`: assembles every number in the results file.

## src/recovery_clock/statistics.py
- `match_bootstrap_mean`: mean with a 95% interval from resampling whole matches.
- `pearson_correlation`: Pearson correlation of two arrays.
- `unit_bootstrap_correlation`: correlation with a 95% interval from resampling units.

## src/recovery_clock/open_questions.py (pre-registered statistics, PREREG.md)
- `with_intercept`: adds a column of ones.
- `logistic_probabilities`: predicted probabilities of a logistic model.
- `fit_logistic`: unpenalised logistic regression by Newton-Raphson, or None if it does not converge.
- `log_loss`: mean negative log likelihood of binary outcomes.
- `area_under_curve`: rank-based AUC.
- `intraclass_correlation`: one-way ICC(1) for unbalanced groups.
- `cluster_bootstrap`: draws clusters until 2,000 valid values or 2,100 draws, and says whether the test is void.
- `draw_clusters`: one resample of the clusters, with replacement.
- `bootstrap_report`: the bootstrap values with draw counts and the void flag.
- `percentile_interval`: 2.5th to 97.5th percentile.
- `missed_recoveries`: per loss, defenders who could be back by 3 s but were not.
- `least_squares_residuals`: residuals of an ordinary least-squares fit with an intercept.

## src/recovery_clock/report.py
- `interval_text`: formats an estimate with its interval.
- `method_lines`: table of bound validity and tightness.
- `seen_lines`: table of the seen-or-guessed split.
- `headline_lines`: the paired gains and the dominance check.
- `debt_lines`: the recovery debt lines.
- `team_clock_lines`: the team clock lines.
- `evidence_markdown`: the whole markdown report.

## src/recovery_clock/cli.py
- `parse_arguments`: reads `--data-dir` and `--out`.
- `main`: runs the evaluation and writes `results.json` and `results.md`.

## src/recovery_clock/calibration_cli.py
- `NoValidParameterError`: no grid value meets the violation target.
- `grid_settings`: one settings list per parameter (acceleration, rival speed, time-to-intercept reaction time), each value tried with the others at their defaults.
- `grid_records`: records for every grid setting on a data folder, one table per parameter.
- `grid_table`: violation rate and slack per parameter value.
- `tightest_valid_parameter`: tightest parameter whose violation rate stays at or under 1%, or a clear error.
- `least_violated_parameter`: parameter with the lowest violation rate, the smaller slack breaking ties.
- `reaction_time_choice`: the tightest valid reaction time, else the least violated one, and whether it met the target.
- `parse_arguments`: reads `--data-dir` and `--out`.
- `calibration_summary`: the chosen parameters and the three grid tables, or exits with the error when no value is valid.
- `write_calibration`: writes `calibration.json` and prints it.
- `main`: runs the calibration.

## src/recovery_clock/figure.py
- `MomentView`: everything needed to draw one moment: records in record order, their tracking columns and the order the figure lists them in.
- `draw_pitch`: pitch outline and boxes.
- `team_columns`: columns of one team or of the other team.
- `draw_players`: paths and start positions of all players and the ball.
- `guessed_defender_columns`: tracking columns of defenders not seen at both moments.
- `draw_guessed_defenders`: draws guessed defenders in grey over the team colour.
- `time_text`: seconds or "never".
- `defender_line`: one line of the defender listing; guessed defenders are not named.
- `label_defenders`: numbers next to the defenders on the pitch.
- `list_defenders`: the numbered listing panel.
- `mark_danger`: dotted line at the shot or box entry.
- `draw_clock`: could-be versus actually step curves.
- `draw_moment_row`: draws pitch, clock and defender listing onto a three-axis row.
- `render_moment`: the three-panel figure.

## src/recovery_clock/run_figure.py
- `RunClipView`: everything needed to draw one off-ball run clip: moment, lenses, reaction budgets, player names and title.
- `circle_points`: evenly spaced points on a 2D circle boundary.
- `arc_inside_other_disc`: points on one circle boundary that lie inside the other disc.
- `lens_polygon`: ordered convex boundary polygon of a defender's 2D reachable lens.
- `candidate_runs_table`: filters coachable targeted seen runs where the nearest defender at run start cannot reach.
- `match_clock_label`: formats a match period and frame number as a `MM:SS` clock string.
- `run_title`: two-line plain-English title for the picked off-ball run panel, including guessed count.
- `build_run_clip_view`: reconstructs smoothed 2D lenses and reaction budgets for one picked run.
- `pick_best_run_candidate`: deterministically picks the qualifying run with the largest reaction budget across matches.
- `best_run_moment`: picks and builds the showcase off-ball run clip across match directories.
- `draw_run_pitch_outline`: draws the pitch outline, turf tint, centre circle and penalty boxes for the run panel.
- `run_focus_points`: collects the runner, target ring, key defenders and reachable lens vertices for pitch zooming.
- `clamped_span`: expands and clamps one pitch axis viewport span within the pitch bounds.
- `zoom_run_pitch`: zooms the off-ball run pitch panel onto the active lenses and runner path.
- `draw_velocity_arrows`: draws start-velocity momentum arrows for the best-placed and nearest defenders.
- `defender_index`: array index of one defender ID inside a `RunClipView`.
- `draw_lenses_and_target`: draws the best-placed lens, nearest-defender lens and 3 m target ring.
- `draw_run_paths`: draws seen defenders in blue, guessed defenders in grey and the runner path in red.
- `annotate_key_defenders`: highlights and numbers the best-placed and nearest defenders on the pitch.
- `shown_defender_name`: player short name when seen at both frames, else `"guessed (off camera)"` (ADR 0007).
- `shown_budget_indices`: defender indices displayed in the reaction-budget bar chart.
- `budget_bar_colour`: bar colour for best-placed, nearest, seen or guessed defenders.
- `budget_bar_label`: bar y-axis label with numbered prefix and ADR 0007 name hiding.
- `annotate_budget_bars`: value labels (`s` or `"cannot reach"`) beside each reaction-budget bar.
- `draw_budget_bars`: horizontal bar chart of reaction budgets for reaching defenders and the nearest defender.
- `draw_run_legend`: plain-English legend panel explaining the runner, lenses, budgets and guessed markers.
- `draw_run_row`: draws the off-ball run pitch, reaction-budget bars and legend onto a three-axis row.

## src/recovery_clock/counter_moment.py
- `CounterCandidate`: one loss candidate (dangerous counter or calm window), with its match session, records, attack direction, danger kind and score.
- `CounterMoment`: the picked moment, complete for drawing: tracking, window, records in record order, their tracking columns, the listing order by possible time, attack direction, danger, title lines, score, player names and pitch size.
- `could_have_stopped_count`: defenders seen at both moments who could have been back before the danger (or window end) but were not.
- `candidate_for_loss`: the counter candidate for one loss outcome, or None when it has no records, no attack direction or no danger inside the window.
- `calm_candidate_for_loss`: a loss with at least a 6 s window and no shot or box entry, or None.
- `match_candidates`: every dangerous counter candidate in one match.
- `match_calm_candidates`: every calm loss candidate in one match.
- `moment_outcome_text`: what happened after the loss (the shot, the box entry, or neither).
- `moment_title_lines`: the plain-English title, as a headline and a count line.
- `defender_columns`: the tracking column of each record's player, built from one lookup.
- `listing_order`: positions of the moment's records sorted by possible time, for the figure's numbered list.
- `counter_moment`: completes a candidate into the moment the figure and the replay draw.
- `all_candidates`: dangerous counter candidates across the given matches, stopping if there are none.
- `best_counter`: the moment with the most defenders who could have stopped it.
- `seen_back_count`: seen-at-both defenders who got back in time.
- `seen_upfield_count`: seen-at-both defenders caught upfield.
- `recovery_rank`: orders calm moments by seen defenders back, then seen defenders upfield.
- `best_recovery`: the calm moment where no seen defender missed and the most got back.
- `ball_distance_to_goal_line`: how far the loss was from the losing team's own goal line.
- `is_too_fast`: lost at least 35 m from goal, and no upfield defender could be back before the danger.
- `too_fast_rank`: orders too-fast counters by seen upfield defenders, then total upfield defenders.
- `best_too_fast`: the too-fast counter with the most seen upfield defenders.

## src/recovery_clock/figure_cli.py
- `build_view`: the figure's view of the picked moment.
- `render_combined_moment`: two-row figure pairing the transition moment with the off-ball run clip.
- `parse_arguments`: parses `--data-dir`, `--match-id`, `--with-run` and `--out`.
- `selected_match_directories`: discovers match folders and optionally filters to one match ID.
- `save_combined_moment`: builds and saves the two-panel transition and off-ball run figure.
- `main`: picks the counter (and optionally the off-ball run) and writes the PNG.

## src/recovery_clock/replay_cli.py
- `ReplayScene`: the picked moment with whether each upfield defender was seen, his name, two-line headline, lead-in start row, filled ball tracks and goal-side margin.
- `lead_in_first_row`: the first row drawn, 2 s before the loss.
- `filled_ball_tracks`: the ball's plotted x and y tracks from the first drawn row to the window end, gaps filled.
- `build_scene`: the scene for a moment; guessed defenders get no name.
- `frame_positions`: player positions in one frame, flipped so the losing team defends the left goal.
- `team_masks`: which players belong to the losing and the regaining team.
- `back_now_mask`: which upfield defenders are past the goal-side line in this frame.
- `status_text`: before the loss, the loss itself, then elapsed time with the could-be-back and back-now counts.
- `draw_other_players`: the regaining team, and the losing team's defenders already behind the ball, faded.
- `draw_goal_side_line`: the dashed line 1 m goal-side of the ball.
- `draw_frame`: draws one frame of the replay.
- `draw_upfield_defenders`: marks, rings and names of the defenders caught upfield.
- `animation_writer`: an MP4 or GIF writer chosen by the file name.
- `render_replay`: animates 2 s before the loss, the window and a 2 s hold, and saves it.
- `chosen_match_directories`: match folders from one or more data folders, optionally one match.
- `parse_arguments`: parses command-line options for the replay command.
- `main`: picks the moment for the chosen state (time given away, got back, too fast) and writes the replay.

## src/recovery_clock/open_questions_cli.py
- `window_exclusion_reason`: why a loss with a window is excluded from question 1 (window under 3 s, ball missing), or None.
- `unit_row`: the question 1 row of one loss outcome that is kept.
- `loss_unit`: the question 1 row for one loss outcome, or why it is excluded.
- `question_one_units`: question 1 rows for every loss in a data folder.
- `debt_odds_ratio`: odds ratio per missed recovery, or None for a failed fit.
- `leave_one_match_out`: pooled AUC and log loss of one model, each match predicted by the others.
- `debt_verdict`: odds ratio, bootstrap interval, draw counts and pass mark for question 1.
- `answer_question_one`: the question 1 result and pass mark.
- `match_player_records`: one match's records with role group, block depth and possession share.
- `question_two_records`: feasible records seen at both moments with every control, plus counts.
- `controlled_debt`: debt minus what role, distance, block depth and possession explain.
- `qualifying_player_matches`: player-match means with enough records, for players with enough matches.
- `bootstrap_correlation`: ICC for one draw of players, keeping each player's matches together.
- `answer_question_two`: the question 2 result and pass mark, or only counts.
- `main`: runs one question and writes `question_<n>.json`.

## src/recovery_clock/proof_figure_cli.py
- `method_styles`: label, colour and marker for each transition method, in fixed order, from the run's settings.
- `runreach_method_styles`: label, colour, marker, soundness key and offset for each off-ball run method.
- `interval_arms`: lower and upper error-bar lengths from a bootstrap summary.
- `draw_method`: one transition method's point and intervals.
- `label_method`: one transition method's direct label, on the side of its point facing the middle of the axis.
- `draw_target`: the dashed 1% violation line.
- `label_axis`: transition panel axis labels and title.
- `limit_axis_and_grid`: axis limits and quiet grid.
- `style_spines_and_ticks`: hides top and right spines, greys the others and the ticks.
- `style_axis`: transition axis labels, title, limits, grid, spines and ticks.
- `violation_percent`: one transition method's mean violation rate in percent.
- `draw_transition_panel`: draws Panel A (transition recovery methods and 95% intervals) onto one axis.
- `draw_runreach_method`: one off-ball run method's pair-violation rate and unreachable share with 95% interval.
- `label_runreach_method`: direct label for one off-ball run method.
- `style_runreach_axis`: off-ball run panel axis labels, title, limits, grid, spines and ticks.
- `draw_runreach_panel`: draws Panel B (off-ball run methods and 95% intervals) onto one axis.
- `render_proof`: the single-panel transition proof figure from an evaluation `results.json`.
- `render_two_panel_proof`: the two-panel proof figure combining transition and off-ball run evaluation results.
- `main`: reads the results file (and optional off-ball run results) and writes the PNG.

## src/recovery_clock/debrief.py
- `DebriefOptions`: settings, optional player/team names and per-player top speeds for a single-match debrief.
- `resolved_team_name`: team name from the optional lookup, or a fallback label.
- `resolved_player_name`: player name from the optional lookup, or a fallback label.
- `classify_transition_bucket`: classifies a transition into `structurally_exposed`, `recoverable_missed` or `well_recovered`.
- `seen_missed_defender_entry`: formatted dictionary for one seen-at-both missed defender.
- `seen_missed_defender_rows`: seen-at-both missed defenders for one transition moment, obeying ADR 0007.
- `transition_summary_text`: one-line plain-English summary for a transition moment without naming guessed defenders.
- `transition_counts`: upfield, feasible, recovered, missed and guessed defender counts for one transition.
- `transition_moment_entry`: structured shortlist entry for one kept transition moment.
- `sort_transition_bucket`: orders transition moments within a bucket without ranking players across moments.
- `bucket_transitions`: groups kept transitions into the three debrief buckets and counts dropped losses.
- `run_summary_text`: one-line plain-English summary for an off-ball run without naming guessed defenders.
- `coachable_defender_identity`: best-placed defender ID and name only when seen at both run start and critical frame (ADR 0007).
- `optional_rounded_seconds`: rounds a numeric duration in seconds to two decimal places, or returns None when missing.
- `run_moment_entry`: structured shortlist entry for one unreachable or coachable off-ball run.
- `sort_run_bucket`: orders off-ball runs within a bucket without ranking players across moments.
- `bucket_off_ball_runs`: groups off-ball runs into `unreachable` and `coachable` and counts tracked and dropped runs.
- `timeline_rows`: chronologically ordered Sportscode/Metrica timeline rows across transition and run buckets.
- `debrief_timeline_frame`: DataFrame with exact columns `start_seconds`, `end_seconds`, `category` and `summary`.
- `moment_bullet_lines`: Markdown shortlist bullet lines for one debrief bucket.
- `debrief_markdown`: renders the single-match debrief shortlist in Markdown.
- `guessed_summary_counts`: total guessed transition defender records and guessed shortlisted runs for the debrief summary.
- `match_debrief`: one provider-free call producing the structured transition/run shortlist and timeline for a match.

## src/recovery_clock/debrief_cli.py
- `parse_arguments`: parses `--match-dir` and `--out` for `recovery-clock-debrief`.
- `write_debrief_outputs`: writes `debrief.json`, `debrief.md` and `timeline.csv` into the output folder.
- `main`: runs `match_debrief` on one SkillCorner match folder and writes all three debrief outputs.

## scripts/check_no_data.py
- `tracked_files`: every path git tracks.
- `data_files`: the paths that look like data files.
- `main`: fails when any data file is tracked.

## scripts/check_responsibilities.py
- `defined_names`: (file, name) pairs for the functions and classes defined in one file.
- `source_names`: (file, name) pairs across src, tests and scripts.
- `listed_names`: (file, name) pairs listed in this file, read from each `##` file heading.
- `report`: prints each mismatched pair.
- `main`: fails when a name is missing here or listed here but gone.

## scripts/gap_check.py
- `is_function_or_class`: whether a module member is a function or class.
- `module_names`: public functions and classes of one module, or why it failed to import.
- `public_names`: public functions and classes of a whole package.
- `matching_names`: names that contain a recovery-related search word.
- `report_kloppy`: whether kloppy reads a SkillCorner match and which player fields it keeps.
- `labelled_values`: values in one SkillCorner CSV that mention transition or counter-press, by column.
- `report_skillcorner_labels`: SkillCorner's own transition and counter-press labels for one match.
- `report_package`: one package's version and matching names.
- `main`: runs the gap check on one match folder.

## scripts/check_kloppy_parity.py
- `kloppy_tracking`: one SkillCorner match read through kloppy with kloppy's default coordinates.
- `common_rows`: rows of two trackings that share a frame number.
- `positions_close`: whether two position series agree within the tolerance.
- `player_problem`: the message for one player whose x or y differs between the two readers, or None.
- `position_problems`: ball and player positions that differ between the two readers.
- `record_problems`: recovery times that differ between the two readers.
- `parity_problems`: every difference between the two readers on one match, and a records-and-losses summary.
- `main`: prints the differences and fails on any.

## scripts/check_real_data_output.py
- `read_results`: reads the evaluation results file.
- `problems_in`: what is wrong with a one-match real-data run.
- `main`: fails when the real-data run looks wrong.

## scripts/runreach_calibrate.py
- `parse_arguments`: parses `--data-dir` and `--out` for off-ball run calibration.
- `load_all_run_moments`: loads validated off-ball run moments across all matches in a data folder.
- `main`: sweeps the `(max_acceleration, velocity_margin, position_margin)` grid on build matches and writes `grid.csv` and `calibration.json`.

## scripts/runreach_evaluate.py
- `parse_arguments`: parses `--data-dir` and `--out` for off-ball run evaluation.
- `evaluate_all_matches`: evaluates every off-ball run and rival across all matches in a data folder.
- `main`: computes match-bootstrap evidence and writes `run_verdicts.csv` and `results.json`.

Theorems 1 to 3 are stated and proved in `docs/PROOF.md` section 2.

## tests/test_calibration.py
- `test_every_acceleration_is_tried_with_the_default_rival_speed`: the whole acceleration grid is swept.
- `test_every_rival_speed_is_tried_with_the_default_acceleration`: the whole rival-speed grid is swept.
- `test_every_reaction_time_is_tried_with_the_other_defaults`: the whole reaction-time grid is swept.
- `test_the_tightest_value_within_the_violation_target_is_picked`: the pick rule.
- `test_a_grid_with_no_valid_value_stops_with_a_clear_message`: no crash when nothing meets the target.
- `test_a_reaction_time_within_the_violation_target_meets_the_rule`: the 1% rule applies to the rival's reaction time.
- `test_with_no_valid_reaction_time_the_least_violated_one_is_used_and_flagged`: a rival that never meets the target is still locked at its least violated value (smaller slack on a tie), and flagged.

## tests/test_counter_moment.py
- `lineup_entry`: one fake lineup entry.
- `fake_metadata`: a fake match with three home defenders, a home goalkeeper and one away forward.
- `home_defender_x`: a home defender's x, jogging back slowly after the home loss.
- `fake_tracking_line`: one fake tracking frame as a JSON line; one home defender is off camera.
- `fake_possessions`: a home loss and an away loss, each followed by danger, with the home danger frame chosen by the test.
- `write_fake_match`: writes the fake SkillCorner folder.
- `test_the_loss_with_the_most_seen_defenders_who_could_have_stopped_the_danger_is_picked`: the pick rule and its count.
- `test_a_loss_whose_danger_comes_after_the_window_is_not_picked`: danger after the window end is not a candidate.
- `test_the_title_names_the_match_the_clock_the_danger_and_the_counts`: the two title lines.
- `possessions_table`: builds a fake player-possession table from row tuples.
- `write_match_files`: writes fake metadata, tracking and dynamic events into a match folder.
- `calm_tracking_line`: one fake tracking frame where the seen home defenders get back in time.
- `write_calm_match`: writes a fake match with two calm losses and no danger.
- `test_got_back_picks_a_calm_loss_where_no_seen_defender_missed_and_most_got_back`: the got-back pick rule and calm title.
- `too_fast_tracking_line`: one fake tracking frame where defenders start too far upfield to reach goal-side in 1 s.
- `write_too_fast_match`: writes a fake match with two quick counters far from goal.
- `test_too_fast_picks_a_far_counter_where_nobody_could_be_back_and_most_are_seen`: the too-fast pick rule and title.

## tests/test_evaluation.py
- `one_achieved_recovery`: a one-row table of a made-up achieved recovery with a chosen possible time.
- `test_an_achieved_recovery_with_no_possible_time_counts_as_a_violation`: the section 11 rule for a missing possible time.
- `test_an_achieved_recovery_after_its_possible_time_is_not_a_violation`: the ordinary case, as a control.

## tests/test_envelope_properties.py
- `feasible_displacement`: simulates a run that respects the speed and acceleration limits; the runs always include the flat-out one.
- `test_no_feasible_run_beats_the_envelope`: Theorem 1 at the distance level.
- `test_actual_goal_side_time_never_precedes_envelope_time`: Theorem 1 at the time level, for any ball path.
- `test_envelope_is_never_looser_than_top_speed_bound`: Theorem 2.
- `test_envelope_grows_with_acceleration_and_speed`: monotonicity.
- `test_goal_side_times_ignore_a_common_shift`: translation invariance.
- `test_envelope_is_continuous_where_the_speed_cap_is_reached`: closed form has no jump.
- `unravelsports_time`: the unravelsports 1.2.1 `time_to_intercept` formula for a target straight towards goal.
- `test_time_to_intercept_rival_reaches_a_far_target_at_the_unravelsports_time`: the rival matches the upstream formula.
- `test_time_to_intercept_rival_reaches_nothing_before_turning_and_reacting`: no reach before the turning cost and reaction time.

## tests/test_kloppy_adapter.py
- `two_team_metadata`: kloppy metadata for one period of two teams in SkillCorner coordinates.
- `kloppy_frame`: one kloppy frame in the first period.
- `dataset_with_a_missing_frame`: a two-player kloppy dataset with a frame missing and a ball and players absent.
- `two_goalkeeper_match`: a match whose goalkeepers swap ends at half time.
- `test_attack_side_follows_the_goalkeeper_in_each_period`: attack sides without events.
- `test_losses_come_from_a_table_of_frames_and_teams`: the loss table and the window end.
- `test_a_kloppy_dataset_fills_a_contiguous_grid_and_leaves_gaps_blank_and_unseen`: the kloppy frame grid, its types, blank gaps and nobody seen.
- `possession_frame`: one kloppy frame with a given period, ball-owning team and ball state.
- `possession_switch_dataset`: fake kloppy dataset with live possession switches, loose-ball gaps, dead-ball stoppages and a half-time switch.
- `test_losses_from_ball_owning_team_tracks_live_switches_and_resets_on_dead_ball_or_period_change`: `ball_owning_team` loss derivation, window ends and dead-ball/period resets.
- `test_runs_from_table_reads_required_and_optional_columns`: off-ball run table loading with required and optional columns.

## tests/test_public_api.py
- `tiny_match_positions`: 2D player position arrays for the minimal synthetic match.
- `tiny_match`: minimal synthetic match built through the top-level package API.
- `test_top_level_package_runs_transition_recovery_alone`: transition recovery called solely via top-level `recovery_clock` exports.
- `test_top_level_package_runs_off_ball_reachability_alone`: off-ball run reachability called solely via top-level `recovery_clock` exports.

## tests/test_debrief.py
- `synthetic_debrief_positions`: synthetic ball and player tracks spanning all three transition buckets and both run buckets.
- `synthetic_debrief_match`: synthetic match with configurable camera detection on the key defender.
- `synthetic_losses`: three synthetic possession losses covering well-recovered, recoverable-missed and structurally-exposed states.
- `synthetic_runs`: two synthetic off-ball runs covering coachable and unreachable verdicts.
- `debrief_options`: named player and team options for testing seen-only naming.
- `run_synthetic_debrief`: runs `match_debrief` on the synthetic debrief match with configurable defender visibility.
- `test_match_debrief_buckets_transitions_runs_and_builds_chronological_timeline`: transition and run bucketing plus seen naming.
- `test_match_debrief_hides_guessed_player_names_per_adr_0007`: guessed defenders stay unnamed with hidden IDs across JSON, Markdown and CSV.
- `test_match_debrief_has_sportscode_csv_columns_and_no_player_rankings_per_adr_0014`: Sportscode/Metrica CSV schema and ADR 0014 compliance.
- `test_match_debrief_handles_empty_inputs_and_default_options`: empty inputs and default fallback team/player labels.

## tests/test_open_questions.py
- `test_intraclass_correlation_matches_a_hand_computed_example`: ICC(1) formula.
- `test_logistic_fit_recovers_known_coefficients`: the fit on simulated data.
- `test_logistic_fit_fails_on_separated_data`: separation is a failed fit.
- `test_bootstrap_keeps_the_registered_number_of_valid_draws`: 2,000 valid draws.
- `test_bootstrap_is_void_when_every_draw_fails`: stops at 2,100 draws and is void.
- `test_missed_recoveries_count_only_strictly_after_three_seconds`: the debt measure's edge cases.

## tests/test_record_measures.py
- `four_records`: four made-up records, two with a missing actual time and one with a missing possible time.
- `test_recovery_debt_is_the_actual_time_or_the_window_end_minus_the_possible_time`: hand-computed debts, NaN without a possible time.
- `test_seen_at_both_needs_the_defender_seen_at_the_loss_and_at_the_end`: both flags must be true.
- `test_a_missing_time_never_counts_as_back`: missing possible and actual times are never back.
- `test_back_by_a_time_includes_a_time_equal_to_it`: the count at a time includes records reaching exactly then.
- `test_counts_by_each_time_step_up_at_each_time`: worked example of the counts over several times.

## tests/test_recovery_records.py
- `synthetic_match`: a three-player match with a defender jogging back.
- `records_for`: records for the synthetic loss.
- `test_only_the_outfield_defender_upfield_of_the_ball_is_recorded`: goalkeeper and opponents are skipped.
- `test_a_jogging_defender_is_later_than_the_envelope`: actual after envelope after top-speed bound.
- `test_required_distance_matches_the_geometry`: required distance equals the hand computation.
- `match_with_defender_path`: the three-player match with a given defender path.
- `test_start_speed_uses_only_positions_before_the_loss`: a defender who sprints only after the loss starts at zero speed.
- `test_without_player_speeds_every_defender_gets_the_shared_top_speed`: the shared default applies.
- `test_a_player_speed_overrides_the_shared_top_speed`: a caller's per-player value wins.
- `time_to_intercept_record`: the record for a given defender path and reaction time.
- `first_frame_time_at_or_after`: the first frame time at or after a moment in seconds.
- `test_the_time_to_intercept_rival_keeps_running_back_while_reacting`: start speed carries through the reaction time.
- `test_the_time_to_intercept_rival_pays_to_turn_a_defender_running_upfield`: a defender running the wrong way pays the turning cost.
- `record_with_defender_unseen`: the record for a defender hidden from the camera over some frames.
- `test_a_defender_off_camera_at_the_loss_is_guessed_there`: seen at loss is false.
- `test_a_defender_off_camera_when_he_got_back_is_guessed_there`: seen at end is false.
- `test_a_defender_who_never_got_back_is_judged_at_the_window_end`: the end is the window end.
- `outcome_for`: the outcome of the synthetic loss with a given window end and attack directions.
- `test_a_loss_with_no_attack_direction_is_dropped_for_that_reason`: no attack direction, no window, no records.
- `test_a_loss_whose_window_is_under_two_seconds_is_dropped_for_that_reason`: window too short, no window, no records.
- `test_a_loss_with_the_ball_missing_for_the_whole_window_is_dropped_with_its_window`: the window is kept, the records are empty.
- `test_a_kept_loss_carries_its_window_and_records`: no drop reason, the window rows and the tagged records.
- `match_with_teams_switching_ends_at_half_time`: the synthetic match followed by a second half with every position mirrored.
- `test_a_match_whose_teams_switch_ends_at_half_time_gives_the_same_records_in_both_halves`: a mirrored loss in the second half, attacking the other way, gives the same record.

## tests/test_skillcorner_adapter.py
- `player_entry`: one fake lineup entry.
- `metadata`: fake match metadata.
- `tracking_line`: one fake tracking frame as a JSON line.
- `possession_rows`: fake player-possession events.
- `write_match`: writes the tiny fake SkillCorner folder.
- `test_tracking_is_loaded_on_a_contiguous_frame_grid`: adapter frame grid and columns.
- `test_missing_tracking_values_stay_blank_and_unseen`: missing ball and player values stay NaN and unseen, with the grid's types.
- `test_a_match_session_answers_losses_sides_names_and_pitch_from_one_folder`: one opened folder answers every per-match question.
- `test_losses_are_found_where_the_other_team_regains`: adapter loss detection and window end.
- `test_a_loss_with_no_later_possession_has_no_window_end`: no fake frame number when the losing team never has the ball again.
- `test_the_attack_sign_of_a_team_follows_its_attacking_side_in_the_events`: attack sign from the events.
- `events_with_blank`: fake events with one blank value, read back from CSV.
- `test_a_blank_attacking_side_stops_with_a_clear_message`: no guessed attack direction.
- `test_a_blank_first_possession_flag_stops_with_a_clear_message`: no losses invented from a blank flag.
- `test_a_regain_across_half_time_is_not_a_loss`: half time is not a loss.

- `test_role_acronyms_map_to_the_registered_groups`: role map and excluded acronyms.
- `danger_events`: fake possessions with a shot or a box entry and a regain by the losing team.
- `test_danger_counts_a_shot_before_the_losing_team_wins_the_ball_back`: danger inside the rules.
- `test_danger_ignores_a_shot_after_the_losing_team_wins_the_ball_back`: the regain ends the count.
- `test_danger_ignores_a_shot_after_fifteen_seconds`: the 15 s horizon.
- `test_possession_share_is_the_count_of_player_possessions`: share by count.
- `test_the_first_danger_is_the_end_frame_and_kind_of_the_first_dangerous_possession`: the danger moment and its kind.
- `test_a_box_entry_is_a_danger_of_its_own_kind`: a box entry is reported as one.
- `test_a_danger_with_no_later_regain_by_the_losing_team_still_counts`: no regain means no cut-off.
- `off_ball_run_events`: fake SkillCorner off-ball run and passing option rows.
- `test_off_ball_runs_use_targeted_pass_frame_when_linked_else_run_end`: critical frame selection for targeted and untargeted runs.
- `run_match_tracking_line`: one fake tracking frame where the defender is off camera at run start.
- `run_match_events`: combines fake possession rows with a linked off-ball run and passing option.
- `write_run_match`: writes a fake SkillCorner match folder containing off-ball runs and passing options.
- `test_skillcorner_runs_preserve_seen_flags_into_run_verdicts`: end-to-end seen flag propagation from SkillCorner JSONL into `match_run_verdicts`.

## tests/test_runreach_calibration.py
- `test_parameter_grid_sweeps_every_acceleration_velocity_and_position_margin`: full Cartesian grid sweep.
- `test_pick_rule_chooses_the_highest_unreachable_share_within_one_percent_violations`: pick rule within the 1% pair-violation target.
- `test_pick_rule_breaks_unreachable_ties_by_smallest_limits`: deterministic tie-breaking by smallest limits.
- `test_pick_rule_stops_clearly_when_no_parameter_meets_the_violation_target`: clear error when no candidate meets the target.
- `synthetic_rival_match`: synthetic match where a defender runs away from an off-ball runner.
- `test_lens_dominates_speed_and_drift_discs_and_records_zero_monotonicity_breaches`: rival metrics, soundness and zero monotonicity breaches.

## tests/test_team_clock.py
- `actual_times_after`: actual times that are never earlier than the bounds.
- `test_actual_count_never_exceeds_possible_count`: Theorem 3 for counts.
- `test_kth_actual_recovery_never_precedes_kth_possible`: Theorem 3 for order statistics.
- `test_counts_step_up_at_each_reach_time`: worked example of the counts.

## tests/test_runreach_properties.py
- `polar_vector`: 2D vector from length and angle.
- `unpack_state`: unpacks a Hypothesis defender state into start position, velocity, top speed and speed cap.
- `clip_velocity_norm`: clips a 2D velocity vector to a speed cap by Euclidean projection.
- `step_acceleration`: zero acceleration while coasting, or bounded 2D push afterwards.
- `simulate_trajectory`: simulates an admissible discrete-time 2D trajectory with coasting and speed cap.
- `lens_distance`: exact distance from a single 2D target array to a reachable lens.
- `gap_to_target`: exact distance from a target to the zero-margin reachable lens at a given reaction delay.
- `single_budget`: bisected reaction budget for a single defender and target.
- `circle_boundary_points`: dense sample of points around a circle.
- `sampled_lens_boundary`: dense boundary points of the intersection of the drift and sprint discs.
- `test_every_admissible_trajectory_ends_inside_the_lens`: soundness of the 2D reachable lens over simulated runs.
- `test_reach_gap_is_non_decreasing_in_reaction_delay`: monotonicity of reach gap in coasting reaction delay.
- `disc_lower_bound`: max signed distance outside the drift and sprint discs.
- `test_exact_distance_matches_dense_boundary_sampling_and_disc_bounds`: exact lens distance versus dense boundary sampling and disc lower bounds.
- `test_rigid_motions_preserve_lens_distances_and_budgets`: translation and rotation invariance of lens distance and reaction budget.
- `concentric_expected_distance`: exact radial distance when drift and sprint discs share a centre.
- `test_concentric_discs_never_use_degenerate_centre_candidates`: concentric-disc guard when stationary or coasting for the full horizon.
- `test_reaction_budget_equals_the_latest_reaching_delay`: bisected reaction budget is the latest delay within reach distance.
- `tie_heavy_positions`: synthetic multi-defender trajectories engineered to produce frequent exact budget and distance ties.
- `tie_heavy_match`: synthetic match and off-ball run with goalkeeper and tied outfield defenders.
- `permute_match_players`: permutes the player columns of a `MatchTracking` instance.
- `test_verdicts_and_best_defender_do_not_depend_on_defender_order_including_ties`: permutation invariance of verdicts, best defender and reaction budget.

## tests/test_run_verdicts.py
- `make_match`: builds a synthetic `MatchTracking` from player IDs, teams, goalkeeper mask and 2D tracks.
- `static_match`: builds a stationary synthetic match from 2D coordinates.
- `standard_run`: builds a synthetic `OffBallRun` between two frames.
- `test_a_run_where_a_defender_ends_within_reach_distance_is_tracked`: `tracked` verdict when actual critical distance is at most reach distance.
- `test_a_run_beyond_every_defender_lens_is_unreachable`: `unreachable` verdict when no defender lens reaches within reach distance.
- `test_a_coachable_run_gives_the_hand_computed_reaction_budget`: `coachable` verdict and exact hand-computed reaction budget.
- `test_start_velocity_uses_only_positions_before_run_start`: sprint after run start does not leak into start velocity.
- `test_outfield_defender_is_preferred_over_goalkeeper_unless_only_goalkeeper_can_reach`: goalkeeper preference rule.
- `test_exact_ties_break_by_reach_gap_then_actual_distance_then_defender_id`: deterministic tie-breaking by smallest defender ID when symmetric.
- `test_runs_shorter_than_minimum_horizon_are_dropped_with_reason`: `minimum_horizon_seconds` drop reason and override.
- `test_seen_at_start_flags_reflect_camera_detection`: camera detection flags at run start.
- `test_seen_at_end_flags_reflect_camera_detection`: camera detection flags at critical frame.
- `test_budget_ties_prefer_closer_critical_position_before_smaller_defender_id`: critical-distance tie-break precedes defender ID.
- `test_per_player_top_speed_overrides_the_shared_default`: caller per-player top speeds override the shared default.

## tests/test_figures.py
- `sample_transition_evidence`: synthetic transition evaluation dictionary for proof figure tests.
- `sample_runreach_evidence`: synthetic off-ball run evaluation dictionary for proof figure tests.
- `synthetic_run_moment`: synthetic `RunMoment` with configurable seen flags for figure tests.
- `synthetic_run_clip_view`: synthetic off-ball run clip with both seen and guessed defenders.
- `test_lens_polygon_stays_inside_reachable_lens`: verifies sampled lens boundary vertices lie inside the 2D reachable lens.
- `test_run_row_never_names_guessed_defenders`: verifies ADR 0007 name hiding on rendered off-ball run panels.
- `test_two_panel_proof_figure_renders_both_axes`: verifies single-panel and two-panel proof figure rendering.
