from dataclasses import replace

import numpy as np
import pandas as pd

from recovery_clock.match_model import MatchTracking
from recovery_clock.runreach.lens import (
    RunReachSettings,
    distance_to_lens,
    inside_lens,
    reachable_lens,
    speed_caps,
)
from recovery_clock.runreach.verdicts import (
    OffBallRun,
    RunMoment,
    build_run_moment,
    frame_indices,
    smooth_match_2d,
)

ACCELERATION_GRID = (5.0, 6.0, 7.0, 8.0)
VELOCITY_MARGIN_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)
POSITION_MARGIN_GRID = (0.1, 0.2, 0.3, 0.5)
VIOLATION_TARGET = 0.01


class NoValidRunReachParameterError(ValueError):
    pass


def runreach_parameter_grid(base_settings: RunReachSettings | None = None) -> list[RunReachSettings]:
    anchor = base_settings or RunReachSettings()
    return [
        replace(
            anchor,
            max_acceleration=acceleration,
            velocity_margin=velocity_margin,
            position_margin=position_margin,
        )
        for acceleration in ACCELERATION_GRID
        for velocity_margin in VELOCITY_MARGIN_GRID
        for position_margin in POSITION_MARGIN_GRID
    ]


def extract_match_run_moments(
    match: MatchTracking,
    runs: list[OffBallRun],
    settings: RunReachSettings,
    player_top_speeds: dict[int, float] | None = None,
) -> list[RunMoment]:
    tracking = smooth_match_2d(match, settings)
    known_speeds = player_top_speeds or {}
    moments = []
    for run in runs:
        indices = frame_indices(match, run)
        if indices is None:
            continue
        moment_or_reason = build_run_moment(tracking, run, indices, known_speeds, settings)
        if isinstance(moment_or_reason, RunMoment):
            moments.append(moment_or_reason)
    return moments


def moment_candidate_counts(
    moment: RunMoment, candidate_settings: RunReachSettings
) -> tuple[int, int, bool, bool, bool]:
    caps = speed_caps(moment.onset_velocities, moment.top_speeds, candidate_settings.speed_margin)
    lens = reachable_lens(
        moment.onset_positions,
        moment.onset_velocities,
        caps,
        moment.horizon_seconds,
        0.0,
        candidate_settings,
    )
    own_inside = inside_lens(moment.critical_positions, lens)
    pairs_inside = int(own_inside.sum())
    defender_count = len(moment.defender_ids)
    actual_distances = np.linalg.norm(moment.critical_positions - moment.runner_critical, axis=1)
    is_free = bool(actual_distances.min() > candidate_settings.reach_distance)
    targets = np.repeat(moment.runner_critical[None, :], defender_count, axis=0)
    reach_gaps = distance_to_lens(targets, lens)
    is_unreachable = bool(reach_gaps.min() > candidate_settings.reach_distance)
    return pairs_inside, defender_count, pairs_inside == defender_count, is_free, is_unreachable


def evaluate_grid_candidate(
    moments: list[RunMoment], candidate_settings: RunReachSettings
) -> dict[str, float]:
    total_pairs = 0
    inside_pairs = 0
    sound_runs = 0
    free_runs = 0
    unreachable_free_runs = 0
    for moment in moments:
        pairs_in, pair_count, all_in, is_free, is_unreachable = moment_candidate_counts(
            moment, candidate_settings
        )
        inside_pairs += pairs_in
        total_pairs += pair_count
        sound_runs += int(all_in)
        free_runs += int(is_free)
        unreachable_free_runs += int(is_free and is_unreachable)
    pair_soundness = inside_pairs / total_pairs if total_pairs else float("nan")
    run_soundness = sound_runs / len(moments) if moments else float("nan")
    unreachable_share = unreachable_free_runs / free_runs if free_runs else float("nan")
    return {
        "max_acceleration": candidate_settings.max_acceleration,
        "velocity_margin": candidate_settings.velocity_margin,
        "position_margin": candidate_settings.position_margin,
        "pair_soundness": pair_soundness,
        "pair_violation_rate": 1.0 - pair_soundness,
        "run_soundness": run_soundness,
        "free_runs": float(free_runs),
        "unreachable_of_free": unreachable_share,
    }


def sweep_runreach_grid(
    moments: list[RunMoment], base_settings: RunReachSettings | None = None
) -> pd.DataFrame:
    candidates = runreach_parameter_grid(base_settings)
    rows = [evaluate_grid_candidate(moments, candidate) for candidate in candidates]
    return pd.DataFrame(rows)


def pick_calibrated_parameters(
    grid_table: pd.DataFrame, violation_target: float = VIOLATION_TARGET
) -> dict[str, float]:
    valid_mask = grid_table["pair_violation_rate"] <= violation_target
    valid_rows = grid_table.loc[valid_mask]
    if valid_rows.empty:
        message = f"No grid tuple met the violation target {violation_target}."
        raise NoValidRunReachParameterError(message)
    sort_columns = ["unreachable_of_free", "max_acceleration", "velocity_margin", "position_margin"]
    ordered = valid_rows.sort_values(sort_columns, ascending=[False, True, True, True])
    best = ordered.iloc[0]
    return {
        "max_acceleration": float(best["max_acceleration"]),
        "velocity_margin": float(best["velocity_margin"]),
        "position_margin": float(best["position_margin"]),
        "pair_soundness": float(best["pair_soundness"]),
        "pair_violation_rate": float(best["pair_violation_rate"]),
        "unreachable_of_free": float(best["unreachable_of_free"]),
    }
