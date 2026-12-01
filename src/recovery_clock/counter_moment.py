from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from recovery_clock.attack_direction import AttackDirection, loss_attack_direction
from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings
from recovery_clock.record_measures import (
    could_be_back_by,
    could_be_back_count,
    seen_at_both,
    was_back_by,
    was_back_count,
)
from recovery_clock.recovery import LossOutcome, match_loss_outcomes
from recovery_clock.skillcorner_adapter import (
    MatchSession,
    first_danger,
    open_match_session,
    pitch_half_dimensions,
    player_short_names,
    possession_loss_moments,
    team_short_names,
)

DANGER_VERBS = {"shot": "shoot", "box entry": "reach the box"}
MINIMUM_CALM_WINDOW_SECONDS = 6.0
MINIMUM_TOO_FAST_DISTANCE_METRES = 35.0


@dataclass(frozen=True)
class CounterCandidate:
    session: MatchSession
    loss: PossessionLoss
    records: pd.DataFrame
    window: tuple[int, int]
    attack_direction: AttackDirection
    danger_seconds: float
    danger_kind: str
    could_have_stopped: int


@dataclass(frozen=True)
class CounterMoment:
    tracking: MatchTracking
    loss: PossessionLoss
    window: tuple[int, int]
    records: pd.DataFrame
    defender_columns: np.ndarray
    listing_order: np.ndarray
    attack_direction: AttackDirection
    danger_seconds: float
    danger_kind: str
    title_lines: list[str]
    could_have_stopped: int
    player_names: dict[int, str]
    pitch_half_dimensions: tuple[float, float]


def could_have_stopped_count(records: pd.DataFrame, danger_seconds: float) -> int:
    could_be_back = could_be_back_by(records, danger_seconds)
    was_back = was_back_by(records, danger_seconds)
    return int((could_be_back & ~was_back & seen_at_both(records)).sum())


def candidate_for_loss(session: MatchSession, outcome: LossOutcome) -> CounterCandidate | None:
    match = session.tracking
    loss = outcome.loss
    window = outcome.window_frame_range
    danger = first_danger(session.timeline, loss, match.frame_rate)
    attack_direction = loss_attack_direction(session.attack_signs, loss)
    if window is None or danger is None or attack_direction is None or not outcome.records:
        return None
    window_end_frame = loss.frame_number + window[1] - window[0]
    if danger.frame > window_end_frame:
        return None
    loss_records = pd.DataFrame(outcome.records)
    danger_seconds = (danger.frame - loss.frame_number) / match.frame_rate
    stopped = could_have_stopped_count(loss_records, danger_seconds)
    return CounterCandidate(
        session=session,
        loss=loss,
        records=loss_records,
        window=window,
        attack_direction=attack_direction,
        danger_seconds=danger_seconds,
        danger_kind=danger.kind,
        could_have_stopped=stopped,
    )


def calm_candidate_for_loss(session: MatchSession, outcome: LossOutcome) -> CounterCandidate | None:
    match = session.tracking
    loss = outcome.loss
    window = outcome.window_frame_range
    danger = first_danger(session.timeline, loss, match.frame_rate)
    attack_direction = loss_attack_direction(session.attack_signs, loss)
    if window is None or danger is not None or attack_direction is None or not outcome.records:
        return None
    window_seconds = (window[1] - window[0]) / match.frame_rate
    if window_seconds < MINIMUM_CALM_WINDOW_SECONDS:
        return None
    loss_records = pd.DataFrame(outcome.records)
    stopped = could_have_stopped_count(loss_records, window_seconds)
    return CounterCandidate(
        session=session,
        loss=loss,
        records=loss_records,
        window=window,
        attack_direction=attack_direction,
        danger_seconds=window_seconds,
        danger_kind="",
        could_have_stopped=stopped,
    )


def match_candidates(match_directory: Path, settings: RecoverySettings) -> list[CounterCandidate]:
    session = open_match_session(match_directory)
    outcomes = match_loss_outcomes(session.tracking, session.losses, session.attack_signs, settings)
    candidates = [candidate_for_loss(session, outcome) for outcome in outcomes]
    return [candidate for candidate in candidates if candidate is not None]


def match_calm_candidates(match_directory: Path, settings: RecoverySettings) -> list[CounterCandidate]:
    session = open_match_session(match_directory)
    outcomes = match_loss_outcomes(session.tracking, session.losses, session.attack_signs, settings)
    candidates = [calm_candidate_for_loss(session, outcome) for outcome in outcomes]
    return [candidate for candidate in candidates if candidate is not None]


def moment_outcome_text(candidate: CounterCandidate, regaining_team: str) -> str:
    if not candidate.danger_kind:
        return f"{regaining_team} get no shot or box entry in the next {candidate.danger_seconds:.1f} s."
    danger_verb = DANGER_VERBS[candidate.danger_kind]
    return f"{regaining_team} {danger_verb} {candidate.danger_seconds:.1f} s later."


