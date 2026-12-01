from dataclasses import replace

import numpy as np
import pandas as pd

from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings
from recovery_clock.recovery import (
    BALL_MISSING_FOR_THE_WHOLE_WINDOW,
    NO_ATTACK_DIRECTION,
    WINDOW_TOO_SHORT,
    LossOutcome,
    match_loss_outcomes,
    match_recovery_records,
)

FRAME_RATE = 10.0
FRAME_COUNT = 200


def synthetic_match(defender_speed: float) -> MatchTracking:
    elapsed = np.arange(FRAME_COUNT) / FRAME_RATE
    return match_with_defender_path(30.0 - defender_speed * elapsed)


def match_with_defender_path(defender_x: np.ndarray) -> MatchTracking:
    attacker_x = np.full(FRAME_COUNT, 10.0)
    goalkeeper_x = np.full(FRAME_COUNT, -50.0)
    player_x = np.stack([defender_x, attacker_x, goalkeeper_x], axis=1).astype(np.float32)
    return MatchTracking(
        match_id="synthetic",
        frame_numbers=np.arange(FRAME_COUNT),
        frame_rate=FRAME_RATE,
        periods=np.ones(FRAME_COUNT, dtype=np.int8),
        ball_x=np.full(FRAME_COUNT, 10.0, dtype=np.float32),
        ball_y=np.zeros(FRAME_COUNT, dtype=np.float32),
        player_ids=np.array([1, 2, 3]),
        player_x=player_x,
        player_y=np.zeros_like(player_x),
        player_detected=np.ones_like(player_x, dtype=bool),
        player_team_ids=np.array([100, 200, 100]),
        goalkeeper_mask=np.array([False, False, True]),
    )


def records_for(defender_speed: float) -> dict:
    match = synthetic_match(defender_speed)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    records = match_recovery_records(match, [loss], {(1, 100): 1.0}, RecoverySettings())
    return records.iloc[0].to_dict()


def test_only_the_outfield_defender_upfield_of_the_ball_is_recorded():
    match = synthetic_match(defender_speed=3.0)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    records = match_recovery_records(match, [loss], {(1, 100): 1.0}, RecoverySettings())
    assert records["player_id"].tolist() == [1]


def test_a_jogging_defender_is_later_than_the_envelope():
    record = records_for(defender_speed=3.0)
    assert record["actual_time"] > record["envelope_time"]
    assert record["envelope_time"] >= record["top_speed_time"]


def test_required_distance_matches_the_geometry():
    record = records_for(defender_speed=3.0)
    defender_x_at_loss = 30.0 - 3.0 * 5.0
    expected_required = defender_x_at_loss - 10.0 + 1.0
    assert abs(record["required_start"] - expected_required) < 0.2


def test_start_speed_uses_only_positions_before_the_loss():
    elapsed = np.arange(FRAME_COUNT) / FRAME_RATE
    loss_seconds = 5.0
    sprint_seconds = np.clip(elapsed - loss_seconds, 0.0, None)
    match = match_with_defender_path(30.0 - 6.0 * sprint_seconds)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    records = match_recovery_records(match, [loss], {(1, 100): 1.0}, RecoverySettings())
    assert records.iloc[0]["initial_goalward_speed"] == 0.0


def test_without_player_speeds_every_defender_gets_the_shared_top_speed():
    record = records_for(defender_speed=3.0)
    assert record["top_speed"] == RecoverySettings().max_speed


def test_a_player_speed_overrides_the_shared_top_speed():
    match = synthetic_match(defender_speed=3.0)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    signs = {(1, 100): 1.0}
    records = match_recovery_records(match, [loss], signs, RecoverySettings(), player_top_speeds={1: 9.0})
    assert records.iloc[0]["top_speed"] == 9.0


def record_with_defender_unseen(defender_speed: float, unseen_frames: slice) -> dict:
    match = synthetic_match(defender_speed)
    detected = np.ones_like(match.player_detected)
    detected[unseen_frames, 0] = False
    unseen_match = replace(match, player_detected=detected)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    records = match_recovery_records(unseen_match, [loss], {(1, 100): 1.0}, RecoverySettings())
    return records.iloc[0].to_dict()


def test_a_defender_off_camera_at_the_loss_is_guessed_there():
    record = record_with_defender_unseen(defender_speed=3.0, unseen_frames=slice(45, 56))
    assert not np.isnan(record["actual_time"])
    assert not record["seen_at_loss"]
    assert record["seen_at_end"]


def test_a_defender_off_camera_when_he_got_back_is_guessed_there():
    record = record_with_defender_unseen(defender_speed=3.0, unseen_frames=slice(60, 80))
    assert not np.isnan(record["actual_time"])
    assert record["seen_at_loss"]
    assert not record["seen_at_end"]


def test_a_defender_who_never_got_back_is_judged_at_the_window_end():
    record = record_with_defender_unseen(defender_speed=0.0, unseen_frames=slice(120, 200))
    assert np.isnan(record["actual_time"])
    assert record["seen_at_loss"]
    assert not record["seen_at_end"]


def time_to_intercept_record(defender_x: np.ndarray, reaction_time: float) -> dict:
    match = match_with_defender_path(defender_x)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    settings = RecoverySettings(rival_reaction_time=reaction_time)
    records = match_recovery_records(match, [loss], {(1, 100): 1.0}, settings)
    return records.iloc[0].to_dict()


