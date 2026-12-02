from dataclasses import replace

import numpy as np

from recovery_clock.match_model import MatchTracking
from recovery_clock.runreach import (
    COACHABLE,
    HORIZON_TOO_SHORT,
    TRACKED,
    UNREACHABLE,
    OffBallRun,
    RunReachSettings,
    match_run_verdicts,
)

FRAME_RATE = 10.0
MATCH_ROWS = 100
ZERO_MARGIN_SETTINGS = RunReachSettings(
    max_acceleration=6.0,
    top_speed=8.0,
    speed_margin=0.0,
    velocity_margin=0.0,
    position_margin=0.0,
    reach_distance=3.0,
    minimum_horizon_seconds=0.5,
    smoothing_seconds=0.1,
    velocity_lag_seconds=0.2,
)


def make_match(
    player_ids: list[int],
    team_ids: list[int],
    goalkeepers: list[bool],
    positions_x: np.ndarray,
    positions_y: np.ndarray,
) -> MatchTracking:
    frame_numbers = np.arange(MATCH_ROWS)
    periods = np.ones(MATCH_ROWS, dtype=np.int8)
    ball_zeros = np.zeros(MATCH_ROWS, dtype=np.float32)
    ids_array = np.array(player_ids)
    x_array = positions_x.astype(np.float32)
    y_array = positions_y.astype(np.float32)
    detected = np.ones((MATCH_ROWS, len(player_ids)), dtype=bool)
    teams_array = np.array(team_ids)
    goalkeeper_array = np.array(goalkeepers)
    return MatchTracking(
        match_id="synthetic-runs",
        frame_numbers=frame_numbers,
        frame_rate=FRAME_RATE,
        periods=periods,
        ball_x=ball_zeros,
        ball_y=ball_zeros,
        player_ids=ids_array,
        player_x=x_array,
        player_y=y_array,
        player_detected=detected,
        player_team_ids=teams_array,
        goalkeeper_mask=goalkeeper_array,
    )


def static_match(
    coordinates: list[tuple[float, float]], goalkeepers: list[bool] | None = None
) -> MatchTracking:
    player_count = len(coordinates)
    goalkeeper_flags = goalkeepers if goalkeepers is not None else [False] * player_count
    player_ids = [*range(1, player_count), 99]
    team_ids = [100] * (player_count - 1) + [200]
    positions_x = np.tile([xy[0] for xy in coordinates], (MATCH_ROWS, 1))
    positions_y = np.tile([xy[1] for xy in coordinates], (MATCH_ROWS, 1))
    return make_match(player_ids, team_ids, goalkeeper_flags, positions_x, positions_y)


def standard_run(frame_start: int = 20, critical_frame: int = 40) -> OffBallRun:
    return OffBallRun(
        run_id="run-1",
        period=1,
        frame_start=frame_start,
        critical_frame=critical_frame,
        runner_id=99,
        attacking_team_id=200,
    )


def test_a_run_where_a_defender_ends_within_reach_distance_is_tracked():
    match = static_match([(18.0, 0.0), (20.0, 0.0)])
    run = standard_run(frame_start=20, critical_frame=30)
    verdicts = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS)
    row = verdicts.iloc[0]
    assert row["verdict"] == TRACKED
    assert row["drop_reason"] is None
    assert abs(row["actual_gap"] - 2.0) < 1e-6


def test_a_run_beyond_every_defender_lens_is_unreachable():
    match = static_match([(0.0, 0.0), (30.0, 0.0)])
    run = standard_run(frame_start=20, critical_frame=30)
    verdicts = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS)
    row = verdicts.iloc[0]
    assert row["verdict"] == UNREACHABLE
    assert abs(row["actual_gap"] - 30.0) < 1e-6
    assert abs(row["best_reach_gap"] - 27.0) < 1e-6
    assert np.isnan(row["reaction_budget"])
    assert np.isnan(row["best_defender_id"])


def test_a_coachable_run_gives_the_hand_computed_reaction_budget():
    match = static_match([(0.0, 0.0), (6.0, 0.0)])
    run = standard_run(frame_start=20, critical_frame=40)
    verdicts = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS)
    row = verdicts.iloc[0]
    assert row["verdict"] == COACHABLE
    assert row["best_defender_id"] == 1
    assert abs(row["best_reach_gap"] - 0.0) < 1e-6
    assert abs(row["reaction_budget"] - 1.0) < 1e-6


def test_start_velocity_uses_only_positions_before_run_start():
    elapsed = np.arange(MATCH_ROWS) / FRAME_RATE
    sprint_after_start = np.clip(elapsed - 2.0, 0.0, None)
    defender_x = 0.0 - 7.0 * sprint_after_start
    runner_x = np.full(MATCH_ROWS, 6.0)
    positions_x = np.stack([defender_x, runner_x], axis=1)
    positions_y = np.zeros_like(positions_x)
    match = make_match([1, 99], [100, 200], [False, False], positions_x, positions_y)
    run = standard_run(frame_start=20, critical_frame=40)
    verdicts = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS)
    row = verdicts.iloc[0]
    assert row["verdict"] == COACHABLE
    assert abs(row["reaction_budget"] - 1.0) < 1e-6


