import numpy as np
import pandas as pd

from recovery_clock.evaluation import add_slack_columns


def one_achieved_recovery(envelope_time: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": [1],
            "actual_time": [2.0],
            "window_seconds": [8.0],
            "envelope_time": [envelope_time],
            "top_speed_time": [1.0],
            "constant_speed_time": [1.0],
            "time_to_intercept_time": [1.0],
        }
    )


def test_an_achieved_recovery_with_no_possible_time_counts_as_a_violation():
    achieved = add_slack_columns(one_achieved_recovery(np.nan))
    assert achieved["envelope_violation"].iloc[0] == 1.0


def test_an_achieved_recovery_after_its_possible_time_is_not_a_violation():
    achieved = add_slack_columns(one_achieved_recovery(1.5))
    assert achieved["envelope_violation"].iloc[0] == 0.0
