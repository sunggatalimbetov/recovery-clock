from dataclasses import dataclass

import numpy as np
import pandas as pd

from recovery_clock.kinematics import (
    backward_velocity,
    smooth_positions,
    trailing_smooth_positions,
)
from recovery_clock.match_model import MatchTracking
from recovery_clock.runreach.lens import (
    ReachLens,
    RunReachSettings,
    distance_to_lens,
    inside_lens,
    reachable_lens,
    reaction_budgets,
    speed_caps,
)

TRACKED = "tracked"
UNREACHABLE = "unreachable"
COACHABLE = "coachable"

HORIZON_TOO_SHORT = "horizon too short"
FRAMES_OUT_OF_RANGE = "frames out of range"
RUNNER_MISSING = "runner missing"
TOO_FEW_DEFENDERS = "too few defenders"


@dataclass(frozen=True)
class OffBallRun:
    run_id: str
    period: int
    frame_start: int
    critical_frame: int
    runner_id: int
    attacking_team_id: int
    subtype: str = ""
    targeted: bool = False
    received: bool = False


@dataclass(frozen=True)
class SmoothedTracking2D:
    match: MatchTracking
    smoothed_x: np.ndarray
    smoothed_y: np.ndarray
    velocity_x: np.ndarray
    velocity_y: np.ndarray


@dataclass(frozen=True)
class RunMoment:
    defender_ids: np.ndarray
    goalkeeper: np.ndarray
    onset_positions: np.ndarray
    onset_velocities: np.ndarray
    critical_positions: np.ndarray
    top_speeds: np.ndarray
    runner_onset: np.ndarray
    runner_critical: np.ndarray
    seen_at_start: np.ndarray
    seen_at_end: np.ndarray
    runner_seen_at_start: bool
    runner_seen_at_end: bool
    horizon_seconds: float


def smooth_match_2d(match: MatchTracking, settings: RunReachSettings) -> SmoothedTracking2D:
    smoothed_x = smooth_positions(match.player_x, match.frame_rate, settings.smoothing_seconds)
    smoothed_y = smooth_positions(match.player_y, match.frame_rate, settings.smoothing_seconds)
    past_x = trailing_smooth_positions(match.player_x, match.frame_rate, settings.smoothing_seconds)
    past_y = trailing_smooth_positions(match.player_y, match.frame_rate, settings.smoothing_seconds)
    velocity_x = backward_velocity(past_x, match.frame_rate, settings.velocity_lag_seconds)
    velocity_y = backward_velocity(past_y, match.frame_rate, settings.velocity_lag_seconds)
    return SmoothedTracking2D(match, smoothed_x, smoothed_y, velocity_x, velocity_y)


def player_column(match: MatchTracking, player_id: int) -> int | None:
    matches = np.flatnonzero(match.player_ids == player_id)
    if len(matches) == 0:
        return None
    return int(matches[0])


def frame_indices(match: MatchTracking, run: OffBallRun) -> tuple[int, int] | None:
    first_frame = int(match.frame_numbers[0])
    start_index = run.frame_start - first_frame
    critical_index = run.critical_frame - first_frame
    frame_count = len(match.frame_numbers)
    if start_index < 0 or critical_index >= frame_count or critical_index < start_index:
        return None
    return start_index, critical_index


def runner_positions(
    tracking: SmoothedTracking2D, runner_column: int, start_index: int, critical_index: int
) -> tuple[np.ndarray, np.ndarray] | None:
    onset_pair = [
        tracking.smoothed_x[start_index, runner_column],
        tracking.smoothed_y[start_index, runner_column],
    ]
    critical_pair = [
        tracking.smoothed_x[critical_index, runner_column],
        tracking.smoothed_y[critical_index, runner_column],
    ]
    onset = np.array(onset_pair, dtype=float)
    critical = np.array(critical_pair, dtype=float)
    if not (np.isfinite(onset).all() and np.isfinite(critical).all()):
        return None
    return onset, critical