def test_outfield_defender_is_preferred_over_goalkeeper_unless_only_goalkeeper_can_reach():
    both_reach_match = static_match([(5.5, 0.0), (0.0, 0.0), (10.0, 0.0)], [True, False, False])
    only_goalkeeper_match = static_match([(5.5, 0.0), (-40.0, 0.0), (10.0, 0.0)], [True, False, False])
    run = standard_run(frame_start=20, critical_frame=40)
    both_row = match_run_verdicts(both_reach_match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    goalkeeper_only_row = match_run_verdicts(only_goalkeeper_match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    assert both_row["verdict"] == COACHABLE
    assert both_row["best_defender_id"] == 2
    assert goalkeeper_only_row["verdict"] == COACHABLE
    assert goalkeeper_only_row["best_defender_id"] == 1


def test_exact_ties_break_by_reach_gap_then_actual_distance_then_defender_id():
    match = static_match([(0.0, 4.0), (0.0, -4.0), (0.0, 0.0)])
    swapped_ids = np.array([2, 1, 99])
    reversed_ids = replace(match, player_ids=swapped_ids)
    run = standard_run(frame_start=20, critical_frame=40)
    first_row = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    second_row = match_run_verdicts(reversed_ids, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    assert first_row["best_defender_id"] == 1
    assert second_row["best_defender_id"] == 1


def test_runs_shorter_than_minimum_horizon_are_dropped_with_reason():
    match = static_match([(0.0, 0.0), (6.0, 0.0)])
    short_run = standard_run(frame_start=20, critical_frame=24)
    default_row = match_run_verdicts(match, [short_run], ZERO_MARGIN_SETTINGS).iloc[0]
    custom_settings = replace(ZERO_MARGIN_SETTINGS, minimum_horizon_seconds=0.3)
    custom_row = match_run_verdicts(match, [short_run], custom_settings).iloc[0]
    assert default_row["verdict"] is None
    assert default_row["drop_reason"] == HORIZON_TOO_SHORT
    assert custom_row["drop_reason"] is None
    assert custom_row["verdict"] == UNREACHABLE


def test_seen_at_start_flags_reflect_camera_detection():
    base_match = static_match([(0.0, 0.0), (6.0, 0.0)])
    unseen_start = base_match.player_detected.copy()
    unseen_start[20, 0] = False
    start_match = replace(base_match, player_detected=unseen_start)
    run = standard_run(frame_start=20, critical_frame=40)
    start_row = match_run_verdicts(start_match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    assert not start_row["seen_at_start"]
    assert start_row["seen_at_end"]
    assert not start_row["responsible_seen_at_start"]
    assert not start_row["closest_seen_at_start"]
    assert not start_row["all_defenders_seen_at_start"]


def test_seen_at_end_flags_reflect_camera_detection():
    base_match = static_match([(0.0, 0.0), (6.0, 0.0)])
    unseen_end = base_match.player_detected.copy()
    unseen_end[40, 0] = False
    end_match = replace(base_match, player_detected=unseen_end)
    run = standard_run(frame_start=20, critical_frame=40)
    end_row = match_run_verdicts(end_match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    assert end_row["seen_at_start"]
    assert not end_row["seen_at_end"]
    assert not end_row["responsible_seen_at_end"]
    assert not end_row["all_defenders_seen_at_end"]


def test_budget_ties_prefer_closer_critical_position_before_smaller_defender_id():
    positions_x = np.tile([2.5, 2.5, 0.0], (MATCH_ROWS, 1))
    positions_x[25:, 0] = 5.0
    positions_x[25:, 1] = 4.0
    positions_y = np.zeros_like(positions_x)
    match = make_match([1, 9, 99], [100, 100, 200], [False, False, False], positions_x, positions_y)
    run = standard_run(frame_start=20, critical_frame=30)
    row = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    assert row["verdict"] == COACHABLE
    assert abs(row["reaction_budget"] - 1.0) < 1e-6
    assert row["best_defender_id"] == 9


def test_per_player_top_speed_overrides_the_shared_default():
    slow_cap_settings = replace(ZERO_MARGIN_SETTINGS, max_acceleration=50.0, top_speed=4.0)
    match = static_match([(0.0, 0.0), (10.0, 0.0)])
    run = standard_run(frame_start=20, critical_frame=30)
    default_row = match_run_verdicts(match, [run], slow_cap_settings).iloc[0]
    override_row = match_run_verdicts(match, [run], slow_cap_settings, player_top_speeds={1: 9.0}).iloc[0]
    assert default_row["verdict"] == UNREACHABLE
    assert override_row["verdict"] == COACHABLE
