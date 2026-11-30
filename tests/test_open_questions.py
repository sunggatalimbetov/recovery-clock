import numpy as np
import pandas as pd

from recovery_clock.open_questions import (
    BOOTSTRAP_DRAW_CAP,
    BOOTSTRAP_VALID_TARGET,
    cluster_bootstrap,
    fit_logistic,
    intraclass_correlation,
    missed_recoveries,
)


def test_intraclass_correlation_matches_a_hand_computed_example():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    groups = np.array(["a", "a", "b", "b", "c", "c"])
    assert abs(intraclass_correlation(values, groups) - 7.5 / 8.5) < 1e-12


def test_logistic_fit_recovers_known_coefficients():
    generator = np.random.default_rng(7)
    feature = generator.normal(size=20000)
    probability = 1 / (1 + np.exp(-(-1.0 + 0.8 * feature)))
    outcome = (generator.random(20000) < probability).astype(float)
    coefficients = fit_logistic(feature[:, None], outcome)
    assert coefficients is not None
    assert abs(coefficients[0] + 1.0) < 0.1
    assert abs(coefficients[1] - 0.8) < 0.1


def test_logistic_fit_fails_on_separated_data():
    feature = np.array([[0.0], [1.0], [2.0], [3.0]])
    outcome = np.array([0.0, 0.0, 1.0, 1.0])
    assert fit_logistic(feature, outcome) is None


def test_bootstrap_keeps_the_registered_number_of_valid_draws():
    result = cluster_bootstrap(["m1", "m2", "m3"], lambda sample: float(len(set(sample))), seed=1)
    assert len(result["values"]) == BOOTSTRAP_VALID_TARGET
    assert not result["void"]


def test_bootstrap_is_void_when_every_draw_fails():
    result = cluster_bootstrap(["m1", "m2"], lambda sample: None, seed=1)
    assert result["void"]
    assert result["total_draws"] == BOOTSTRAP_DRAW_CAP
    assert result["failed_draws"] == BOOTSTRAP_DRAW_CAP


def test_missed_recoveries_count_only_strictly_after_three_seconds():
    records = pd.DataFrame(
        {
            "loss_frame": [5, 5, 5, 5, 5],
            "envelope_time": [2.0, 3.0, 3.0, 1.0, 4.0],
            "actual_time": [3.0, 3.5, np.nan, 2.0, np.nan],
        }
    )
    assert missed_recoveries(records).to_dict() == {5: 2}