def valid_defender_columns(
    tracking: SmoothedTracking2D, attacking_team_id: int, start_index: int, critical_index: int
) -> np.ndarray:
    match = tracking.match
    is_opponent = match.player_team_ids != attacking_team_id
    onset_finite = np.isfinite(tracking.smoothed_x[start_index]) & np.isfinite(
        tracking.smoothed_y[start_index]
    )
    velocity_finite = np.isfinite(tracking.velocity_x[start_index]) & np.isfinite(
        tracking.velocity_y[start_index]
    )
    critical_finite = np.isfinite(tracking.smoothed_x[critical_index]) & np.isfinite(
        tracking.smoothed_y[critical_index]
    )
    usable = is_opponent & onset_finite & velocity_finite & critical_finite
    return np.flatnonzero(usable)


def defender_kinematics(
    tracking: SmoothedTracking2D, columns: np.ndarray, start_index: int, critical_index: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    onset_xy = [tracking.smoothed_x[start_index, columns], tracking.smoothed_y[start_index, columns]]
    velocity_xy = [tracking.velocity_x[start_index, columns], tracking.velocity_y[start_index, columns]]
    critical_xy = [tracking.smoothed_x[critical_index, columns], tracking.smoothed_y[critical_index, columns]]
    onset = np.column_stack(onset_xy).astype(float)
    velocities = np.column_stack(velocity_xy).astype(float)
    critical = np.column_stack(critical_xy).astype(float)
    return onset, velocities, critical


def defender_top_speeds(
    defender_ids: np.ndarray, player_top_speeds: dict[int, float], default_speed: float
) -> np.ndarray:
    speed_list = [player_top_speeds.get(int(defender_id), default_speed) for defender_id in defender_ids]
    return np.array(speed_list, dtype=float)


def pack_run_moment(
    tracking: SmoothedTracking2D,
    columns: np.ndarray,
    indices: tuple[int, int],
    runner_column: int,
    runner_pair: tuple[np.ndarray, np.ndarray],
    speeds: np.ndarray,
) -> RunMoment:
    match = tracking.match
    start_index, critical_index = indices
    onset, velocities, critical = defender_kinematics(tracking, columns, start_index, critical_index)
    seen_start = match.player_detected[start_index, columns].astype(bool)
    seen_end = match.player_detected[critical_index, columns].astype(bool)
    runner_seen_start = bool(match.player_detected[start_index, runner_column])
    runner_seen_end = bool(match.player_detected[critical_index, runner_column])
    horizon_seconds = (critical_index - start_index) / match.frame_rate
    return RunMoment(
        defender_ids=match.player_ids[columns],
        goalkeeper=match.goalkeeper_mask[columns],
        onset_positions=onset,
        onset_velocities=velocities,
        critical_positions=critical,
        top_speeds=speeds,
        runner_onset=runner_pair[0],
        runner_critical=runner_pair[1],
        seen_at_start=seen_start,
        seen_at_end=seen_end,
        runner_seen_at_start=runner_seen_start,
        runner_seen_at_end=runner_seen_end,
        horizon_seconds=horizon_seconds,
    )


def build_run_moment(
    tracking: SmoothedTracking2D,
    run: OffBallRun,
    indices: tuple[int, int],
    player_top_speeds: dict[int, float],
    settings: RunReachSettings,
) -> RunMoment | str:
    match = tracking.match
    start_index, critical_index = indices
    horizon_seconds = (critical_index - start_index) / match.frame_rate
    if horizon_seconds < settings.minimum_horizon_seconds:
        return HORIZON_TOO_SHORT
    runner_column = player_column(match, run.runner_id)
    runner_pair = (
        None
        if runner_column is None
        else runner_positions(tracking, runner_column, start_index, critical_index)
    )
    if runner_column is None or runner_pair is None:
        return RUNNER_MISSING
    columns = valid_defender_columns(tracking, run.attacking_team_id, start_index, critical_index)
    if len(columns) < settings.minimum_defenders:
        return TOO_FEW_DEFENDERS
    defender_ids = match.player_ids[columns]
    speeds = defender_top_speeds(defender_ids, player_top_speeds, settings.top_speed)
    return pack_run_moment(tracking, columns, indices, runner_column, runner_pair, speeds)


def closest_defender_index(distances: np.ndarray, defender_ids: np.ndarray) -> int:
    indices = range(len(distances))
    best = min(indices, key=lambda index: (float(distances[index]), int(defender_ids[index])))
    return int(best)


def choose_best_defender(
    moment: RunMoment,
    reach_gaps: np.ndarray,
    actual_distances: np.ndarray,
    budgets: np.ndarray,
) -> tuple[int, int | float, float]:
    reaching = [index for index in range(len(budgets)) if not np.isnan(budgets[index])]
    if not reaching:
        return -1, float("nan"), float("nan")
    outfield_reaching = [index for index in reaching if not moment.goalkeeper[index]]
    eligible = outfield_reaching if outfield_reaching else reaching
    best_index = min(
        eligible,
        key=lambda index: (
            -float(budgets[index]),
            float(reach_gaps[index]),
            float(actual_distances[index]),
            int(moment.defender_ids[index]),
        ),
    )
    return best_index, int(moment.defender_ids[best_index]), float(budgets[best_index])


def classify_run(actual_gap: float, best_reach_gap: float, reach_distance: float) -> str:
    if actual_gap <= reach_distance:
        return TRACKED
    if best_reach_gap > reach_distance:
        return UNREACHABLE
    return COACHABLE


def verdict_seen_flags(
    moment: RunMoment, verdict: str, best_index: int, closest_start: int, closest_end: int
) -> dict:
    has_responsible = best_index >= 0
    responsible_start = bool(moment.seen_at_start[best_index]) if has_responsible else False
    responsible_end = bool(moment.seen_at_end[best_index]) if has_responsible else False
    all_start = bool(moment.seen_at_start.all())
    all_end = bool(moment.seen_at_end.all())
    closest_start_seen = bool(moment.seen_at_start[closest_start])
    if verdict == TRACKED:
        focal_start = bool(moment.seen_at_start[closest_end])
        focal_end = bool(moment.seen_at_end[closest_end])
    elif verdict == COACHABLE:
        focal_start, focal_end = responsible_start, responsible_end
    else:
        focal_start, focal_end = all_start, all_end
    return {
        "seen_at_start": focal_start,
        "seen_at_end": focal_end,
        "closest_seen_at_start": closest_start_seen,
        "responsible_seen_at_start": responsible_start,
        "responsible_seen_at_end": responsible_end,
        "all_defenders_seen_at_start": all_start,
        "all_defenders_seen_at_end": all_end,
        "runner_seen_at_start": moment.runner_seen_at_start,
        "runner_seen_at_end": moment.runner_seen_at_end,
    }


def base_run_fields(match_id: str, run: OffBallRun, horizon_seconds: float) -> dict:
    return {
        "match_id": match_id,
        "run_id": run.run_id,
        "period": run.period,
        "frame_start": run.frame_start,
        "critical_frame": run.critical_frame,
        "runner_id": run.runner_id,
        "attacking_team_id": run.attacking_team_id,
        "subtype": run.subtype,
        "targeted": run.targeted,
        "received": run.received,
        "horizon_seconds": horizon_seconds,
    }


def dropped_run_row(match_id: str, run: OffBallRun, horizon_seconds: float, drop_reason: str) -> dict:
    row = base_run_fields(match_id, run, horizon_seconds)
    nan_value = float("nan")
    row.update(
        verdict=None,
        drop_reason=drop_reason,
        actual_gap=nan_value,
        best_reach_gap=nan_value,
        best_defender_id=nan_value,
        nearest_start_defender_id=nan_value,
        reaction_budget=nan_value,
        nearest_start_budget=nan_value,
        defender_pairs=0,
        pairs_inside_lens=0,
        seen_at_start=False,
        seen_at_end=False,
        closest_seen_at_start=False,
        responsible_seen_at_start=False,
        responsible_seen_at_end=False,
        all_defenders_seen_at_start=False,
        all_defenders_seen_at_end=False,
        runner_seen_at_start=False,
        runner_seen_at_end=False,
    )
    return row


def moment_distances_and_lens(
    moment: RunMoment, settings: RunReachSettings
) -> tuple[ReachLens, np.ndarray, np.ndarray, np.ndarray]:
    caps = speed_caps(moment.onset_velocities, moment.top_speeds, settings.speed_margin)
    lens = reachable_lens(
        moment.onset_positions, moment.onset_velocities, caps, moment.horizon_seconds, 0.0, settings
    )
    targets = np.repeat(moment.runner_critical[None, :], len(moment.defender_ids), axis=0)
    reach_gaps = distance_to_lens(targets, lens)
    actual_distances = np.linalg.norm(moment.critical_positions - moment.runner_critical, axis=1)
    start_distances = np.linalg.norm(moment.onset_positions - moment.runner_onset, axis=1)
    return lens, reach_gaps, actual_distances, start_distances


def evaluated_run_row(match_id: str, run: OffBallRun, moment: RunMoment, settings: RunReachSettings) -> dict:
    lens, reach_gaps, actual_distances, start_distances = moment_distances_and_lens(moment, settings)
    budgets = reaction_budgets(
        moment.runner_critical,
        moment.onset_positions,
        moment.onset_velocities,
        moment.top_speeds,
        moment.horizon_seconds,
        settings,
    )
    actual_gap = float(actual_distances.min())
    best_reach_gap = float(reach_gaps.min())
    verdict = classify_run(actual_gap, best_reach_gap, settings.reach_distance)
    best_index, best_defender_id, best_budget = choose_best_defender(
        moment, reach_gaps, actual_distances, budgets
    )
    closest_start = closest_defender_index(start_distances, moment.defender_ids)
    closest_end = closest_defender_index(actual_distances, moment.defender_ids)
    own_inside = inside_lens(moment.critical_positions, lens)
    pairs_inside = int(own_inside.sum())
    nearest_start_id = int(moment.defender_ids[closest_start])
    nearest_budget = float(budgets[closest_start])
    row = base_run_fields(match_id, run, moment.horizon_seconds)
    seen = verdict_seen_flags(moment, verdict, best_index, closest_start, closest_end)
    row.update(
        verdict=verdict,
        drop_reason=None,
        actual_gap=actual_gap,
        best_reach_gap=best_reach_gap,
        best_defender_id=best_defender_id,
        nearest_start_defender_id=nearest_start_id,
        reaction_budget=best_budget,
        nearest_start_budget=nearest_budget,
        defender_pairs=len(moment.defender_ids),
        pairs_inside_lens=pairs_inside,
        **seen,
    )
    return row


def single_run_row(
    tracking: SmoothedTracking2D,
    run: OffBallRun,
    player_top_speeds: dict[int, float],
    settings: RunReachSettings,
) -> dict:
    match = tracking.match
    indices = frame_indices(match, run)
    if indices is None:
        return dropped_run_row(match.match_id, run, np.nan, FRAMES_OUT_OF_RANGE)
    horizon_seconds = (indices[1] - indices[0]) / match.frame_rate
    moment_or_reason = build_run_moment(tracking, run, indices, player_top_speeds, settings)
    if isinstance(moment_or_reason, str):
        return dropped_run_row(match.match_id, run, horizon_seconds, moment_or_reason)
    return evaluated_run_row(match.match_id, run, moment_or_reason, settings)


def match_run_verdicts(
    match: MatchTracking,
    runs: list[OffBallRun],
    settings: RunReachSettings | None = None,
    player_top_speeds: dict[int, float] | None = None,
) -> pd.DataFrame:
    active_settings = settings or RunReachSettings()
    tracking = smooth_match_2d(match, active_settings)
    known_speeds = player_top_speeds or {}
    rows = [single_run_row(tracking, run, known_speeds, active_settings) for run in runs]
    return pd.DataFrame(rows)
