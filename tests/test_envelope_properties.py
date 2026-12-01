import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from recovery_clock.envelope import (
    constant_speed_distance,
    first_goal_side_time,
    first_time_reaching,
    reachable_goalward_distance,
    required_goalward_distance,
    time_to_intercept_distance,
)

FRAME_RATE = 10.0
STEP_COUNT = 80
ELAPSED_SECONDS = np.arange(STEP_COUNT + 1) / FRAME_RATE

max_accelerations = st.floats(min_value=1.0, max_value=8.0)
max_speeds = st.floats(min_value=4.0, max_value=10.0)
speed_fractions = st.floats(min_value=-1.0, max_value=1.5)
random_acceleration_fractions = st.lists(
    st.floats(min_value=-1.0, max_value=1.0), min_size=STEP_COUNT, max_size=STEP_COUNT
)
flat_out_acceleration_fractions = st.just([1.0] * STEP_COUNT)
acceleration_fractions = st.one_of(flat_out_acceleration_fractions, random_acceleration_fractions)
reaction_times = st.floats(min_value=0.0, max_value=1.0)
target_distances = st.floats(min_value=0.5, max_value=40.0)
ball_steps = st.lists(st.floats(min_value=-1.0, max_value=1.0), min_size=STEP_COUNT, max_size=STEP_COUNT)


def feasible_displacement(
    initial_speed: float,
    acceleration_choices: list[float],
    max_acceleration: float,
    max_speed: float,
) -> np.ndarray:
    time_step = 1 / FRAME_RATE
    speed_cap = max(max_speed, initial_speed)
    speeds = [initial_speed]
    for acceleration_fraction in acceleration_choices:
        next_speed = speeds[-1] + acceleration_fraction * max_acceleration * time_step
        clipped_speed = float(np.clip(next_speed, -max_speed, speed_cap))
        speeds.append(clipped_speed)
    speed_array = np.array(speeds)
    step_distances = 0.5 * (speed_array[1:] + speed_array[:-1]) * time_step
    return np.concatenate([[0.0], np.cumsum(step_distances)])


@settings(max_examples=300, deadline=None)
@given(max_accelerations, max_speeds, speed_fractions, acceleration_fractions)
def test_no_feasible_run_beats_the_envelope(
    max_acceleration, max_speed, speed_fraction, acceleration_choices
):
    initial_speed = speed_fraction * max_speed
    displacement = feasible_displacement(initial_speed, acceleration_choices, max_acceleration, max_speed)
    envelope = reachable_goalward_distance(ELAPSED_SECONDS, initial_speed, max_acceleration, max_speed)
    assert np.all(displacement <= envelope + 1e-9)


@settings(max_examples=300, deadline=None)
@given(max_accelerations, max_speeds, speed_fractions, acceleration_fractions, ball_steps)
def test_actual_goal_side_time_never_precedes_envelope_time(
    max_acceleration, max_speed, speed_fraction, acceleration_choices, ball_step_choices
):
    initial_speed = speed_fraction * max_speed
    displacement = feasible_displacement(initial_speed, acceleration_choices, max_acceleration, max_speed)
    player_goalward = 10.0 + displacement
    ball_goalward = 15.0 + np.concatenate([[0.0], np.cumsum(ball_step_choices)])
    required = required_goalward_distance(player_goalward[0], ball_goalward, 1.0)
    envelope = reachable_goalward_distance(ELAPSED_SECONDS, initial_speed, max_acceleration, max_speed)
    envelope_time = first_time_reaching(ELAPSED_SECONDS, envelope, required)
    actual_time = first_goal_side_time(ELAPSED_SECONDS, player_goalward, ball_goalward, 1.0)
    if not np.isnan(actual_time):
        assert actual_time >= envelope_time


@settings(max_examples=300, deadline=None)
@given(max_accelerations, max_speeds, speed_fractions)
def test_envelope_is_never_looser_than_top_speed_bound(max_acceleration, max_speed, speed_fraction):
    initial_speed = speed_fraction * max_speed
    envelope = reachable_goalward_distance(ELAPSED_SECONDS, initial_speed, max_acceleration, max_speed)
    top_speed_distance = constant_speed_distance(ELAPSED_SECONDS, max(max_speed, initial_speed))
    assert np.all(envelope <= top_speed_distance + 1e-9)


