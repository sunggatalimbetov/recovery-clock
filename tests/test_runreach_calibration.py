import numpy as np
import pandas as pd
import pytest

from recovery_clock.match_model import MatchTracking
from recovery_clock.runreach import (
    ACCELERATION_GRID,
    POSITION_MARGIN_GRID,
    VELOCITY_MARGIN_GRID,
    NoValidRunReachParameterError,
    OffBallRun,
    RunReachSettings,
    match_run_evaluation_rows,
    pick_calibrated_parameters,
    runreach_parameter_grid,
)


def test_parameter_grid_sweeps_every_acceleration_velocity_and_position_margin():
    grid = runreach_parameter_grid()
    expected_count = len(ACCELERATION_GRID) * len(VELOCITY_MARGIN_GRID) * len(POSITION_MARGIN_GRID)
    assert len(grid) == expected_count
    assert {item.max_acceleration for item in grid} == set(ACCELERATION_GRID)
    assert {item.velocity_margin for item in grid} == set(VELOCITY_MARGIN_GRID)
    assert {item.position_margin for item in grid} == set(POSITION_MARGIN_GRID)


def test_pick_rule_chooses_the_highest_unreachable_share_within_one_percent_violations():
    table = pd.DataFrame(
        {
            "max_acceleration": [5.0, 6.0, 6.0, 7.0],
            "velocity_margin": [0.0, 0.25, 0.5, 0.5],
            "position_margin": [0.1, 0.2, 0.3, 0.3],
            "pair_violation_rate": [0.025, 0.008, 0.004, 0.002],
            "pair_soundness": [0.975, 0.992, 0.996, 0.998],
            "unreachable_of_free": [0.45, 0.38, 0.31, 0.25],
        }
    )
    picked = pick_calibrated_parameters(table)
    assert picked["max_acceleration"] == 6.0
    assert picked["velocity_margin"] == 0.25
    assert picked["position_margin"] == 0.2


def test_pick_rule_breaks_unreachable_ties_by_smallest_limits():
    table = pd.DataFrame(
        {
            "max_acceleration": [7.0, 6.0, 6.0],
            "velocity_margin": [0.5, 0.5, 0.25],
            "position_margin": [0.3, 0.2, 0.3],
            "pair_violation_rate": [0.005, 0.005, 0.005],
            "pair_soundness": [0.995, 0.995, 0.995],
            "unreachable_of_free": [0.30, 0.30, 0.30],
        }
    )
    picked = pick_calibrated_parameters(table)
    assert picked["max_acceleration"] == 6.0
    assert picked["velocity_margin"] == 0.25
    assert picked["position_margin"] == 0.3


def test_pick_rule_stops_clearly_when_no_parameter_meets_the_violation_target():
    table = pd.DataFrame(
        {
            "max_acceleration": [5.0, 6.0],
            "velocity_margin": [0.0, 0.25],
            "position_margin": [0.1, 0.2],
            "pair_violation_rate": [0.03, 0.02],
            "pair_soundness": [0.97, 0.98],
            "unreachable_of_free": [0.4, 0.3],
        }
    )
    with pytest.raises(NoValidRunReachParameterError, match="violation target"):
        pick_calibrated_parameters(table)


def synthetic_rival_match() -> MatchTracking:
    frame_count = 60
    frame_numbers = np.arange(frame_count)
    periods = np.ones(frame_count, dtype=np.int8)
    ball_zeros = np.zeros(frame_count, dtype=np.float32)
    elapsed = np.arange(frame_count) / 10.0
    defender_x = -6.0 * elapsed
    runner_x = np.full(frame_count, 5.0)
    positions_x = np.stack([defender_x, runner_x], axis=1).astype(np.float32)
    positions_y = np.zeros_like(positions_x)
    player_ids = np.array([1, 99])
    team_ids = np.array([100, 200])
    goalkeepers = np.array([False, False])
    detected = np.ones((frame_count, 2), dtype=bool)
    return MatchTracking(
        match_id="rival-check",
        frame_numbers=frame_numbers,
        frame_rate=10.0,
        periods=periods,
        ball_x=ball_zeros,
        ball_y=ball_zeros,
        player_ids=player_ids,
        player_x=positions_x,
        player_y=positions_y,
        player_detected=detected,
        player_team_ids=team_ids,
        goalkeeper_mask=goalkeepers,
    )


def test_lens_dominates_speed_and_drift_discs_and_records_zero_monotonicity_breaches():
    match = synthetic_rival_match()
    run = OffBallRun("r1", 1, 20, 30, 99, 200)
    settings = RunReachSettings(
        max_acceleration=5.0,
        top_speed=8.0,
        speed_margin=0.0,
        velocity_margin=0.0,
        position_margin=0.0,
        smoothing_seconds=0.1,
    )
    rows = match_run_evaluation_rows(match, [run], settings)
    row = rows.iloc[0]
    assert row["verdict"] == "unreachable"
    assert row["monotonicity_breaches"] == 0
    assert row["drift_disc_unreachable"]
    assert row["unravel_unreachable"]
    assert row["pairs_inside_lens"] == 1
    assert row["speed_disc_pairs_inside"] == 1
    assert row["drift_disc_pairs_inside"] == 1
