import numpy as np
import pandas as pd

BOOTSTRAP_REPETITIONS = 2000
BOOTSTRAP_SEED = 20261130


def match_bootstrap_mean(values: pd.Series, match_ids: pd.Series) -> dict[str, float]:
    match_sums = values.groupby(match_ids).sum()
    match_counts = values.groupby(match_ids).count()
    generator = np.random.default_rng(BOOTSTRAP_SEED)
    match_count = len(match_sums)
    sampled_matches = generator.integers(0, match_count, size=(BOOTSTRAP_REPETITIONS, match_count))
    sampled_sums = match_sums.to_numpy()[sampled_matches].sum(axis=1)
    sampled_counts = match_counts.to_numpy()[sampled_matches].sum(axis=1)
    sampled_means = sampled_sums / sampled_counts
    lower, upper = np.percentile(sampled_means, [2.5, 97.5])
    point_estimate = values.mean()
    return {
        "mean": float(point_estimate),
        "ci_low": float(lower),
        "ci_high": float(upper),
        "n": int(values.count()),
    }


def pearson_correlation(first_values: np.ndarray, second_values: np.ndarray) -> float:
    correlation_matrix = np.corrcoef(first_values, second_values)
    return float(correlation_matrix[0, 1])


def unit_bootstrap_correlation(first_values: np.ndarray, second_values: np.ndarray) -> dict[str, float]:
    generator = np.random.default_rng(BOOTSTRAP_SEED)
    unit_count = len(first_values)
    sampled_units = generator.integers(0, unit_count, size=(BOOTSTRAP_REPETITIONS, unit_count))
    sampled_correlations = [
        pearson_correlation(first_values[sample], second_values[sample]) for sample in sampled_units
    ]
    lower, upper = np.nanpercentile(sampled_correlations, [2.5, 97.5])
    point_estimate = pearson_correlation(first_values, second_values)
    return {"r": point_estimate, "ci_low": float(lower), "ci_high": float(upper), "n": unit_count}
