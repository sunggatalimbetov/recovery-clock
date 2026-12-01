from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from recovery_clock.evaluation import seen_at_both
from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings
from recovery_clock.recovery import match_recovery_records, window_frame_range
from recovery_clock.skillcorner_adapter import (
    attack_signs,
    find_possession_losses,
    first_danger_frame,
    load_match_tracking,
    possession_loss_moments,
    read_dynamic_events,
    team_short_names,
)


@dataclass(frozen=True)
class CounterCandidate:
    match_directory: Path
    match: MatchTracking
    events: pd.DataFrame
    signs: dict[tuple[int, int], float]
    loss: PossessionLoss
    records: pd.DataFrame
    window: tuple[int, int]
    danger_seconds: float
    could_have_stopped: int


def could_have_stopped_count(records: pd.DataFrame, danger_seconds: float) -> int:
    could_be_back = records["envelope_time"] <= danger_seconds
    was_back = records["actual_time"] <= danger_seconds
    return int((could_be_back & ~was_back & seen_at_both(records)).sum())


def match_candidates(match_directory: Path, settings: RecoverySettings) -> list[CounterCandidate]:
    match = load_match_tracking(match_directory)
    events = read_dynamic_events(match_directory)
    losses = find_possession_losses(events)
    signs = attack_signs(events)
    records = match_recovery_records(match, losses, signs, settings)
    candidates = []
    for loss in losses:
        window = window_frame_range(match, loss, settings)
        danger_frame = first_danger_frame(events, loss, match.frame_rate)
        if window is None or danger_frame is None or records.empty:
            continue
        window_end_frame = loss.frame_number + window[1] - window[0]
        loss_records = records.loc[records["loss_frame"] == loss.frame_number]
        if danger_frame > window_end_frame or loss_records.empty:
            continue
        danger_seconds = (danger_frame - loss.frame_number) / match.frame_rate
        stopped = could_have_stopped_count(loss_records, danger_seconds)
        candidate = CounterCandidate(
            match_directory=match_directory,
            match=match,
            events=events,
            signs=signs,
            loss=loss,
            records=loss_records,
            window=window,
            danger_seconds=danger_seconds,
            could_have_stopped=stopped,
        )
        candidates.append(candidate)
    return candidates


def moment_title(candidate: CounterCandidate, danger_kind: str) -> str:
    moments = possession_loss_moments(candidate.events).set_index("loss_frame")
    moment = moments.loc[candidate.loss.frame_number]
    clock_text = f"{int(moment['minute_start'])}:{int(moment['second_start']):02d}"
    losing_team = team_short_names(candidate.match_directory)[candidate.loss.losing_team_id]
    records = candidate.records
    possible_count = int((records["envelope_time"] <= candidate.danger_seconds).sum())
    actual_count = int((records["actual_time"] <= candidate.danger_seconds).sum())
    guessed_count = int((~seen_at_both(records)).sum())
    return (
        f"Match {candidate.match.match_id}. {losing_team} lose the ball at {clock_text}; "
        f"{moment['regaining_team']} {danger_kind} {candidate.danger_seconds:.1f} s later.\n"
        f"{possible_count} of the {len(records)} {losing_team} players caught upfield could have been back "
        f"goal-side of the ball by then ({guessed_count} off camera). {actual_count} got there."
    )


def best_counter(match_directories: list[Path], settings: RecoverySettings) -> CounterCandidate:
    candidates = [candidate for path in match_directories for candidate in match_candidates(path, settings)]
    if not candidates:
        raise SystemExit("No loss in this data is followed by a shot or box entry inside the window.")
    return max(candidates, key=lambda candidate: candidate.could_have_stopped)
