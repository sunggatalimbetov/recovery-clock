import sys
from pathlib import Path

import numpy as np
import pandas as pd
from kloppy import skillcorner

from recovery_clock.kloppy_adapter import attack_signs_from_goalkeepers, match_tracking_from_kloppy
from recovery_clock.match_model import MatchTracking, RecoverySettings
from recovery_clock.recovery import match_recovery_records
from recovery_clock.skillcorner_adapter import (
    attack_signs,
    find_possession_losses,
    load_match_tracking,
    possession_timeline,
    read_dynamic_events,
)

POSITION_TOLERANCE_METRES = 1e-3
TIME_TOLERANCE_SECONDS = 1e-9
COMPARED_TIMES = ["actual_time", "envelope_time", "constant_speed_time", "time_to_intercept_time"]


def kloppy_tracking(match_directory: Path) -> MatchTracking:
    match_id = match_directory.name
    dataset = skillcorner.load(
        meta_data=str(match_directory / f"{match_id}_match.json"),
        raw_data=str(match_directory / f"{match_id}_tracking_extrapolated.jsonl"),
    )
    return match_tracking_from_kloppy(dataset, match_id)


def common_rows(first: MatchTracking, second: MatchTracking) -> tuple[np.ndarray, np.ndarray]:
    shared_frames = np.intersect1d(first.frame_numbers, second.frame_numbers)
    first_rows = shared_frames - first.frame_numbers[0]
    second_rows = shared_frames - second.frame_numbers[0]
    return first_rows, second_rows


def positions_close(first: np.ndarray, second: np.ndarray) -> bool:
    return bool(np.allclose(first, second, atol=POSITION_TOLERANCE_METRES, equal_nan=True))


def player_problem(
    skillcorner_tracking: MatchTracking,
    kloppy_match: MatchTracking,
    rows: tuple[np.ndarray, np.ndarray],
    columns: tuple[int, int],
) -> str | None:
    first_rows, second_rows = rows
    skillcorner_column, kloppy_column = columns
    x_close = positions_close(
        skillcorner_tracking.player_x[first_rows, skillcorner_column],
        kloppy_match.player_x[second_rows, kloppy_column],
    )
    y_close = positions_close(
        skillcorner_tracking.player_y[first_rows, skillcorner_column],
        kloppy_match.player_y[second_rows, kloppy_column],
    )
    if x_close and y_close:
        return None
    player_id = skillcorner_tracking.player_ids[skillcorner_column]
    return f"player {player_id} position differs"


def position_problems(skillcorner_tracking: MatchTracking, kloppy_match: MatchTracking) -> list[str]:
    rows = common_rows(skillcorner_tracking, kloppy_match)
    first_rows, second_rows = rows
    kloppy_column_of = {int(player_id): column for column, player_id in enumerate(kloppy_match.player_ids)}
    problems = []
    skillcorner_ball_x = skillcorner_tracking.ball_x[first_rows]
    kloppy_ball_x = kloppy_match.ball_x[second_rows]
    if not positions_close(skillcorner_ball_x, kloppy_ball_x):
        problems.append("ball x differs")
    for column, player_id in enumerate(skillcorner_tracking.player_ids):
        kloppy_column = kloppy_column_of.get(int(player_id))
        if kloppy_column is None:
            problems.append(f"player {player_id} missing in kloppy")
            continue
        problem = player_problem(skillcorner_tracking, kloppy_match, rows, (column, kloppy_column))
        if problem is not None:
            problems.append(problem)
    return problems


def record_problems(skillcorner_records: pd.DataFrame, kloppy_records: pd.DataFrame) -> list[str]:
    keys = ["loss_frame", "player_id"]
    suffixes = ("_skillcorner", "_kloppy")
    merged = skillcorner_records.merge(kloppy_records, on=keys, how="outer", suffixes=suffixes)
    problems = []
    if len(merged) != len(skillcorner_records) or len(merged) != len(kloppy_records):
        problems.append(f"record counts {len(skillcorner_records)} vs {len(kloppy_records)}")
    for column in COMPARED_TIMES:
        first = merged[f"{column}_skillcorner"].to_numpy(dtype=float)
        second = merged[f"{column}_kloppy"].to_numpy(dtype=float)
        if not np.allclose(first, second, atol=TIME_TOLERANCE_SECONDS, equal_nan=True):
            problems.append(f"{column} differs")
    return problems


def parity_problems(match_directory: Path) -> tuple[list[str], str]:
    settings = RecoverySettings()
    events = read_dynamic_events(match_directory)
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    skillcorner_tracking = load_match_tracking(match_directory)
    kloppy_match = kloppy_tracking(match_directory)
    event_signs = attack_signs(timeline)
    goalkeeper_signs = attack_signs_from_goalkeepers(kloppy_match)
    problems = position_problems(skillcorner_tracking, kloppy_match)
    if goalkeeper_signs != event_signs:
        problems.append(f"attack sides differ: {goalkeeper_signs} vs {event_signs}")
    skillcorner_records = match_recovery_records(skillcorner_tracking, losses, event_signs, settings)
    kloppy_records = match_recovery_records(kloppy_match, losses, goalkeeper_signs, settings)
    problems.extend(record_problems(skillcorner_records, kloppy_records))
    summary = f"{len(skillcorner_records)} records, {len(losses)} losses"
    return problems, summary


def main() -> int:
    match_directory = Path(sys.argv[1])
    problems, summary = parity_problems(match_directory)
    for problem in problems:
        print(problem)
    print("kloppy parity failed" if problems else f"kloppy parity ok: {summary}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
