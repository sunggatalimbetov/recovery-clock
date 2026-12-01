from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from recovery_clock.evaluation import seen_at_both
from recovery_clock.match_model import PossessionLoss, RecoverySettings
from recovery_clock.recovery import match_recovery_records, window_frame_range
from recovery_clock.skillcorner_adapter import (
    MatchSession,
    first_danger,
    open_match_session,
    possession_loss_moments,
    team_short_names,
)

DANGER_VERBS = {"shot": "shoot", "box entry": "reach the box"}


@dataclass(frozen=True)
class CounterCandidate:
    session: MatchSession
    loss: PossessionLoss
    records: pd.DataFrame
    window: tuple[int, int]
    danger_seconds: float
    danger_kind: str
    could_have_stopped: int


def could_have_stopped_count(records: pd.DataFrame, danger_seconds: float) -> int:
    could_be_back = records["envelope_time"] <= danger_seconds
    was_back = records["actual_time"] <= danger_seconds
    return int((could_be_back & ~was_back & seen_at_both(records)).sum())


def candidate_for_loss(
    session: MatchSession, records: pd.DataFrame, loss: PossessionLoss, settings: RecoverySettings
) -> CounterCandidate | None:
    match = session.tracking
    window = window_frame_range(match, loss, settings)
    danger = first_danger(session.timeline, loss, match.frame_rate)
    if window is None or danger is None or records.empty:
        return None
    window_end_frame = loss.frame_number + window[1] - window[0]
    loss_records = records.loc[records["loss_frame"] == loss.frame_number]
    if danger.frame > window_end_frame or loss_records.empty:
        return None
    danger_seconds = (danger.frame - loss.frame_number) / match.frame_rate
    stopped = could_have_stopped_count(loss_records, danger_seconds)
    return CounterCandidate(
        session=session,
        loss=loss,
        records=loss_records,
        window=window,
        danger_seconds=danger_seconds,
        danger_kind=danger.kind,
        could_have_stopped=stopped,
    )


def match_candidates(match_directory: Path, settings: RecoverySettings) -> list[CounterCandidate]:
    session = open_match_session(match_directory)
    records = match_recovery_records(session.tracking, session.losses, session.attack_signs, settings)
    candidates = [candidate_for_loss(session, records, loss, settings) for loss in session.losses]
    return [candidate for candidate in candidates if candidate is not None]


def moment_title(candidate: CounterCandidate) -> str:
    session = candidate.session
    moments = possession_loss_moments(session.timeline).set_index("loss_frame")
    moment = moments.loc[candidate.loss.frame_number]
    clock_text = f"{int(moment['minute_start'])}:{int(moment['second_start']):02d}"
    danger_verb = DANGER_VERBS[candidate.danger_kind]
    losing_team = team_short_names(session)[candidate.loss.losing_team_id]
    records = candidate.records
    possible_count = int((records["envelope_time"] <= candidate.danger_seconds).sum())
    actual_count = int((records["actual_time"] <= candidate.danger_seconds).sum())
    guessed_count = int((~seen_at_both(records)).sum())
    return (
        f"Match {session.tracking.match_id}. {losing_team} lose the ball at {clock_text}; "
        f"{moment['regaining_team']} {danger_verb} {candidate.danger_seconds:.1f} s later.\n"
        f"{possible_count} of the {len(records)} {losing_team} players caught upfield could have been back "
        f"goal-side of the ball by then ({guessed_count} off camera). {actual_count} got there."
    )


def best_counter(match_directories: list[Path], settings: RecoverySettings) -> CounterCandidate:
    candidates = [candidate for path in match_directories for candidate in match_candidates(path, settings)]
    if not candidates:
        raise SystemExit("No loss in this data is followed by a shot or box entry inside the window.")
    return max(candidates, key=lambda candidate: candidate.could_have_stopped)
