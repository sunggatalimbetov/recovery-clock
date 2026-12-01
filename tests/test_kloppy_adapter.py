import numpy as np
import pandas as pd

from recovery_clock.kloppy_adapter import attack_signs_from_goalkeepers, losses_from_table
from recovery_clock.match_model import MatchTracking, PossessionLoss

FRAME_COUNT = 20


def two_goalkeeper_match() -> MatchTracking:
    player_x = np.tile(np.array([-50.0, 10.0, 50.0, -10.0], dtype=np.float32), (FRAME_COUNT, 1))
    player_x[10:] = -player_x[10:]
    periods = np.array([1] * 10 + [2] * 10, dtype=np.int8)
    return MatchTracking(
        match_id="synthetic",
        frame_numbers=np.arange(FRAME_COUNT),
        frame_rate=10.0,
        periods=periods,
        ball_x=np.zeros(FRAME_COUNT, dtype=np.float32),
        ball_y=np.zeros(FRAME_COUNT, dtype=np.float32),
        player_ids=np.array([1, 2, 3, 4]),
        player_x=player_x,
        player_y=np.zeros_like(player_x),
        player_detected=np.zeros_like(player_x, dtype=bool),
        player_team_ids=np.array([100, 100, 200, 200]),
        goalkeeper_mask=np.array([True, False, True, False]),
    )


def test_attack_side_follows_the_goalkeeper_in_each_period():
    signs = attack_signs_from_goalkeepers(two_goalkeeper_match())
    assert signs == {(1, 100): 1.0, (1, 200): -1.0, (2, 100): -1.0, (2, 200): 1.0}


def test_losses_come_from_a_table_of_frames_and_teams():
    table = pd.DataFrame(
        {
            "frame": [50, 120],
            "period": [1, 2],
            "losing_team_id": [100, 200],
            "regain_frame": [80, np.nan],
        }
    )
    losses = losses_from_table(table)
    assert losses[0] == PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=79)
    assert losses[1].window_end_frame > 10**8
