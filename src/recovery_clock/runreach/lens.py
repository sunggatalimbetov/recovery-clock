from dataclasses import dataclass

import numpy as np

MEMBERSHIP_TOLERANCE = 1e-9
BISECTION_ITERATIONS = 40


@dataclass(frozen=True)
class RunReachSettings:
    max_acceleration: float = 5.0
    top_speed: float = 7.9
    speed_margin: float = 0.0
    velocity_margin: float = 0.25
    position_margin: float = 0.1
    reach_distance: float = 3.0
    minimum_horizon_seconds: float = 0.5
    smoothing_seconds: float = 0.5
    velocity_lag_seconds: float = 0.2
    minimum_defenders: int = 1


@dataclass(frozen=True)
class ReachLens:
    drift_centres: np.ndarray
    drift_radii: np.ndarray
    sprint_centres: np.ndarray
    sprint_radii: np.ndarray


@dataclass(frozen=True)
class DefenderLensInputs:
    positions: np.ndarray
    velocities: np.ndarray
    caps: np.ndarray
    horizon: float
    settings: RunReachSettings


def speed_caps(velocities: np.ndarray, top_speeds: np.ndarray, speed_margin: float = 0.0) -> np.ndarray:
    current_speeds = np.linalg.norm(velocities, axis=1)
    fastest_speeds = np.maximum(top_speeds, current_speeds)
    return fastest_speeds + speed_margin


def reachable_lens(
    positions: np.ndarray,
    velocities: np.ndarray,
    caps: np.ndarray,
    horizon: float,
    reaction_delay: float | np.ndarray,
    settings: RunReachSettings,
) -> ReachLens:
    raw_delays = np.broadcast_to(reaction_delay, (len(positions),))
    delays = np.clip(raw_delays, 0.0, horizon)
    active_time = horizon - delays
    coast_column = np.reshape(delays, (-1, 1))
    drift_centres = positions + velocities * horizon
    acceleration_radii = 0.5 * settings.max_acceleration * active_time**2
    drift_radii = acceleration_radii + settings.velocity_margin * horizon + settings.position_margin
    sprint_centres = positions + velocities * coast_column
    sprint_radii = caps * active_time + settings.position_margin
    return ReachLens(drift_centres, drift_radii, sprint_centres, sprint_radii)


def inside_disc(points: np.ndarray, centres: np.ndarray, radii: np.ndarray) -> np.ndarray:
    distances = np.linalg.norm(points - centres, axis=1)
    return distances <= radii + MEMBERSHIP_TOLERANCE


def project_onto_disc(points: np.ndarray, centres: np.ndarray, radii: np.ndarray) -> np.ndarray:
    offsets = points - centres
    distances = np.linalg.norm(offsets, axis=1)
    safe_distances = np.maximum(distances, MEMBERSHIP_TOLERANCE)
    shrink = np.minimum(radii / safe_distances, 1.0)
    return centres + offsets * shrink[:, None]


def inside_lens(points: np.ndarray, lens: ReachLens) -> np.ndarray:
    in_drift = inside_disc(points, lens.drift_centres, lens.drift_radii)
    in_sprint = inside_disc(points, lens.sprint_centres, lens.sprint_radii)
    return in_drift & in_sprint


def circle_crossings(lens: ReachLens) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    centre_offsets = lens.sprint_centres - lens.drift_centres
    centre_distances = np.linalg.norm(centre_offsets, axis=1)
    safe_distances = np.maximum(centre_distances, MEMBERSHIP_TOLERANCE)
    radius_difference = np.abs(lens.drift_radii - lens.sprint_radii)
    radius_sum = lens.drift_radii + lens.sprint_radii
    separated = centre_distances > MEMBERSHIP_TOLERANCE
    within_annulus = (centre_distances + MEMBERSHIP_TOLERANCE >= radius_difference) & (
        centre_distances <= radius_sum + MEMBERSHIP_TOLERANCE
    )
    crossing_exists = separated & within_annulus
    along = (lens.drift_radii**2 - lens.sprint_radii**2 + centre_distances**2) / (2 * safe_distances)
    chord_squared = np.maximum(lens.drift_radii**2 - along**2, 0.0)
    half_chord = np.sqrt(chord_squared)
    unit_offsets = centre_offsets / safe_distances[:, None]
    normals = np.stack([-unit_offsets[:, 1], unit_offsets[:, 0]], axis=1)
    chord_middles = lens.drift_centres + unit_offsets * along[:, None]
    return (
        chord_middles + normals * half_chord[:, None],
        chord_middles - normals * half_chord[:, None],
        crossing_exists,
    )


def candidate_distance(points: np.ndarray, candidates: np.ndarray, valid: np.ndarray) -> np.ndarray:
    distances = np.linalg.norm(points - candidates, axis=1)
    return np.where(valid, distances, np.inf)


def distance_to_lens(points: np.ndarray, lens: ReachLens) -> np.ndarray:
    drift_projection = project_onto_disc(points, lens.drift_centres, lens.drift_radii)
    sprint_projection = project_onto_disc(points, lens.sprint_centres, lens.sprint_radii)
    drift_valid = inside_disc(drift_projection, lens.sprint_centres, lens.sprint_radii)
    sprint_valid = inside_disc(sprint_projection, lens.drift_centres, lens.drift_radii)
    first_crossings, second_crossings, crossing_exists = circle_crossings(lens)
    drift_distances = candidate_distance(points, drift_projection, drift_valid)
    sprint_distances = candidate_distance(points, sprint_projection, sprint_valid)
    first_distances = candidate_distance(points, first_crossings, crossing_exists)
    second_distances = candidate_distance(points, second_crossings, crossing_exists)
    candidates = np.stack([drift_distances, sprint_distances, first_distances, second_distances])
    nearest = candidates.min(axis=0)
    already_inside = inside_lens(points, lens)
    return np.where(already_inside, 0.0, nearest)


def delay_reaches_target(targets: np.ndarray, inputs: DefenderLensInputs, delays: np.ndarray) -> np.ndarray:
    lens = reachable_lens(
        inputs.positions, inputs.velocities, inputs.caps, inputs.horizon, delays, inputs.settings
    )
    distances = distance_to_lens(targets, lens)
    return distances <= inputs.settings.reach_distance


def reaction_budgets(
    target: np.ndarray,
    positions: np.ndarray,
    velocities: np.ndarray,
    top_speeds: np.ndarray,
    horizon: float,
    settings: RunReachSettings,
) -> np.ndarray:
    caps = speed_caps(velocities, top_speeds, settings.speed_margin)
    inputs = DefenderLensInputs(positions, velocities, caps, horizon, settings)
    targets = np.repeat(target[None, :], len(positions), axis=0)
    earliest = np.zeros(len(positions))
    latest = np.full(len(positions), horizon)
    reachable_at_once = delay_reaches_target(targets, inputs, earliest)
    reachable_when_coasting = delay_reaches_target(targets, inputs, latest)
    for _ in range(BISECTION_ITERATIONS):
        middle = 0.5 * (earliest + latest)
        middle_reachable = delay_reaches_target(targets, inputs, middle)
        earliest = np.where(middle_reachable, middle, earliest)
        latest = np.where(middle_reachable, latest, middle)
    budgets = np.where(reachable_when_coasting, horizon, earliest)
    return np.where(reachable_at_once, budgets, np.nan)
