import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from recovery_clock.match_model import MatchTracking, PossessionLoss, blank_tracking_arrays
from recovery_clock.runreach import OffBallRun

REGAIN_START_TYPES = frozenset({"recovery", "pass_interception"})
ATTACKING_SIDES = frozenset({"left_to_right", "right_to_left"})
FIRST_POSSESSION_FLAGS = frozenset({True, False})


ROLE_GROUPS = {
    "centre back": ("CB", "LCB", "RCB"),
    "full back": ("LB", "RB", "LWB", "RWB"),
    "defensive midfield": ("DM", "LDM", "RDM"),
    "central or attacking midfield": ("CM", "LCM", "RCM", "AM", "LAM", "RAM"),
    "winger": ("LW", "RW", "LM", "RM"),
    "forward": ("CF", "LF", "RF", "ST"),
}
DANGER_HORIZON_SECONDS = 15.0


class UnexpectedEventValueError(ValueError):
    pass


@dataclass(frozen=True)
class PossessionTimeline:
    possessions: pd.DataFrame


@dataclass(frozen=True)
class Danger:
    frame: int
    kind: str


@dataclass(frozen=True)
class MatchSession:
    metadata: dict
    tracking: MatchTracking
    timeline: PossessionTimeline
    losses: list[PossessionLoss]
    attack_signs: dict[tuple[int, int], float]


def discover_match_directories(data_directory: Path) -> list[Path]:
    matches_directory = data_directory / "matches"
    candidate_directories = sorted(path for path in matches_directory.iterdir() if path.is_dir())
    return [path for path in candidate_directories if (path / f"{path.name}_match.json").exists()]


def read_match_metadata(match_directory: Path) -> dict:
    metadata_path = match_directory / f"{match_directory.name}_match.json"
    with metadata_path.open() as metadata_file:
        return json.load(metadata_file)


def read_dynamic_events(match_directory: Path) -> pd.DataFrame:
    events_path = match_directory / f"{match_directory.name}_dynamic_events.csv"
    return pd.read_csv(events_path, low_memory=False)


def stream_tracking_frames(match_directory: Path) -> Iterator[dict]:
    tracking_path = match_directory / f"{match_directory.name}_tracking_extrapolated.jsonl"
    with tracking_path.open() as tracking_file:
        for line in tracking_file:
            frame = json.loads(line)
            if frame["period"] is not None:
                yield frame


def match_frame_span(metadata: dict) -> tuple[int, int]:
    periods = metadata["match_periods"]
    first_frame = min(period["start_frame"] for period in periods)
    last_frame = max(period["end_frame"] for period in periods)
    return first_frame, last_frame


def frame_rate_from_metadata(metadata: dict) -> float:
    periods = metadata["match_periods"]
    total_frames = sum(period["duration_frames"] for period in periods)
    total_seconds = sum(period["duration_minutes"] * 60 for period in periods)
    rounded_rate = round(total_frames / total_seconds)
    return float(rounded_rate)


