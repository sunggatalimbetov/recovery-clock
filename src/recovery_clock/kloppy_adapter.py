import numpy as np
import pandas as pd
from kloppy.domain import BallState, Frame, Orientation, Player, PositionType, Provider, TrackingDataset

from recovery_clock.match_model import MatchTracking, PossessionLoss, blank_tracking_arrays
from recovery_clock.runreach import OffBallRun

REAL_SIDE_ORIENTATIONS = (Orientation.HOME_AWAY, Orientation.AWAY_HOME)


def integer_identifier(identifier: object) -> int:
    text = str(identifier)
    if not text.isdigit():
        message = f"kloppy id {text!r} is not numeric; the adapter needs numeric player and team ids."
        raise ValueError(message)
    return int(text)


def metric_centred_dataset(dataset: TrackingDataset) -> TrackingDataset:
    orientation = dataset.metadata.orientation
    target_orientation = orientation if orientation in REAL_SIDE_ORIENTATIONS else Orientation.HOME_AWAY
    return dataset.transform(to_coordinate_system=Provider.SKILLCORNER, to_orientation=target_orientation)


def dataset_players(dataset: TrackingDataset) -> list[Player]:
    return [player for team in dataset.metadata.teams for player in team.players]


def is_goalkeeper(player: Player) -> bool:
    return player.starting_position == PositionType.Goalkeeper


def fill_kloppy_frame(arrays: dict[str, np.ndarray], row: int, frame: Frame, column_of: dict) -> None:
    arrays["periods"][row] = frame.period.id
    if frame.ball_coordinates is not None:
        arrays["ball_x"][row] = frame.ball_coordinates.x
        arrays["ball_y"][row] = frame.ball_coordinates.y
    for player, player_data in frame.players_data.items():
        column = column_of.get(player.player_id)
        if column is None or player_data.coordinates is None:
            continue
        arrays["player_x"][row, column] = player_data.coordinates.x
        arrays["player_y"][row, column] = player_data.coordinates.y


def required_frame_rate(dataset: TrackingDataset) -> float:
    frame_rate = dataset.metadata.frame_rate
    if frame_rate is None:
        raise ValueError("The kloppy dataset has no frame rate.")
    return float(frame_rate)


def dataset_frame_span(dataset: TrackingDataset) -> tuple[int, int]:
    frame_ids = [frame.frame_id for frame in dataset.frames]
    first_frame = min(frame_ids)
    frame_count = max(frame_ids) - first_frame + 1
    return first_frame, frame_count


def match_tracking_from_kloppy(provider_dataset: TrackingDataset, match_id: str) -> MatchTracking:
    dataset = metric_centred_dataset(provider_dataset)
    players = dataset_players(dataset)
    column_of = {player.player_id: column for column, player in enumerate(players)}
    frame_rate = required_frame_rate(dataset)
    first_frame, frame_count = dataset_frame_span(dataset)
    arrays = blank_tracking_arrays(first_frame, frame_count, len(players))
    for frame in dataset.frames:
        fill_kloppy_frame(arrays, frame.frame_id - first_frame, frame, column_of)
    return MatchTracking(
        match_id=match_id,
        frame_rate=frame_rate,
        player_ids=np.array([integer_identifier(player.player_id) for player in players]),
        player_team_ids=np.array([integer_identifier(player.team.team_id) for player in players]),
        goalkeeper_mask=np.array([is_goalkeeper(player) for player in players]),
        **arrays,
    )


def attack_signs_from_goalkeepers(match: MatchTracking) -> dict[tuple[int, int], float]:
    signs = {}
    for period in sorted(set(match.periods.tolist()) - {0}):
        in_period = match.periods == period
        for team_id in np.unique(match.player_team_ids):
            team_goalkeepers = match.goalkeeper_mask & (match.player_team_ids == team_id)
            goalkeeper_x = match.player_x[in_period][:, team_goalkeepers]
            if np.isnan(goalkeeper_x).all():
                continue
            signs[(int(period), int(team_id))] = 1.0 if np.nanmedian(goalkeeper_x) < 0 else -1.0
    return signs


def loss_from_row(row: pd.Series) -> PossessionLoss:
    regain_frame = row["regain_frame"]
    window_end_frame = None if pd.isna(regain_frame) else int(regain_frame) - 1
    return PossessionLoss(int(row["frame"]), int(row["period"]), int(row["losing_team_id"]), window_end_frame)


def losses_from_table(table: pd.DataFrame) -> list[PossessionLoss]:
    return [loss_from_row(row) for _, row in table.iterrows()]


def find_window_end_frame(
    frames: list[Frame],
    start_position: int,
    period: int,
    losing_team_id: int,
) -> int | None:
    previous_frame_id = frames[start_position].frame_id
    for frame in frames[start_position + 1 :]:
        if frame.period.id != period:
            return previous_frame_id
        if frame.ball_state == BallState.DEAD:
            return frame.frame_id - 1
        if frame.ball_owning_team is not None:
            owner_id = integer_identifier(frame.ball_owning_team.team_id)
            if owner_id == losing_team_id:
                return frame.frame_id - 1
        previous_frame_id = frame.frame_id
    return None


def loss_at_switch(
    frames: list[Frame],
    position: int,
    period: int,
    losing_team_id: int,
) -> PossessionLoss:
    frame_number = frames[position].frame_id
    window_end = find_window_end_frame(frames, position, period, losing_team_id)
    return PossessionLoss(frame_number, period, losing_team_id, window_end)


def losses_from_ball_owning_team(dataset: TrackingDataset) -> list[PossessionLoss]:
    frames = sorted(dataset.frames, key=lambda frame: frame.frame_id)
    losses: list[PossessionLoss] = []
    previous_period: int | None = None
    previous_owner: int | None = None
    for position, frame in enumerate(frames):
        period = frame.period.id
        if period != previous_period or frame.ball_state == BallState.DEAD:
            previous_period, previous_owner = period, None
        if frame.ball_state == BallState.DEAD or frame.ball_owning_team is None:
            continue
        owner = integer_identifier(frame.ball_owning_team.team_id)
        if previous_owner is not None and owner != previous_owner:
            loss = loss_at_switch(frames, position, period, previous_owner)
            losses.append(loss)
        previous_owner = owner
    return losses


def optional_string(row: pd.Series, column: str) -> str:
    if column not in row.index or pd.isna(row[column]):
        return ""
    return str(row[column])


def optional_flag(row: pd.Series, column: str) -> bool:
    if column not in row.index or pd.isna(row[column]):
        return False
    return bool(row[column])


def run_from_row(row: pd.Series) -> OffBallRun:
    subtype = optional_string(row, "subtype")
    targeted = optional_flag(row, "targeted")
    received = optional_flag(row, "received")
    return OffBallRun(
        run_id=str(row["run_id"]),
        period=int(row["period"]),
        frame_start=int(row["frame_start"]),
        critical_frame=int(row["critical_frame"]),
        runner_id=int(row["runner_id"]),
        attacking_team_id=int(row["attacking_team_id"]),
        subtype=subtype,
        targeted=targeted,
        received=received,
    )


def runs_from_table(table: pd.DataFrame) -> list[OffBallRun]:
    return [run_from_row(row) for _, row in table.iterrows()]
