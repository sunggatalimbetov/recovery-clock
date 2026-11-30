import numpy as np

from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings
from recovery_clock.recovery import match_recovery_records

FRAME_RATE = 10.0
FRAME_COUNT = 200


def synthetic_match(defender_speed: float) -> MatchTracking:
    elapsed = np.arange(FRAME_COUNT) / FRAME_RATE
    defender_x = 30.0 - defender_speed * elapsed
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
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=10**9)
    records = match_recovery_records(match, [loss], {(1, 100): 1.0}, {1: 8.0}, RecoverySettings())
    return records.iloc[0].to_dict()


def test_only_the_outfield_defender_upfield_of_the_ball_is_recorded():
    match = synthetic_match(defender_speed=3.0)
    loss = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=10**9)
    records = match_recovery_records(match, [loss], {(1, 100): 1.0}, {1: 8.0}, RecoverySettings())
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
