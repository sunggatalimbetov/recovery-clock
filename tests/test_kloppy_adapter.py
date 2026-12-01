from datetime import timedelta

import numpy as np
import pandas as pd
from kloppy.domain import (
    DatasetFlag,
    Frame,
    Ground,
    Metadata,
    Orientation,
    Period,
    Player,
    PlayerData,
    Point,
    Point3D,
    PositionType,
    Provider,
    SkillCornerCoordinateSystem,
    Team,
    TrackingDataset,
)

from recovery_clock.kloppy_adapter import (
    attack_signs_from_goalkeepers,
    losses_from_table,
    match_tracking_from_kloppy,
)
from recovery_clock.match_model import MatchTracking, PossessionLoss

FRAME_COUNT = 20
PERIOD_START = timedelta(0)
PERIOD_END = timedelta(seconds=1)
FIRST_PERIOD = Period(id=1, start_timestamp=PERIOD_START, end_timestamp=PERIOD_END)


def two_team_metadata(home: Team, away: Team) -> Metadata:
    coordinate_system = SkillCornerCoordinateSystem(pitch_length=105, pitch_width=68)
    return Metadata(
        periods=[FIRST_PERIOD],
        teams=[home, away],
        coordinate_system=coordinate_system,
        pitch_dimensions=coordinate_system.pitch_dimensions,
        orientation=Orientation.HOME_AWAY,
        flags=DatasetFlag(0),
        provider=Provider.SKILLCORNER,
        frame_rate=10.0,
    )


def kloppy_frame(frame_id: int, players_data: dict, ball_coordinates: Point3D) -> Frame:
    elapsed_seconds = frame_id / 10
    timestamp = timedelta(seconds=elapsed_seconds)
    return Frame(
        period=FIRST_PERIOD,
        timestamp=timestamp,
        statistics=[],
        ball_owning_team=None,
        ball_state=None,
        frame_id=frame_id,
        players_data=players_data,
        other_data={},
        ball_coordinates=ball_coordinates,
    )


def dataset_with_a_missing_frame() -> TrackingDataset:
    home = Team(team_id="100", name="Home", ground=Ground.HOME)
    away = Team(team_id="200", name="Away", ground=Ground.AWAY)
    goalkeeper = Player(player_id="1", team=home, jersey_no=1, starting_position=PositionType.Goalkeeper)
    forward = Player(player_id="2", team=away, jersey_no=9)
    home.players.append(goalkeeper)
    away.players.append(forward)
    goalkeeper_data = PlayerData(coordinates=Point(-40.0, 1.0))
    forward_data = PlayerData(coordinates=Point(3.0, 2.0))
    ball = Point3D(0.5, 0.25, 0.0)
    untracked_ball = Point3D(np.nan, np.nan, np.nan)
    first_frame = kloppy_frame(10, {goalkeeper: goalkeeper_data}, ball)
    last_frame = kloppy_frame(12, {forward: forward_data}, untracked_ball)
    metadata = two_team_metadata(home, away)
    return TrackingDataset(records=[first_frame, last_frame], metadata=metadata)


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
    assert losses[1].window_end_frame is None


def test_a_kloppy_dataset_fills_a_contiguous_grid_and_leaves_gaps_blank_and_unseen():
    dataset = dataset_with_a_missing_frame()
    match = match_tracking_from_kloppy(dataset, "synthetic")
    assert match.frame_numbers.tolist() == [10, 11, 12]
    assert match.periods.tolist() == [1, 0, 1]
    assert match.periods.dtype == np.int8
    assert match.ball_x.dtype == np.float32
    assert match.player_y.dtype == np.float32
    assert np.isnan(match.ball_x[1:]).all()
    assert match.player_x[0, 0] == -40.0
    assert np.isnan(match.player_x[1]).all()
    assert match.player_detected.shape == (3, 2)
    assert not match.player_detected.any()
    assert match.goalkeeper_mask.tolist() == [True, False]