def first_frame_time_at_or_after(seconds: float) -> float:
    return np.ceil(seconds * FRAME_RATE - 1e-9) / FRAME_RATE


def test_the_time_to_intercept_rival_keeps_running_back_while_reacting():
    elapsed = np.arange(FRAME_COUNT) / FRAME_RATE
    record = time_to_intercept_record(30.0 - 3.0 * elapsed, reaction_time=0.5)
    assert abs(record["initial_goalward_speed"] - 3.0) < 1e-6
    running_seconds = (record["required_start"] - 3.0 * 0.5) / RecoverySettings().max_speed
    expected_time = first_frame_time_at_or_after(0.5 + running_seconds)
    assert abs(record["time_to_intercept_time"] - expected_time) < 1e-9


def test_the_time_to_intercept_rival_pays_to_turn_a_defender_running_upfield():
    elapsed = np.arange(FRAME_COUNT) / FRAME_RATE
    record = time_to_intercept_record(30.0 + 2.0 * elapsed, reaction_time=0.5)
    assert abs(record["initial_goalward_speed"] + 2.0) < 1e-6
    turning_seconds = 2.0
    running_seconds = (record["required_start"] + 2.0 * 0.5) / RecoverySettings().max_speed
    expected_time = first_frame_time_at_or_after(turning_seconds + 0.5 + running_seconds)
    assert abs(record["time_to_intercept_time"] - expected_time) < 1e-9


def outcome_for(match: MatchTracking, window_end_frame: int | None, attack_signs: dict) -> LossOutcome:
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=window_end_frame)
    outcomes = match_loss_outcomes(match, [loss], attack_signs, RecoverySettings())
    return outcomes[0]


def test_a_loss_with_no_attack_direction_is_dropped_for_that_reason():
    match = synthetic_match(defender_speed=3.0)
    outcome = outcome_for(match, window_end_frame=None, attack_signs={})
    assert outcome.drop_reason == NO_ATTACK_DIRECTION
    assert outcome.window_frame_range is None
    assert outcome.records == []


def test_a_loss_whose_window_is_under_two_seconds_is_dropped_for_that_reason():
    match = synthetic_match(defender_speed=3.0)
    outcome = outcome_for(match, window_end_frame=65, attack_signs={(1, 100): 1.0})
    assert outcome.drop_reason == WINDOW_TOO_SHORT
    assert outcome.window_frame_range is None
    assert outcome.records == []


def test_a_loss_with_the_ball_missing_for_the_whole_window_is_dropped_with_its_window():
    match = synthetic_match(defender_speed=3.0)
    ball_x = np.full(FRAME_COUNT, np.nan, dtype=np.float32)
    ball_x[:50] = 10.0
    ball_x[131:] = 10.0
    match_without_ball = replace(match, ball_x=ball_x)
    outcome = outcome_for(match_without_ball, window_end_frame=None, attack_signs={(1, 100): 1.0})
    assert outcome.drop_reason == BALL_MISSING_FOR_THE_WHOLE_WINDOW
    assert outcome.window_frame_range == (50, 130)
    assert outcome.records == []


def test_a_kept_loss_carries_its_window_and_records():
    match = synthetic_match(defender_speed=3.0)
    outcome = outcome_for(match, window_end_frame=100, attack_signs={(1, 100): 1.0})
    assert outcome.drop_reason is None
    assert outcome.window_frame_range == (50, 100)
    assert [record["player_id"] for record in outcome.records] == [1]
    assert outcome.records[0]["loss_frame"] == 50
    assert outcome.records[0]["window_seconds"] == 5.0


def match_with_teams_switching_ends_at_half_time() -> MatchTracking:
    first_half = synthetic_match(defender_speed=3.0)
    player_x = np.concatenate([first_half.player_x, -first_half.player_x])
    player_y = np.concatenate([first_half.player_y, -first_half.player_y])
    ball_x = np.concatenate([first_half.ball_x, -first_half.ball_x])
    ball_y = np.concatenate([first_half.ball_y, -first_half.ball_y])
    player_detected = np.concatenate([first_half.player_detected, first_half.player_detected])
    halves = np.array([1, 2], dtype=np.int8)
    periods = np.repeat(halves, FRAME_COUNT)
    frame_numbers = np.arange(2 * FRAME_COUNT)
    return replace(
        first_half,
        frame_numbers=frame_numbers,
        periods=periods,
        ball_x=ball_x,
        ball_y=ball_y,
        player_x=player_x,
        player_y=player_y,
        player_detected=player_detected,
    )


def test_a_match_whose_teams_switch_ends_at_half_time_gives_the_same_records_in_both_halves():
    match = match_with_teams_switching_ends_at_half_time()
    first_half_loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=None)
    second_half_loss = PossessionLoss(frame_number=250, period=2, losing_team_id=100, window_end_frame=None)
    losses = [first_half_loss, second_half_loss]
    attack_signs = {(1, 100): 1.0, (2, 100): -1.0}
    records = match_recovery_records(match, losses, attack_signs, RecoverySettings())
    records_without_the_loss = records.drop(columns=["loss_frame", "period"])
    assert len(records) == 2
    pd.testing.assert_series_equal(
        records_without_the_loss.iloc[0], records_without_the_loss.iloc[1], check_names=False
    )
