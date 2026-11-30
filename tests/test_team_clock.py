import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from recovery_clock.team_clock import goal_side_counts, kth_recovery_time

ELAPSED_SECONDS = np.arange(81) / 10.0
bound_times = st.lists(st.floats(min_value=0.0, max_value=8.0), min_size=1, max_size=10)


def actual_times_after(bounds: list[float], delays: list[float], missing: list[bool]) -> np.ndarray:
    delayed = np.array(bounds) + np.array(delays)
    return np.where(np.array(missing), np.nan, delayed)


@settings(max_examples=300, deadline=None)
@given(bound_times, st.data())
def test_actual_count_never_exceeds_possible_count(bounds, data):
    delays = data.draw(st.lists(st.floats(0.0, 5.0), min_size=len(bounds), max_size=len(bounds)))
    missing = data.draw(st.lists(st.booleans(), min_size=len(bounds), max_size=len(bounds)))
    possible = goal_side_counts(np.array(bounds), ELAPSED_SECONDS)
    actual = goal_side_counts(actual_times_after(bounds, delays, missing), ELAPSED_SECONDS)
    assert np.all(actual <= possible)


@settings(max_examples=300, deadline=None)
@given(bound_times, st.data())
def test_kth_actual_recovery_never_precedes_kth_possible(bounds, data):
    delays = data.draw(st.lists(st.floats(0.0, 5.0), min_size=len(bounds), max_size=len(bounds)))
    missing = data.draw(st.lists(st.booleans(), min_size=len(bounds), max_size=len(bounds)))
    actual = actual_times_after(bounds, delays, missing)
    defender_count = data.draw(st.integers(min_value=1, max_value=len(bounds)))
    possible_time = kth_recovery_time(np.array(bounds), defender_count)
    actual_time = kth_recovery_time(actual, defender_count)
    if not np.isnan(actual_time):
        assert actual_time >= possible_time


def test_counts_step_up_at_each_reach_time():
    counts = goal_side_counts(np.array([1.0, 2.0, np.nan]), np.array([0.0, 1.0, 1.5, 2.0, 8.0]))
    assert counts.tolist() == [0, 1, 1, 2, 2]
