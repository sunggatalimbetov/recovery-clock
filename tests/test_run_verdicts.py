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
FRAME_COUNT = 100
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
    count = len(player_ids)
    return MatchTracking(
        match_id="synthetic-runs",
        frame_numbers=np.arange(FRAME_COUNT),
        frame_rate=FRAME_RATE,
        periods=np.ones(FRAME_COUNT, dtype=np.int8),
        ball_x=np.zeros(FRAME_COUNT, dtype=np.float32),
        ball_y=np.zeros(FRAME_COUNT, dtype=np.float32),
        player_ids=np.array(player_ids),
        player_x=positions_x.astype(np.float32),
        player_y=positions_y.astype(np.float32),
        player_detected=np.ones((FRAME_COUNT, count), dtype=bool),
        player_team_ids=np.array(team_ids),
        goalkeeper_mask=np.array(goalkeepers),
    )


def static_match(coords: list[tuple[float, float]], goalkeepers: list[bool] | None = None) -> MatchTracking:
    player_count = len(coords)
    gk_flags = goalkeepers if goalkeepers is not None else [False] * player_count
    player_ids = [*range(1, player_count), 99]
    team_ids = [100] * (player_count - 1) + [200]
    xs = np.tile([xy[0] for xy in coords], (FRAME_COUNT, 1))
    ys = np.tile([xy[1] for xy in coords], (FRAME_COUNT, 1))
    return make_match(player_ids, team_ids, gk_flags, xs, ys)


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
    elapsed = np.arange(FRAME_COUNT) / FRAME_RATE
    sprint_after_start = np.clip(elapsed - 2.0, 0.0, None)
    defender_x = 0.0 - 7.0 * sprint_after_start
    runner_x = np.full(FRAME_COUNT, 6.0)
    xs = np.stack([defender_x, runner_x], axis=1)
    ys = np.zeros_like(xs)
    match = make_match([1, 99], [100, 200], [False, False], xs, ys)
    run = standard_run(frame_start=20, critical_frame=40)
    verdicts = match_run_verdicts(match, [run], ZERO_MARGIN_SETTINGS)
    row = verdicts.iloc[0]
    assert row["verdict"] == COACHABLE
    assert abs(row["reaction_budget"] - 1.0) < 1e-6


def test_outfield_defender_is_preferred_over_goalkeeper_unless_only_goalkeeper_can_reach():
    both_reach_match = static_match([(5.5, 0.0), (0.0, 0.0), (10.0, 0.0)], [True, False, False])
    only_gk_match = static_match([(5.5, 0.0), (-40.0, 0.0), (10.0, 0.0)], [True, False, False])
    run = standard_run(frame_start=20, critical_frame=40)
    both_row = match_run_verdicts(both_reach_match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    gk_only_row = match_run_verdicts(only_gk_match, [run], ZERO_MARGIN_SETTINGS).iloc[0]
    assert both_row["verdict"] == COACHABLE
    assert both_row["best_defender_id"] == 2
    assert gk_only_row["verdict"] == COACHABLE
    assert gk_only_row["best_defender_id"] == 1


def test_exact_ties_break_by_reach_gap_then_actual_distance_then_defender_id():
    match = static_match([(0.0, 4.0), (0.0, -4.0), (0.0, 0.0)])
    reversed_ids = replace(match, player_ids=np.array([2, 1, 99]))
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
    xs = np.tile([2.5, 2.5, 0.0], (FRAME_COUNT, 1))
    xs[25:, 0] = 5.0
    xs[25:, 1] = 4.0
    ys = np.zeros_like(xs)
    match = make_match([1, 9, 99], [100, 100, 200], [False, False, False], xs, ys)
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
