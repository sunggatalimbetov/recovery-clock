from dataclasses import dataclass

import numpy as np
import pandas as pd

from recovery_clock.attack_direction import AttackDirection, loss_attack_direction
from recovery_clock.envelope import (
    constant_speed_distance,
    first_goal_side_time,
    first_time_reaching,
    reachable_goalward_distance,
    required_goalward_distance,
    time_to_intercept_distance,
)
from recovery_clock.kinematics import (
    backward_velocity,
    interpolate_gaps,
    seconds_to_frames,
    smooth_positions,
    trailing_smooth_positions,
)
from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings, TransitionWindow

NO_ATTACK_DIRECTION = "no attack direction"
WINDOW_TOO_SHORT = "window too short"
BALL_MISSING_FOR_THE_WHOLE_WINDOW = "ball missing for the whole window"


@dataclass(frozen=True)
class LossOutcome:
    loss: PossessionLoss
    window_frame_range: tuple[int, int] | None
    records: list[dict]
    drop_reason: str | None


@dataclass(frozen=True)
class SmoothedTracking:
    match: MatchTracking
    smoothed_x: np.ndarray
    velocity_x: np.ndarray


def smooth_match(match: MatchTracking, settings: RecoverySettings) -> SmoothedTracking:
    smoothed_x = smooth_positions(match.player_x, match.frame_rate, settings.smoothing_seconds)
    past_smoothed_x = trailing_smooth_positions(match.player_x, match.frame_rate, settings.smoothing_seconds)
    velocity_x = backward_velocity(past_smoothed_x, match.frame_rate, settings.velocity_lag_seconds)
    return SmoothedTracking(match=match, smoothed_x=smoothed_x, velocity_x=velocity_x)


def window_frame_range(
    match: MatchTracking,
    loss: PossessionLoss,
    settings: RecoverySettings,
) -> tuple[int, int] | None:
    first_frame = int(match.frame_numbers[0])
    start_index = loss.frame_number - first_frame
    horizon_frames = seconds_to_frames(settings.horizon_seconds, match.frame_rate)
    last_index = len(match.frame_numbers) - 1
    window_end_frame = loss.window_end_frame
    possession_end_index = last_index if window_end_frame is None else window_end_frame - first_frame
    end_index = min(start_index + horizon_frames, possession_end_index, last_index)
    minimum_frames = seconds_to_frames(settings.minimum_window_seconds, match.frame_rate)
    if start_index < 0 or end_index - start_index < minimum_frames:
        return None
    return start_index, end_index


def losing_team_outfield_columns(match: MatchTracking, losing_team_id: int) -> np.ndarray:
    is_losing_team = match.player_team_ids == losing_team_id
    is_outfield = ~match.goalkeeper_mask
    return np.flatnonzero(is_losing_team & is_outfield)


def window_from_frames(
    tracking: SmoothedTracking,
    loss: PossessionLoss,
    attack_direction: AttackDirection,
    frame_range: tuple[int, int],
    raw_ball_goalward: np.ndarray,
) -> TransitionWindow:
    match = tracking.match
    start_index, end_index = frame_range
    window_slice = slice(start_index, end_index + 1)
    columns = losing_team_outfield_columns(match, loss.losing_team_id)
    defender_x = tracking.smoothed_x[window_slice][:, columns]
    defender_goalward = attack_direction.goalward(defender_x)
    initial_velocity_x = tracking.velocity_x[start_index, columns]
    initial_goalward_speed = attack_direction.goalward(initial_velocity_x)
    defender_seen = match.player_detected[window_slice][:, columns]
    frame_offsets = np.arange(end_index - start_index + 1)
    return TransitionWindow(
        elapsed_seconds=frame_offsets / match.frame_rate,
        ball_goalward=interpolate_gaps(raw_ball_goalward),
        defender_ids=match.player_ids[columns],
        defender_goalward=defender_goalward,
        defender_initial_goalward_speed=initial_goalward_speed,
        defender_seen=defender_seen,
    )


def seen_at_end(seen_track: np.ndarray, elapsed_seconds: np.ndarray, actual_time: float) -> bool:
    if np.isnan(actual_time):
        return bool(seen_track[-1])
    end_index = int(np.argmin(np.abs(elapsed_seconds - actual_time)))
    return bool(seen_track[end_index])


def seen_flags(seen_track: np.ndarray, elapsed_seconds: np.ndarray, actual_time: float) -> dict:
    return {
        "seen_at_loss": bool(seen_track[0]),
        "seen_at_end": seen_at_end(seen_track, elapsed_seconds, actual_time),
    }