@settings(max_examples=300, deadline=None)
@given(max_accelerations, max_speeds, speed_fractions, st.floats(min_value=0.0, max_value=3.0))
def test_envelope_grows_with_acceleration_and_speed(max_acceleration, max_speed, speed_fraction, increase):
    initial_speed = speed_fraction * max_speed
    base = reachable_goalward_distance(ELAPSED_SECONDS, initial_speed, max_acceleration, max_speed)
    faster = reachable_goalward_distance(
        ELAPSED_SECONDS, initial_speed, max_acceleration, max_speed + increase
    )
    stronger = reachable_goalward_distance(
        ELAPSED_SECONDS, initial_speed, max_acceleration + increase, max_speed
    )
    assert np.all(faster >= base - 1e-9)
    assert np.all(stronger >= base - 1e-9)


@settings(max_examples=200, deadline=None)
@given(ball_steps, st.floats(min_value=-40.0, max_value=40.0))
def test_goal_side_times_ignore_a_common_shift(ball_step_choices, shift):
    ball_goalward = np.concatenate([[0.0], np.cumsum(ball_step_choices)])
    player_goalward = -5.0 + 0.6 * ELAPSED_SECONDS * FRAME_RATE / 8
    original_time = first_goal_side_time(ELAPSED_SECONDS, player_goalward, ball_goalward, 1.0)
    shifted_time = first_goal_side_time(ELAPSED_SECONDS, player_goalward + shift, ball_goalward + shift, 1.0)
    assert original_time == shifted_time or (np.isnan(original_time) and np.isnan(shifted_time))


def test_envelope_is_continuous_where_the_speed_cap_is_reached():
    initial_speed = 1.0
    max_acceleration = 4.0
    max_speed = 8.0
    cap_time = (max_speed - initial_speed) / max_acceleration
    around_cap = np.array([cap_time - 1e-6, cap_time + 1e-6])
    distances = reachable_goalward_distance(around_cap, initial_speed, max_acceleration, max_speed)
    assert abs(distances[1] - distances[0]) < 1e-4


def unravelsports_time(
    start_speed: float, target_distance: float, reaction_time: float, max_speed: float
) -> float:
    start_velocity = np.array([start_speed, 0.0])
    target = np.array([target_distance, 0.0])
    start_speed_size = np.linalg.norm(start_velocity)
    cosine = start_velocity @ target / (start_speed_size * np.linalg.norm(target) + 1e-10)
    turning_seconds = start_speed_size * np.arccos(cosine) / np.pi
    position_after_reaction = start_velocity * reaction_time
    running_seconds = np.linalg.norm(target - position_after_reaction) / max_speed
    return float(turning_seconds + reaction_time + running_seconds)


@settings(max_examples=300, deadline=None)
@given(max_speeds, speed_fractions, reaction_times, target_distances)
def test_time_to_intercept_rival_reaches_a_far_target_at_the_unravelsports_time(
    max_speed, speed_fraction, reaction_time, target_distance
):
    start_speed = speed_fraction * max_speed
    if target_distance < start_speed * reaction_time:
        return
    arrival = unravelsports_time(start_speed, target_distance, reaction_time, max_speed)
    distances = time_to_intercept_distance(np.array([arrival]), start_speed, reaction_time, max_speed)
    assert abs(distances[0] - target_distance) < 1e-3


@settings(max_examples=300, deadline=None)
@given(max_speeds, speed_fractions, reaction_times)
def test_time_to_intercept_rival_reaches_nothing_before_turning_and_reacting(
    max_speed, speed_fraction, reaction_time
):
    start_speed = speed_fraction * max_speed
    turning_seconds = max(-start_speed, 0.0)
    running_start = turning_seconds + reaction_time
    before_start = ELAPSED_SECONDS[running_start > ELAPSED_SECONDS + 1e-9]
    distances = time_to_intercept_distance(before_start, start_speed, reaction_time, max_speed)
    assert np.all(np.isneginf(distances))
