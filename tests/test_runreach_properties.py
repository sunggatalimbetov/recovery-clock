import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from recovery_clock.match_model import MatchTracking
from recovery_clock.runreach import (
    OffBallRun,
    RunReachSettings,
    distance_to_lens,
    inside_lens,
    match_run_verdicts,
    reachable_lens,
    reaction_budgets,
    speed_caps,
)

EXACT_SETTINGS = RunReachSettings(
    max_acceleration=6.0,
    speed_margin=0.0,
    velocity_margin=0.0,
    position_margin=0.0,
)
TOLERANCE = 1e-6
TIE_MATCH_ROWS = 60
BOUNDARY_ANGLES = np.linspace(0.0, 2.0 * np.pi, 8192, endpoint=False)
TIP_OFFSETS = np.linspace(-0.05, 0.05, 1025)

coordinates = st.floats(min_value=-50.0, max_value=50.0, allow_nan=False)
points_2d = st.tuples(coordinates, coordinates)
speed_shares = st.floats(min_value=0.0, max_value=1.5, allow_nan=False)
unit_floats = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)
angles = st.floats(min_value=0.0, max_value=2.0 * np.pi, allow_nan=False)
horizons = st.floats(min_value=0.1, max_value=6.0, allow_nan=False)
top_speeds = st.floats(min_value=3.0, max_value=10.0, allow_nan=False)
defender_states = st.tuples(points_2d, speed_shares, angles, top_speeds)
random_pushes = st.lists(st.tuples(unit_floats, angles), min_size=10, max_size=40)
flat_out_pushes = angles.map(lambda angle: [(1.0, angle)] * 25)
push_sequences = st.one_of(flat_out_pushes, random_pushes)


def polar_vector(length: float, angle: float) -> np.ndarray:
    return np.array([length * np.cos(angle), length * np.sin(angle)])


