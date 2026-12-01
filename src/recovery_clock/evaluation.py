import pandas as pd

from recovery_clock.statistics import match_bootstrap_mean

BOUND_COLUMNS = {
    "envelope": "envelope_time",
    "top_speed": "top_speed_time",
    "constant_speed": "constant_speed_time",
    "time_to_intercept": "time_to_intercept_time",
}
TIME_TOLERANCE = 1e-9
MINIMUM_RECORDS_PER_HALF = 3


def achieved_recoveries(records: pd.DataFrame) -> pd.DataFrame:
    has_actual = records["actual_time"].notna()
    return records.loc[has_actual].copy()


def bound_time_or_window(records: pd.DataFrame, bound_column: str) -> pd.Series:
    unreachable_time = records["window_seconds"] + 1.0
    return records[bound_column].fillna(unreachable_time)


def add_slack_columns(achieved: pd.DataFrame) -> pd.DataFrame:
    for method_name, bound_column in BOUND_COLUMNS.items():
        bound_time = bound_time_or_window(achieved, bound_column)
        slack = achieved["actual_time"] - bound_time
        achieved[f"{method_name}_slack"] = slack
        achieved[f"{method_name}_violation"] = (slack < -TIME_TOLERANCE).astype(float)
    return achieved


def method_summary(achieved: pd.DataFrame) -> dict[str, dict]:
    summary = {}
    for method_name in BOUND_COLUMNS:
        violation = match_bootstrap_mean(achieved[f"{method_name}_violation"], achieved["match_id"])
        slack = match_bootstrap_mean(achieved[f"{method_name}_slack"], achieved["match_id"])
        summary[method_name] = {"violation_rate": violation, "mean_slack_seconds": slack}
    return summary


def paired_tightness(achieved: pd.DataFrame, rival_name: str) -> dict[str, float]:
    rival_slack = achieved[f"{rival_name}_slack"]
    envelope_slack = achieved["envelope_slack"]
    slack_difference = rival_slack - envelope_slack
    return match_bootstrap_mean(slack_difference, achieved["match_id"])


def dominance_check(records: pd.DataFrame) -> dict[str, int]:
    both_defined = records["envelope_time"].notna() & records["top_speed_time"].notna()
    compared = records.loc[both_defined]
    envelope_earlier = compared["envelope_time"] < compared["top_speed_time"] - TIME_TOLERANCE
    return {
        "records_compared": len(compared),
        "envelope_earlier_than_top_speed_bound": int(envelope_earlier.sum()),
    }


def seen_at_both(records: pd.DataFrame) -> pd.Series:
    return records["seen_at_loss"].astype(bool) & records["seen_at_end"].astype(bool)


def seen_split(achieved: pd.DataFrame) -> dict[str, dict]:
    seen = seen_at_both(achieved)
    split = {}
    for group_name, group_mask in {"seen": seen, "guessed": ~seen}.items():
        group = achieved.loc[group_mask]
        split[group_name] = {
            "n": len(group),
            "envelope_violation_rate": float(group["envelope_violation"].mean())
            if len(group)
            else float("nan"),
            "constant_speed_violation_rate": float(group["constant_speed_violation"].mean())
            if len(group)
            else float("nan"),
        }
    return split


def recovery_debt(records: pd.DataFrame) -> pd.DataFrame:
    is_feasible = records["envelope_time"].notna()
    feasible = records.loc[is_feasible].copy()
    reached_or_window = feasible["actual_time"].fillna(feasible["window_seconds"])
    feasible["debt_seconds"] = reached_or_window - feasible["envelope_time"]
    feasible["never_recovered"] = feasible["actual_time"].isna()
    return feasible
