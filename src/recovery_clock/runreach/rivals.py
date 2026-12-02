import numpy as np

from recovery_clock.runreach.lens import (
    MEMBERSHIP_TOLERANCE,
    RunReachSettings,
    distance_to_lens,
    reachable_lens,
    speed_caps,
)
from recovery_clock.runreach.verdicts import RunMoment

UNRAVEL_REACTION_TIME = 0.7
UNRAVEL_MAX_SPEED = 12.0
ANGLE_EPSILON = 1e-10
MONOTONICITY_FRACTIONS = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def speed_disc_gaps(points: np.ndarray, moment: RunMoment, settings: RunReachSettings) -> np.ndarray:
    caps = speed_caps(moment.onset_velocities, moment.top_speeds, settings.speed_margin)
    radii = caps * moment.horizon_seconds + settings.position_margin
    distances = np.linalg.norm(points - moment.onset_positions, axis=1)
    return np.maximum(distances - radii, 0.0)


def drift_disc_gaps(points: np.ndarray, moment: RunMoment, settings: RunReachSettings) -> np.ndarray:
    centres = moment.onset_positions + moment.onset_velocities * moment.horizon_seconds
    acceleration_radius = 0.5 * settings.max_acceleration * moment.horizon_seconds**2
    velocity_radius = settings.velocity_margin * moment.horizon_seconds
    radius = acceleration_radius + velocity_radius + settings.position_margin
    distances = np.linalg.norm(points - centres, axis=1)
    return np.maximum(distances - radius, 0.0)


def unravel_time_to_intercept(
    positions: np.ndarray,
    velocities: np.ndarray,
    targets: np.ndarray,
    reaction_time: float = UNRAVEL_REACTION_TIME,
    max_speed: float = UNRAVEL_MAX_SPEED,
) -> np.ndarray:
    heading_speeds = np.linalg.norm(velocities, axis=1)
    to_targets = targets - positions
    target_distances = np.linalg.norm(to_targets, axis=1)
    alignment = np.sum(velocities * to_targets, axis=1)
    raw_cosines = alignment / (heading_speeds * target_distances + ANGLE_EPSILON)
    clipped_cosines = np.clip(raw_cosines, -1.0, 1.0)
    turning_angles = np.arccos(clipped_cosines)
    reacted_positions = positions + velocities * reaction_time
    remaining_distances = np.linalg.norm(targets - reacted_positions, axis=1)
    turning_times = heading_speeds * turning_angles / np.pi
    return turning_times + reaction_time + remaining_distances / max_speed


def monotonicity_breaches(moment: RunMoment, settings: RunReachSettings) -> int:
    caps = speed_caps(moment.onset_velocities, moment.top_speeds, settings.speed_margin)
    targets = np.repeat(moment.runner_critical[None, :], len(moment.defender_ids), axis=0)
    gaps_by_delay = []
    for fraction in MONOTONICITY_FRACTIONS:
        delay = fraction * moment.horizon_seconds
        lens = reachable_lens(
            moment.onset_positions, moment.onset_velocities, caps, moment.horizon_seconds, delay, settings
        )
        gaps = distance_to_lens(targets, lens)
        gaps_by_delay.append(gaps)
    stacked = np.array(gaps_by_delay)
    increments = np.diff(stacked, axis=0)
    decreases = increments < -1e-6
    return int(decreases.sum())


def rival_run_fields(moment: RunMoment, settings: RunReachSettings) -> dict:
    targets = np.repeat(moment.runner_critical[None, :], len(moment.defender_ids), axis=0)
    speed_own = speed_disc_gaps(moment.critical_positions, moment, settings)
    drift_own = drift_disc_gaps(moment.critical_positions, moment, settings)
    unravel_own = unravel_time_to_intercept(
        moment.onset_positions, moment.onset_velocities, moment.critical_positions
    )
    unravel_own_allowance = moment.horizon_seconds + settings.position_margin / UNRAVEL_MAX_SPEED
    speed_runner = speed_disc_gaps(targets, moment, settings)
    drift_runner = drift_disc_gaps(targets, moment, settings)
    unravel_runner = unravel_time_to_intercept(moment.onset_positions, moment.onset_velocities, targets)
    unravel_runner_allowance = moment.horizon_seconds + settings.reach_distance / UNRAVEL_MAX_SPEED
    breaches = monotonicity_breaches(moment, settings)
    return {
        "speed_disc_pairs_inside": int((speed_own <= MEMBERSHIP_TOLERANCE).sum()),
        "drift_disc_pairs_inside": int((drift_own <= MEMBERSHIP_TOLERANCE).sum()),
        "unravel_pairs_inside": int((unravel_own <= unravel_own_allowance).sum()),
        "speed_disc_unreachable": bool((speed_runner > settings.reach_distance).all()),
        "drift_disc_unreachable": bool((drift_runner > settings.reach_distance).all()),
        "unravel_unreachable": bool((unravel_runner > unravel_runner_allowance).all()),
        "monotonicity_breaches": breaches,
    }