def bound_times(
    elapsed: np.ndarray,
    required: np.ndarray,
    initial_speed: float,
    top_speed: float,
    settings: RecoverySettings,
) -> dict:
    envelope_distance = reachable_goalward_distance(
        elapsed, initial_speed, settings.max_acceleration, top_speed
    )
    speed_cap = max(top_speed, initial_speed)
    top_speed_distance = constant_speed_distance(elapsed, speed_cap)
    rival_distance = constant_speed_distance(elapsed, settings.rival_constant_speed)
    intercept_distance = time_to_intercept_distance(
        elapsed, initial_speed, settings.rival_reaction_time, top_speed
    )
    return {
        "envelope_time": first_time_reaching(elapsed, envelope_distance, required),
        "top_speed_time": first_time_reaching(elapsed, top_speed_distance, required),
        "constant_speed_time": first_time_reaching(elapsed, rival_distance, required),
        "time_to_intercept_time": first_time_reaching(elapsed, intercept_distance, required),
    }


def defender_recovery_record(
    window: TransitionWindow,
    defender_index: int,
    top_speed: float,
    settings: RecoverySettings,
) -> dict | None:
    track = window.defender_goalward[:, defender_index]
    initial_speed = float(window.defender_initial_goalward_speed[defender_index])
    if np.isnan(track).any() or np.isnan(initial_speed):
        return None
    elapsed = window.elapsed_seconds
    required = required_goalward_distance(track[0], window.ball_goalward, settings.goal_side_margin)
    if required[0] <= settings.minimum_required_distance:
        return None
    actual_time = first_goal_side_time(elapsed, track, window.ball_goalward, settings.goal_side_margin)
    seen_track = window.defender_seen[:, defender_index]
    return {
        "player_id": int(window.defender_ids[defender_index]),
        "required_start": float(required[0]),
        "initial_goalward_speed": initial_speed,
        "top_speed": top_speed,
        "window_seconds": float(elapsed[-1]),
        "actual_time": actual_time,
        **seen_flags(seen_track, elapsed, actual_time),
        **bound_times(elapsed, required, initial_speed, top_speed, settings),
    }


def window_recovery_records(
    window: TransitionWindow,
    player_top_speeds: dict[int, float],
    settings: RecoverySettings,
) -> list[dict]:
    records = []
    for defender_index, defender_id in enumerate(window.defender_ids):
        top_speed = player_top_speeds.get(int(defender_id), settings.max_speed)
        record = defender_recovery_record(window, defender_index, top_speed, settings)
        if record is not None:
            records.append(record)
    return records


def tag_loss_records(records: list[dict], match_id: str, loss: PossessionLoss) -> None:
    for record in records:
        record.update(
            match_id=match_id,
            loss_frame=loss.frame_number,
            period=loss.period,
            team_id=loss.losing_team_id,
        )


def window_outcome(
    tracking: SmoothedTracking,
    loss: PossessionLoss,
    attack_direction: AttackDirection,
    frame_range: tuple[int, int],
    player_top_speeds: dict[int, float],
    settings: RecoverySettings,
) -> LossOutcome:
    match = tracking.match
    start_index, end_index = frame_range
    window_slice = slice(start_index, end_index + 1)
    raw_ball_goalward = attack_direction.goalward(match.ball_x[window_slice])
    if np.isnan(raw_ball_goalward).all():
        return LossOutcome(
            loss=loss,
            window_frame_range=frame_range,
            records=[],
            drop_reason=BALL_MISSING_FOR_THE_WHOLE_WINDOW,
        )
    window = window_from_frames(tracking, loss, attack_direction, frame_range, raw_ball_goalward)
    records = window_recovery_records(window, player_top_speeds, settings)
    tag_loss_records(records, match.match_id, loss)
    return LossOutcome(loss=loss, window_frame_range=frame_range, records=records, drop_reason=None)


def loss_outcome(
    tracking: SmoothedTracking,
    loss: PossessionLoss,
    attack_signs: dict[tuple[int, int], float],
    player_top_speeds: dict[int, float],
    settings: RecoverySettings,
) -> LossOutcome:
    try:
        attack_direction = loss_attack_direction(attack_signs, loss)
    except KeyError:
        return LossOutcome(loss=loss, window_frame_range=None, records=[], drop_reason=NO_ATTACK_DIRECTION)
    frame_range = window_frame_range(tracking.match, loss, settings)
    if frame_range is None:
        return LossOutcome(loss=loss, window_frame_range=None, records=[], drop_reason=WINDOW_TOO_SHORT)
    return window_outcome(tracking, loss, attack_direction, frame_range, player_top_speeds, settings)


def match_loss_outcomes(
    match: MatchTracking,
    losses: list[PossessionLoss],
    attack_signs: dict[tuple[int, int], float],
    settings: RecoverySettings,
    player_top_speeds: dict[int, float] | None = None,
) -> list[LossOutcome]:
    tracking = smooth_match(match, settings)
    known_top_speeds = player_top_speeds or {}
    return [loss_outcome(tracking, loss, attack_signs, known_top_speeds, settings) for loss in losses]


def match_recovery_records(
    match: MatchTracking,
    losses: list[PossessionLoss],
    attack_signs: dict[tuple[int, int], float],
    settings: RecoverySettings,
    player_top_speeds: dict[int, float] | None = None,
) -> pd.DataFrame:
    outcomes = match_loss_outcomes(match, losses, attack_signs, settings, player_top_speeds)
    all_records = [record for outcome in outcomes for record in outcome.records]
    return pd.DataFrame(all_records)