def player_columns(metadata: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    players = metadata["players"]
    player_ids = np.array([player["id"] for player in players])
    team_ids = np.array([player["team_id"] for player in players])
    goalkeeper_mask = np.array([player["player_role"]["acronym"] == "GK" for player in players])
    return player_ids, team_ids, goalkeeper_mask


def fill_frame(arrays: dict[str, np.ndarray], row: int, frame: dict, column_of: dict[int, int]) -> None:
    arrays["periods"][row] = frame["period"]
    ball = frame["ball_data"]
    arrays["ball_x"][row] = np.nan if ball["x"] is None else ball["x"]
    arrays["ball_y"][row] = np.nan if ball["y"] is None else ball["y"]
    for player in frame["player_data"]:
        column = column_of.get(player["player_id"])
        if column is None:
            continue
        arrays["player_x"][row, column] = player["x"]
        arrays["player_y"][row, column] = player["y"]
        arrays["player_detected"][row, column] = bool(player["is_detected"])


def load_match_tracking(match_directory: Path, metadata: dict) -> MatchTracking:
    player_ids, team_ids, goalkeeper_mask = player_columns(metadata)
    column_of = {int(player_id): column for column, player_id in enumerate(player_ids)}
    first_frame, last_frame = match_frame_span(metadata)
    frame_count = last_frame - first_frame + 1
    arrays = blank_tracking_arrays(first_frame, frame_count, len(player_ids))
    for frame in stream_tracking_frames(match_directory):
        row = frame["frame"] - first_frame
        if 0 <= row < frame_count:
            fill_frame(arrays, row, frame, column_of)
    return MatchTracking(
        match_id=match_directory.name,
        frame_rate=frame_rate_from_metadata(metadata),
        player_ids=player_ids,
        player_team_ids=team_ids,
        goalkeeper_mask=goalkeeper_mask,
        **arrays,
    )


def check_column_values(possessions: pd.DataFrame, column: str, allowed_values: frozenset) -> None:
    unexpected = possessions.loc[~possessions[column].isin(allowed_values), column]
    if unexpected.empty:
        return
    first_value = unexpected.iloc[0]
    message = f"Unexpected {column} value {first_value!r} in {len(unexpected)} possessions."
    raise UnexpectedEventValueError(message)


def possession_timeline(events: pd.DataFrame) -> PossessionTimeline:
    is_possession = events["event_type"] == "player_possession"
    possessions = events.loc[is_possession]
    check_column_values(possessions, "attacking_side", ATTACKING_SIDES)
    check_column_values(possessions, "first_player_possession_in_team_possession", FIRST_POSSESSION_FLAGS)
    sorted_possessions = possessions.sort_values("frame_start")
    return PossessionTimeline(sorted_possessions.reset_index(drop=True))


def attack_signs(timeline: PossessionTimeline) -> dict[tuple[int, int], float]:
    possessions = timeline.possessions
    grouped_sides = possessions.groupby(["period", "team_id"])["attacking_side"]
    dominant_sides = grouped_sides.agg(lambda sides: sides.mode().iloc[0]).reset_index()
    return {
        (int(row["period"]), int(row["team_id"])): 1.0 if row["attacking_side"] == "left_to_right" else -1.0
        for _, row in dominant_sides.iterrows()
    }


def is_regain(possession: pd.Series, previous_possession: pd.Series) -> bool:
    regain_start = possession["start_type"] in REGAIN_START_TYPES
    first_in_team_possession = bool(possession["first_player_possession_in_team_possession"])
    team_changed = possession["team_id"] != previous_possession["team_id"]
    same_period = possession["period"] == previous_possession["period"]
    return regain_start and first_in_team_possession and team_changed and same_period


def next_possession_frame(possessions: pd.DataFrame, after_frame: int, team_id: int) -> int | None:
    is_later = possessions["frame_start"] > after_frame
    is_team = possessions["team_id"] == team_id
    later_frames = possessions.loc[is_later & is_team, "frame_start"]
    if later_frames.empty:
        return None
    return int(later_frames.min()) - 1


def regain_row_numbers(possessions: pd.DataFrame) -> list[int]:
    row_numbers = []
    for row_number in range(1, len(possessions)):
        possession = possessions.iloc[row_number]
        if is_regain(possession, possessions.iloc[row_number - 1]):
            row_numbers.append(row_number)
    return row_numbers


def find_possession_losses(timeline: PossessionTimeline) -> list[PossessionLoss]:
    possessions = timeline.possessions
    team_ids = possessions["team_id"].to_numpy()
    losses = []
    for row_number in regain_row_numbers(possessions):
        possession = possessions.iloc[row_number]
        losing_team_id = int(team_ids[row_number - 1])
        loss_frame = int(possession["frame_start"])
        window_end_frame = next_possession_frame(possessions, loss_frame, losing_team_id)
        loss = PossessionLoss(loss_frame, int(possession["period"]), losing_team_id, window_end_frame)
        losses.append(loss)
    return losses


def possession_loss_moments(timeline: PossessionTimeline) -> pd.DataFrame:
    possessions = timeline.possessions
    regain_rows = possessions.iloc[regain_row_numbers(possessions)]
    moment_columns = ["frame_start", "minute_start", "second_start", "team_shortname", "lead_to_shot"]
    moments = regain_rows[moment_columns]
    return moments.rename(columns={"frame_start": "loss_frame", "team_shortname": "regaining_team"})


def player_short_names(session: MatchSession) -> dict[int, str]:
    metadata = session.metadata
    return {int(player["id"]): player["short_name"] for player in metadata["players"]}


def team_short_names(session: MatchSession) -> dict[int, str]:
    metadata = session.metadata
    teams = (metadata["home_team"], metadata["away_team"])
    return {int(team["id"]): team["short_name"] for team in teams}


def pitch_half_dimensions(session: MatchSession) -> tuple[float, float]:
    metadata = session.metadata
    half_length = metadata["pitch_length"] / 2
    half_width = metadata["pitch_width"] / 2
    return half_length, half_width


def role_group(acronym: str) -> str | None:
    for group_name, acronyms in ROLE_GROUPS.items():
        if acronym in acronyms:
            return group_name
    return None


def player_role_groups(session: MatchSession) -> dict[int, str | None]:
    metadata = session.metadata
    return {int(player["id"]): role_group(player["player_role"]["acronym"]) for player in metadata["players"]}


def losing_team_regain_frame(possessions: pd.DataFrame, loss: PossessionLoss) -> int | None:
    same_period = possessions["period"] == loss.period
    is_losing_team = possessions["team_id"] == loss.losing_team_id
    later = possessions["frame_start"] > loss.frame_number
    losing_team_later = possessions.loc[same_period & is_losing_team & later, "frame_start"]
    if losing_team_later.empty:
        return None
    return int(losing_team_later.min())


def starts_before(possessions: pd.DataFrame, frame: int | None) -> pd.Series:
    if frame is None:
        return pd.Series(True, index=possessions.index)
    return possessions["frame_start"] < frame


def shot_or_box_possessions(candidates: pd.DataFrame) -> pd.DataFrame:
    is_shot = candidates["end_type"] == "shot"
    in_box = candidates["penalty_area_end"].eq(True)
    return candidates.loc[is_shot | in_box]


def danger_possessions(timeline: PossessionTimeline, loss: PossessionLoss, frame_rate: float) -> pd.DataFrame:
    possessions = timeline.possessions
    same_period = possessions["period"] == loss.period
    after_loss = possessions["frame_start"] >= loss.frame_number
    is_losing_team = possessions["team_id"] == loss.losing_team_id
    regain_back_frame = losing_team_regain_frame(possessions, loss)
    horizon_frame = loss.frame_number + DANGER_HORIZON_SECONDS * frame_rate
    in_play = same_period & after_loss & ~is_losing_team
    in_time = (possessions["frame_start"] <= horizon_frame) & starts_before(possessions, regain_back_frame)
    candidates = possessions.loc[in_play & in_time]
    return shot_or_box_possessions(candidates)


def first_danger(timeline: PossessionTimeline, loss: PossessionLoss, frame_rate: float) -> Danger | None:
    dangerous = danger_possessions(timeline, loss, frame_rate)
    if dangerous.empty:
        return None
    first_possession = dangerous.loc[dangerous["frame_end"].idxmin()]
    kind = "shot" if first_possession["end_type"] == "shot" else "box entry"
    return Danger(frame=int(first_possession["frame_end"]), kind=kind)


def possession_shares(timeline: PossessionTimeline) -> dict[int, float]:
    possessions = timeline.possessions
    shares = possessions["team_id"].value_counts(normalize=True)
    return {int(team_id): float(share) for team_id, share in shares.items()}


def block_depth_at_loss(timeline: PossessionTimeline, loss: PossessionLoss) -> float:
    possessions = timeline.possessions
    starts_at_loss = possessions["frame_start"] == loss.frame_number
    is_regaining_team = possessions["team_id"] != loss.losing_team_id
    rows = possessions.loc[starts_at_loss & is_regaining_team, "last_defensive_line_x_start"]
    if rows.empty:
        return float("nan")
    return float(rows.iloc[0])


def open_match_session(match_directory: Path) -> MatchSession:
    metadata = read_match_metadata(match_directory)
    tracking = load_match_tracking(match_directory, metadata)
    events = read_dynamic_events(match_directory)
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    signs = attack_signs(timeline)
    return MatchSession(metadata, tracking, timeline, losses, signs)


def event_flag_series(events: pd.DataFrame, column: str) -> pd.Series:
    filled = events[column].fillna(False)
    return filled.astype(bool)


def targeted_pass_frames(events: pd.DataFrame) -> dict[str, int]:
    is_option = events["event_type"] == "passing_option"
    is_targeted = event_flag_series(events, "targeted")
    options = events.loc[is_option & is_targeted]
    linked = options.dropna(subset=["associated_off_ball_run_event_id", "frame_end"])
    first_links = linked.drop_duplicates("associated_off_ball_run_event_id")
    run_ids = first_links["associated_off_ball_run_event_id"].astype(str)
    end_frames = first_links["frame_end"].astype(int)
    return dict(zip(run_ids, end_frames, strict=True))


def off_ball_run_from_row(row: pd.Series, pass_frames: dict[str, int]) -> OffBallRun:
    run_id = str(row["event_id"])
    frame_start = int(row["frame_start"])
    frame_end = int(row["frame_end"])
    targeted = False if pd.isna(row["targeted"]) else bool(row["targeted"])
    received = False if pd.isna(row["received"]) else bool(row["received"])
    subtype = "" if pd.isna(row["event_subtype"]) else str(row["event_subtype"])
    linked_frame = pass_frames.get(run_id)
    raw_critical = linked_frame if (targeted and linked_frame is not None) else frame_end
    critical_frame = max(raw_critical, frame_start + 1)
    period = int(row["period"])
    runner_id = int(row["player_id"])
    attacking_team_id = int(row["team_id"])
    return OffBallRun(
        run_id=run_id,
        period=period,
        frame_start=frame_start,
        critical_frame=critical_frame,
        runner_id=runner_id,
        attacking_team_id=attacking_team_id,
        subtype=subtype,
        targeted=targeted,
        received=received,
    )


def find_off_ball_runs(events: pd.DataFrame) -> list[OffBallRun]:
    is_run = events["event_type"] == "off_ball_run"
    runs_table = events.loc[is_run]
    if runs_table.empty:
        return []
    pass_frames = targeted_pass_frames(events)
    return [off_ball_run_from_row(row, pass_frames) for _, row in runs_table.iterrows()]


def load_match_off_ball_runs(match_directory: Path) -> list[OffBallRun]:
    events = read_dynamic_events(match_directory)
    return find_off_ball_runs(events)