def moment_title_lines(candidate: CounterCandidate) -> list[str]:
    session = candidate.session
    moments = possession_loss_moments(session.timeline).set_index("loss_frame")
    moment = moments.loc[candidate.loss.frame_number]
    clock_text = f"{int(moment['minute_start'])}:{int(moment['second_start']):02d}"
    regaining_team = str(moment["regaining_team"])
    outcome_text = moment_outcome_text(candidate, regaining_team)
    losing_team = team_short_names(session)[candidate.loss.losing_team_id]
    records = candidate.records
    possible_count = could_be_back_count(records, candidate.danger_seconds)
    actual_count = was_back_count(records, candidate.danger_seconds)
    guessed_count = int((~seen_at_both(records)).sum())
    headline = (
        f"Match {session.tracking.match_id}. {losing_team} lose the ball at {clock_text}; {outcome_text}"
    )
    count_line = (
        f"{possible_count} of the {len(records)} {losing_team} players caught upfield could have been back "
        f"goal-side of the ball by then ({guessed_count} off camera). {actual_count} got there."
    )
    return [headline, count_line]


def defender_columns(tracking: MatchTracking, records: pd.DataFrame) -> np.ndarray:
    column_of = {int(player_id): column for column, player_id in enumerate(tracking.player_ids)}
    columns = [column_of[int(player_id)] for player_id in records["player_id"]]
    return np.array(columns)


def listing_order(records: pd.DataFrame) -> np.ndarray:
    positions = records.reset_index(drop=True)
    listed = positions.sort_values("envelope_time", na_position="last")
    return listed.index.to_numpy()


def counter_moment(candidate: CounterCandidate) -> CounterMoment:
    session = candidate.session
    records = candidate.records
    columns = defender_columns(session.tracking, records)
    order = listing_order(records)
    title_lines = moment_title_lines(candidate)
    player_names = player_short_names(session)
    half_dimensions = pitch_half_dimensions(session)
    return CounterMoment(
        tracking=session.tracking,
        loss=candidate.loss,
        window=candidate.window,
        records=records,
        defender_columns=columns,
        listing_order=order,
        attack_direction=candidate.attack_direction,
        danger_seconds=candidate.danger_seconds,
        danger_kind=candidate.danger_kind,
        title_lines=title_lines,
        could_have_stopped=candidate.could_have_stopped,
        player_names=player_names,
        pitch_half_dimensions=half_dimensions,
    )


def all_candidates(match_directories: list[Path], settings: RecoverySettings) -> list[CounterCandidate]:
    candidates = [candidate for path in match_directories for candidate in match_candidates(path, settings)]
    if not candidates:
        raise SystemExit("No loss in this data is followed by a shot or box entry inside the window.")
    return candidates


def best_counter(match_directories: list[Path], settings: RecoverySettings) -> CounterMoment:
    candidates = all_candidates(match_directories, settings)
    best_candidate = max(candidates, key=lambda candidate: candidate.could_have_stopped)
    return counter_moment(best_candidate)


def seen_back_count(candidate: CounterCandidate) -> int:
    records = candidate.records
    was_back = was_back_by(records, candidate.danger_seconds)
    seen = seen_at_both(records)
    return int((was_back & seen).sum())


def seen_upfield_count(candidate: CounterCandidate) -> int:
    seen = seen_at_both(candidate.records)
    return int(seen.sum())


def recovery_rank(candidate: CounterCandidate) -> tuple[int, int]:
    back_count = seen_back_count(candidate)
    upfield_count = seen_upfield_count(candidate)
    return back_count, upfield_count


def best_recovery(match_directories: list[Path], settings: RecoverySettings) -> CounterMoment:
    candidates = [
        candidate for path in match_directories for candidate in match_calm_candidates(path, settings)
    ]
    nobody_missed = [candidate for candidate in candidates if candidate.could_have_stopped == 0]
    if not nobody_missed:
        raise SystemExit("Every calm loss here has a seen defender who could have been back and was not.")
    best_candidate = max(nobody_missed, key=recovery_rank)
    return counter_moment(best_candidate)


def ball_distance_to_goal_line(candidate: CounterCandidate) -> float:
    half_length, _ = pitch_half_dimensions(candidate.session)
    raw_ball_x = float(candidate.session.tracking.ball_x[candidate.window[0]])
    ball_goalward = candidate.attack_direction.goalward(raw_ball_x)
    return float(half_length - ball_goalward)


def is_too_fast(candidate: CounterCandidate) -> bool:
    distance_to_goal = ball_distance_to_goal_line(candidate)
    could_count = could_be_back_count(candidate.records, candidate.danger_seconds)
    return distance_to_goal >= MINIMUM_TOO_FAST_DISTANCE_METRES and could_count == 0


def too_fast_rank(candidate: CounterCandidate) -> tuple[int, int]:
    upfield_count = seen_upfield_count(candidate)
    return upfield_count, len(candidate.records)


def best_too_fast(match_directories: list[Path], settings: RecoverySettings) -> CounterMoment:
    candidates = all_candidates(match_directories, settings)
    too_fast = [candidate for candidate in candidates if is_too_fast(candidate)]
    if not too_fast:
        raise SystemExit("No counter here reaches danger before any upfield defender could be back.")
    best_candidate = max(too_fast, key=too_fast_rank)
    return counter_moment(best_candidate)


MOMENT_PICKERS = {
    "time-given-away": best_counter,
    "got-back": best_recovery,
    "too-fast": best_too_fast,
}