def unpack_state(state: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    (start_x, start_y), speed_share, heading, top_speed = state
    start = np.array([[start_x, start_y]])
    velocity_1d = polar_vector(speed_share * top_speed, heading)
    velocity = velocity_1d[None, :]
    speeds = np.array([top_speed])
    caps = speed_caps(velocity, speeds)
    return start, velocity, speeds, caps


def clip_velocity_norm(velocity: np.ndarray, cap: float) -> np.ndarray:
    speed = float(np.linalg.norm(velocity))
    scale = min(1.0, cap / max(speed, 1e-12))
    return velocity * scale


def step_acceleration(strength: float, angle: float, coasting: bool) -> np.ndarray:
    if coasting:
        return np.zeros(2)
    return polar_vector(strength * EXACT_SETTINGS.max_acceleration, angle)


def simulate_trajectory(
    start: np.ndarray,
    velocity: np.ndarray,
    pushes: list[tuple[float, float]],
    horizon: float,
    coast_steps: int,
    cap: float,
) -> np.ndarray:
    step = horizon / len(pushes)
    position = start.copy()
    current_velocity = velocity.copy()
    for index, (strength, angle) in enumerate(pushes):
        wanted = step_acceleration(strength, angle, index < coast_steps)
        next_velocity = clip_velocity_norm(current_velocity + wanted * step, cap)
        applied = (next_velocity - current_velocity) / step
        position = position + current_velocity * step + 0.5 * applied * step**2
        current_velocity = next_velocity
    return position


def lens_distance(target: np.ndarray, lens) -> float:
    distances = distance_to_lens(target, lens)
    return float(distances[0])


def gap_to_target(
    target: np.ndarray,
    start: np.ndarray,
    velocity: np.ndarray,
    caps: np.ndarray,
    horizon: float,
    delay: float,
) -> float:
    lens = reachable_lens(start, velocity, caps, horizon, delay, EXACT_SETTINGS)
    points = np.reshape(target, (1, 2))
    return lens_distance(points, lens)


def single_budget(
    target: np.ndarray,
    start: np.ndarray,
    velocity: np.ndarray,
    speeds: np.ndarray,
    horizon: float,
    budget_settings: RunReachSettings,
) -> float:
    budgets = reaction_budgets(target, start, velocity, speeds, horizon, budget_settings)
    return float(budgets[0])


def circle_boundary_points(centre: np.ndarray, radius: float, sample_angles: np.ndarray) -> np.ndarray:
    unit_circle = np.stack([np.cos(sample_angles), np.sin(sample_angles)], axis=1)
    return centre[None, :] + radius * unit_circle


def sampled_lens_boundary(lens) -> np.ndarray:
    drift_radius = float(lens.drift_radii[0])
    sprint_radius = float(lens.sprint_radii[0])
    axis_offset = lens.sprint_centres[0] - lens.drift_centres[0]
    axis_angle = float(np.arctan2(axis_offset[1], axis_offset[0]))
    drift_angles = np.concatenate([BOUNDARY_ANGLES, axis_angle + TIP_OFFSETS])
    sprint_angles = np.concatenate([BOUNDARY_ANGLES, axis_angle + np.pi + TIP_OFFSETS])
    drift_points = circle_boundary_points(lens.drift_centres[0], drift_radius, drift_angles)
    sprint_points = circle_boundary_points(lens.sprint_centres[0], sprint_radius, sprint_angles)
    drift_distances = np.linalg.norm(drift_points - lens.sprint_centres, axis=1)
    sprint_distances = np.linalg.norm(sprint_points - lens.drift_centres, axis=1)
    drift_arc = drift_points[drift_distances <= sprint_radius + 1e-9]
    sprint_arc = sprint_points[sprint_distances <= drift_radius + 1e-9]
    return np.concatenate([lens.drift_centres, drift_arc, sprint_arc], axis=0)


@settings(max_examples=250, deadline=None)
@given(defender_states, horizons, push_sequences, unit_floats)
def test_every_admissible_trajectory_ends_inside_the_lens(state, horizon, pushes, coast_share):
    start, velocity, _, caps = unpack_state(state)
    coast_steps = int(coast_share * len(pushes))
    delay = horizon * coast_steps / len(pushes)
    cap = float(caps[0])
    final = simulate_trajectory(start[0], velocity[0], pushes, horizon, coast_steps, cap)
    gap = gap_to_target(final, start, velocity, caps, horizon, delay)
    assert gap <= TOLERANCE


@settings(max_examples=250, deadline=None)
@given(defender_states, points_2d, horizons, unit_floats, unit_floats)
def test_reach_gap_is_non_decreasing_in_reaction_delay(state, target_xy, horizon, first_share, second_share):
    start, velocity, _, caps = unpack_state(state)
    target = np.array([target_xy])
    earlier_delay = horizon * min(first_share, second_share)
    later_delay = horizon * max(first_share, second_share)
    earlier_gap = gap_to_target(target, start, velocity, caps, horizon, earlier_delay)
    later_gap = gap_to_target(target, start, velocity, caps, horizon, later_delay)
    assert later_gap >= earlier_gap - TOLERANCE


def disc_lower_bound(target: np.ndarray, lens) -> float:
    drift_norm = np.linalg.norm(target - lens.drift_centres)
    sprint_norm = np.linalg.norm(target - lens.sprint_centres)
    drift_gap = float(drift_norm) - float(lens.drift_radii[0])
    sprint_gap = float(sprint_norm) - float(lens.sprint_radii[0])
    return max(drift_gap, sprint_gap, 0.0)


@settings(max_examples=200, deadline=None)
@given(defender_states, points_2d, horizons, unit_floats)
def test_exact_distance_matches_dense_boundary_sampling_and_disc_bounds(
    state, target_xy, horizon, delay_share
):
    start, velocity, _, caps = unpack_state(state)
    lens = reachable_lens(start, velocity, caps, horizon, horizon * delay_share, EXACT_SETTINGS)
    target = np.array([target_xy])
    exact = lens_distance(target, lens)
    lower_bound = disc_lower_bound(target, lens)
    assert exact >= lower_bound - TOLERANCE
    if inside_lens(target, lens)[0]:
        assert exact == 0.0
        return
    boundary = sampled_lens_boundary(lens)
    boundary_distances = np.linalg.norm(boundary - target, axis=1)
    sampled_distance = float(boundary_distances.min())
    larger_radius = max(float(lens.drift_radii[0]), float(lens.sprint_radii[0]))
    arc_step = 2.0 * np.pi * larger_radius / len(BOUNDARY_ANGLES)
    assert exact <= sampled_distance + TOLERANCE
    assert sampled_distance - exact <= arc_step + 1e-4


@settings(max_examples=200, deadline=None)
@given(defender_states, points_2d, horizons, angles)
def test_rigid_motions_preserve_lens_distances_and_budgets(state, target_xy, horizon, rotation):
    start, velocity, speeds, caps = unpack_state(state)
    turn = np.array([[np.cos(rotation), -np.sin(rotation)], [np.sin(rotation), np.cos(rotation)]])
    shift = np.array([11.5, -6.25])
    target = np.array(target_xy)
    original_gap = gap_to_target(target, start, velocity, caps, horizon, 0.25 * horizon)
    moved_start = start @ turn.T + shift
    moved_velocity = velocity @ turn.T
    moved_target = target @ turn.T + shift
    moved_gap = gap_to_target(moved_target, moved_start, moved_velocity, caps, horizon, 0.25 * horizon)
    original_budget = single_budget(target, start, velocity, speeds, horizon, EXACT_SETTINGS)
    moved_budget = single_budget(moved_target, moved_start, moved_velocity, speeds, horizon, EXACT_SETTINGS)
    both_missing = np.isnan(original_budget) and np.isnan(moved_budget)
    assert abs(original_gap - moved_gap) <= TOLERANCE
    assert both_missing or abs(original_budget - moved_budget) <= TOLERANCE


def concentric_expected_distance(target: np.ndarray, lens) -> float:
    smaller_radius = min(float(lens.drift_radii[0]), float(lens.sprint_radii[0]))
    centre_norm = np.linalg.norm(target - lens.drift_centres)
    return max(float(centre_norm) - smaller_radius, 0.0)


@settings(max_examples=200, deadline=None)
@given(points_2d, top_speeds, horizons, st.floats(min_value=0.0, max_value=1.0))
def test_concentric_discs_never_use_degenerate_centre_candidates(target_xy, top_speed, horizon, margin):
    margin_settings = RunReachSettings(
        max_acceleration=4.0,
        speed_margin=0.0,
        velocity_margin=0.0,
        position_margin=margin,
    )
    start = np.zeros((1, 2))
    zero_velocity = np.zeros((1, 2))
    moving_velocity = np.array([[5.0, -3.0]])
    target = np.array([target_xy])
    speeds = np.array([top_speed])
    stationary_caps = speed_caps(zero_velocity, speeds)
    stationary_lens = reachable_lens(start, zero_velocity, stationary_caps, horizon, 0.0, margin_settings)
    moving_caps = speed_caps(moving_velocity, speeds)
    coasting_lens = reachable_lens(start, moving_velocity, moving_caps, horizon, horizon, margin_settings)
    expected_stationary = concentric_expected_distance(target, stationary_lens)
    expected_coasting = concentric_expected_distance(target, coasting_lens)
    assert abs(lens_distance(target, stationary_lens) - expected_stationary) <= TOLERANCE
    assert abs(lens_distance(target, coasting_lens) - expected_coasting) <= TOLERANCE


@settings(max_examples=200, deadline=None)
@given(defender_states, points_2d, horizons, st.floats(min_value=0.5, max_value=5.0))
def test_reaction_budget_equals_the_latest_reaching_delay(state, target_xy, horizon, reach_distance):
    start, velocity, speeds, caps = unpack_state(state)
    budget_settings = RunReachSettings(
        max_acceleration=EXACT_SETTINGS.max_acceleration,
        speed_margin=0.0,
        velocity_margin=0.0,
        position_margin=0.0,
        reach_distance=reach_distance,
    )
    target = np.array(target_xy)
    budget = single_budget(target, start, velocity, speeds, horizon, budget_settings)
    immediate_gap = gap_to_target(target, start, velocity, caps, horizon, 0.0)
    if np.isnan(budget):
        assert immediate_gap > reach_distance
        return
    assert 0.0 <= budget <= horizon
    budget_gap = gap_to_target(target, start, velocity, caps, horizon, budget)
    assert budget_gap <= reach_distance + TOLERANCE
    if budget + 1e-4 <= horizon:
        later_gap = gap_to_target(target, start, velocity, caps, horizon, budget + 1e-4)
        assert later_gap > reach_distance


def tie_heavy_positions(seed: int, critical_frame: int) -> np.ndarray:
    generator = np.random.default_rng(seed)
    base_positions = np.array(
        [[2.0, 0.0], [2.0, 0.0], [0.0, 2.0], [4.0, 0.0], [4.0, 0.0], [1.5, 0.0]], dtype=np.float32
    )
    raw_mask = generator.integers(0, 2, size=base_positions.shape)
    jitter_mask = raw_mask.astype(np.float32)
    raw_jitter = generator.uniform(-5.0, 5.0, size=base_positions.shape)
    jitter = raw_jitter.astype(np.float32) * jitter_mask
    defender_start = base_positions + jitter
    raw_shift = generator.choice([-4.0, 0.0, 4.0], size=base_positions.shape)
    end_shift = raw_shift.astype(np.float32)
    runner_xy = np.zeros((TIE_MATCH_ROWS, 1, 2), dtype=np.float32)
    defender_xy = np.repeat(defender_start[None, :, :], TIE_MATCH_ROWS, axis=0)
    defender_xy[critical_frame:] = defender_start + end_shift
    return np.concatenate([defender_xy, runner_xy], axis=1)


def tie_heavy_match(seed: int, critical_frame: int) -> tuple[MatchTracking, OffBallRun]:
    all_xy = tie_heavy_positions(seed, critical_frame)
    player_ids = np.array([10, 20, 30, 40, 50, 60, 99])
    team_ids = np.array([100, 100, 100, 100, 100, 100, 200])
    goalkeepers = np.array([True, False, False, False, False, False, False])
    frame_numbers = np.arange(TIE_MATCH_ROWS)
    periods = np.ones(TIE_MATCH_ROWS, dtype=np.int8)
    ball_zeros = np.zeros(TIE_MATCH_ROWS, dtype=np.float32)
    detected = np.ones((TIE_MATCH_ROWS, len(player_ids)), dtype=bool)
    match = MatchTracking(
        match_id="ties",
        frame_numbers=frame_numbers,
        frame_rate=10.0,
        periods=periods,
        ball_x=ball_zeros,
        ball_y=ball_zeros,
        player_ids=player_ids,
        player_x=all_xy[:, :, 0],
        player_y=all_xy[:, :, 1],
        player_detected=detected,
        player_team_ids=team_ids,
        goalkeeper_mask=goalkeepers,
    )
    run = OffBallRun(
        run_id="r1",
        period=1,
        frame_start=20,
        critical_frame=critical_frame,
        runner_id=99,
        attacking_team_id=200,
    )
    return match, run


def permute_match_players(match: MatchTracking, permutation: np.ndarray) -> MatchTracking:
    return MatchTracking(
        match_id=match.match_id,
        frame_numbers=match.frame_numbers,
        frame_rate=match.frame_rate,
        periods=match.periods,
        ball_x=match.ball_x,
        ball_y=match.ball_y,
        player_ids=match.player_ids[permutation],
        player_x=match.player_x[:, permutation],
        player_y=match.player_y[:, permutation],
        player_detected=match.player_detected[:, permutation],
        player_team_ids=match.player_team_ids[permutation],
        goalkeeper_mask=match.goalkeeper_mask[permutation],
    )


@settings(max_examples=150, deadline=None)
@given(st.integers(min_value=0, max_value=10_000), st.integers(min_value=25, max_value=45))
def test_verdicts_and_best_defender_do_not_depend_on_defender_order_including_ties(seed, critical_frame):
    match, run = tie_heavy_match(seed, critical_frame)
    shuffle_generator = np.random.default_rng(seed + 1)
    permutation = shuffle_generator.permutation(len(match.player_ids))
    shuffled_match = permute_match_players(match, permutation)
    verdict_settings = RunReachSettings(smoothing_seconds=0.1)
    original = match_run_verdicts(match, [run], verdict_settings).iloc[0]
    shuffled = match_run_verdicts(shuffled_match, [run], verdict_settings).iloc[0]
    assert original["verdict"] == shuffled["verdict"]
    assert original["best_defender_id"] == shuffled["best_defender_id"] or (
        np.isnan(original["best_defender_id"]) and np.isnan(shuffled["best_defender_id"])
    )
    assert (np.isnan(original["reaction_budget"]) and np.isnan(shuffled["reaction_budget"])) or abs(
        original["reaction_budget"] - shuffled["reaction_budget"]
    ) <= 1e-9
