import numpy as np
import pandas as pd

from recovery_clock.record_measures import (
    could_be_back_by,
    could_be_back_count,
    could_be_back_counts,
    recovery_debt,
    seen_at_both,
    was_back_by,
    was_back_count,
    was_back_counts,
)


def four_records() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "envelope_time": [1.0, 2.0, np.nan, 3.0],
            "actual_time": [1.5, np.nan, np.nan, 3.0],
            "window_seconds": [8.0, 6.0, 7.0, 5.0],
            "seen_at_loss": [True, True, False, True],
            "seen_at_end": [True, False, True, True],
        }
    )


def test_recovery_debt_is_the_actual_time_or_the_window_end_minus_the_possible_time():
    debt = recovery_debt(four_records())
    assert debt.iloc[:2].tolist() == [0.5, 4.0]
    assert np.isnan(debt.iloc[2])
    assert debt.iloc[3] == 0.0


def test_seen_at_both_needs_the_defender_seen_at_the_loss_and_at_the_end():
    assert seen_at_both(four_records()).tolist() == [True, False, False, True]


def test_a_missing_time_never_counts_as_back():
    records = four_records()
    assert could_be_back_by(records, 8.0).tolist() == [True, True, False, True]
    assert was_back_by(records, 8.0).tolist() == [True, False, False, True]


def test_back_by_a_time_includes_a_time_equal_to_it():
    records = four_records()
    assert could_be_back_count(records, 2.0) == 2
    assert was_back_count(records, 1.5) == 1
    assert was_back_count(records, 1.4) == 0


def test_counts_by_each_time_step_up_at_each_time():
    records = four_records()
    elapsed_seconds = np.array([0.0, 1.0, 2.5, 3.0])
    assert could_be_back_counts(records, elapsed_seconds).tolist() == [0, 1, 2, 3]
    assert was_back_counts(records, elapsed_seconds).tolist() == [0, 0, 1, 2]
