from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd

from recovery_clock.record_measures import could_be_back_by, was_back_by

PREREGISTERED_SEED = 20261201
BOOTSTRAP_VALID_TARGET = 2000
BOOTSTRAP_DRAW_CAP = 2100
EARLY_SECONDS = 3.0
NEWTON_TOLERANCE = 1e-8
NEWTON_MAX_ITERATIONS = 100
MINIMUM_RECORDS_PER_PLAYER_MATCH = 5
MINIMUM_MATCHES_PER_PLAYER = 2


def with_intercept(features: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(features)), features])


def logistic_probabilities(features: np.ndarray, coefficients: np.ndarray) -> np.ndarray:
    linear_predictor = with_intercept(features) @ coefficients
    return 1 / (1 + np.exp(-linear_predictor))


def fit_logistic(features: np.ndarray, outcomes: np.ndarray) -> np.ndarray | None:
    design = with_intercept(features)
    coefficients = np.zeros(design.shape[1])
    for _ in range(NEWTON_MAX_ITERATIONS):
        probabilities = 1 / (1 + np.exp(-(design @ coefficients)))
        gradient = design.T @ (outcomes - probabilities)
        hessian_weights = (probabilities * (1 - probabilities))[:, None]
        hessian = design.T @ (design * hessian_weights)
        try:
            step = np.linalg.solve(hessian, gradient)
        except np.linalg.LinAlgError:
            return None
        coefficients = coefficients + step
        if np.max(np.abs(step)) < NEWTON_TOLERANCE:
            return coefficients
    return None


def log_loss(outcomes: np.ndarray, probabilities: np.ndarray) -> float:
    clipped = np.clip(probabilities, 1e-15, 1 - 1e-15)
    return float(-np.mean(outcomes * np.log(clipped) + (1 - outcomes) * np.log(1 - clipped)))


def area_under_curve(outcomes: np.ndarray, scores: np.ndarray) -> float:
    ranks = pd.Series(scores).rank().to_numpy()
    positive_count = outcomes.sum()
    negative_count = len(outcomes) - positive_count
    positive_rank_sum = ranks[outcomes == 1].sum()
    positive_rank_excess = positive_rank_sum - positive_count * (positive_count + 1) / 2
    return float(positive_rank_excess / (positive_count * negative_count))


def intraclass_correlation(values: np.ndarray, groups: np.ndarray) -> float:
    table = pd.DataFrame({"value": values, "group": groups})
    group_sizes = table.groupby("group")["value"].size()
    group_means = table.groupby("group")["value"].mean()
    group_count = len(group_sizes)
    total_count = len(table)
    grand_mean = table["value"].mean()
    between_sum = float((group_sizes * (group_means - grand_mean) ** 2).sum())
    within_sum = float(((table["value"] - table["group"].map(group_means)) ** 2).sum())
    mean_square_between = between_sum / (group_count - 1)
    mean_square_within = within_sum / (total_count - group_count)
    squared_size_sum = float(np.sum(group_sizes.to_numpy() ** 2))
    typical_size = (total_count - squared_size_sum / total_count) / (group_count - 1)
    numerator = mean_square_between - mean_square_within
    return numerator / (mean_square_between + (typical_size - 1) * mean_square_within)


def cluster_bootstrap(
    cluster_ids: Sequence,
    statistic: Callable[[list], float | None],
    seed: int = PREREGISTERED_SEED,
) -> dict:
    generator = np.random.default_rng(seed)
    clusters = list(cluster_ids)
    values = []
    total_draws = 0
    while len(values) < BOOTSTRAP_VALID_TARGET and total_draws < BOOTSTRAP_DRAW_CAP:
        total_draws += 1
        value = statistic(draw_clusters(generator, clusters))
        if value is not None:
            values.append(value)
    return bootstrap_report(values, total_draws)


def draw_clusters(generator: np.random.Generator, clusters: list) -> list:
    drawn_positions = generator.integers(0, len(clusters), size=len(clusters))
    return [clusters[position] for position in drawn_positions]


def bootstrap_report(values: list, total_draws: int) -> dict:
    return {
        "values": values,
        "total_draws": total_draws,
        "failed_draws": total_draws - len(values),
        "void": len(values) < BOOTSTRAP_VALID_TARGET,
    }


def percentile_interval(values: Sequence[float]) -> tuple[float, float]:
    lower, upper = np.percentile(values, [2.5, 97.5])
    return float(lower), float(upper)


def missed_recoveries(records: pd.DataFrame) -> pd.Series:
    could_be_back_early = could_be_back_by(records, EARLY_SECONDS)
    was_back_early = was_back_by(records, EARLY_SECONDS)
    missed = could_be_back_early & ~was_back_early
    return missed.groupby(records["loss_frame"]).sum().astype(int)


def least_squares_residuals(features: pd.DataFrame, outcomes: pd.Series) -> pd.Series:
    design = with_intercept(features.to_numpy(dtype=float))
    coefficients, *_ = np.linalg.lstsq(design, outcomes.to_numpy(dtype=float), rcond=None)
    fitted = design @ coefficients
    return outcomes - fitted
