import pandas as pd

from recovery_clock.evaluation import (
    MINIMUM_RECORDS_PER_HALF,
    achieved_recoveries,
    add_slack_columns,
    dominance_check,
    feasible_recoveries,
    method_summary,
    paired_tightness,
    seen_split,
)
from recovery_clock.record_measures import seen_at_both
from recovery_clock.statistics import match_bootstrap_mean, unit_bootstrap_correlation
from recovery_clock.team_clock import kth_recovery_time

TEAM_CLOCK_DEFENDER_COUNT = 3


def debt_summary(feasible: pd.DataFrame) -> dict:
    never_recovered = feasible["never_recovered"].astype(float)
    team_debt = feasible.groupby(["match_id", "team_id"])["debt_seconds"].mean()
    return {
        "feasible_recoveries": len(feasible),
        "mean_debt_seconds": match_bootstrap_mean(feasible["debt_seconds"], feasible["match_id"]),
        "share_feasible_never_recovered": match_bootstrap_mean(never_recovered, feasible["match_id"]),
        "team_match_mean_debt_spread_seconds": float(team_debt.std()),
    }


def split_half_reliability(feasible: pd.DataFrame) -> dict:
    half_groups = feasible.groupby(["match_id", "player_id", "period"])["debt_seconds"]
    half_means = half_groups.agg(["mean", "count"]).reset_index()
    enough_records = half_means["count"] >= MINIMUM_RECORDS_PER_HALF
    usable_halves = half_means.loc[enough_records]
    wide_halves = usable_halves.pivot_table(index=["match_id", "player_id"], columns="period", values="mean")
    paired_halves = wide_halves.dropna()
    if len(paired_halves) < 3 or not {1, 2}.issubset(paired_halves.columns):
        return {"r": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "n": len(paired_halves)}
    first_half = paired_halves[1].to_numpy()
    second_half = paired_halves[2].to_numpy()
    return unit_bootstrap_correlation(first_half, second_half)


def loss_team_clock(loss_records: pd.DataFrame) -> pd.Series:
    possible_time = kth_recovery_time(loss_records["envelope_time"].to_numpy(), TEAM_CLOCK_DEFENDER_COUNT)
    actual_time = kth_recovery_time(loss_records["actual_time"].to_numpy(), TEAM_CLOCK_DEFENDER_COUNT)
    return pd.Series({"possible_time": possible_time, "actual_time": actual_time})


def team_clock_summary(records: pd.DataFrame) -> dict:
    grouped_losses = records.groupby(["match_id", "loss_frame"])[["envelope_time", "actual_time"]]
    clocks = grouped_losses.apply(loss_team_clock).reset_index()
    feasible = clocks.loc[clocks["possible_time"].notna()].copy()
    reached = feasible.loc[feasible["actual_time"].notna()].copy()
    reached["gap_seconds"] = reached["actual_time"] - reached["possible_time"]
    breaches = int((reached["gap_seconds"] < 0).sum())
    never_reached = feasible["actual_time"].isna().astype(float)
    return {
        "defender_count": TEAM_CLOCK_DEFENDER_COUNT,
        "losses_where_feasible": len(feasible),
        "order_statistic_breaches": breaches,
        "mean_gap_seconds_when_reached": match_bootstrap_mean(reached["gap_seconds"], reached["match_id"]),
        "share_never_reached": match_bootstrap_mean(never_reached, feasible["match_id"]),
        "defender_records": len(records),
        "guessed_defender_records": int((~seen_at_both(records)).sum()),
    }


def records_per_match(records: pd.DataFrame, achieved: pd.DataFrame) -> dict[str, dict[str, int]]:
    record_counts = records.groupby("match_id").size()
    achieved_counts = achieved.groupby("match_id").size()
    return {
        str(match_id): {
            "records": int(record_counts[match_id]),
            "achieved": int(achieved_counts.get(match_id, 0)),
        }
        for match_id in record_counts.index
    }


def build_evidence(records: pd.DataFrame) -> dict:
    achieved = achieved_recoveries(records)
    achieved = add_slack_columns(achieved)
    feasible = feasible_recoveries(records)
    return {
        "matches": int(records["match_id"].nunique()),
        "defender_loss_records": len(records),
        "achieved_recoveries": len(achieved),
        "methods": method_summary(achieved),
        "paired_slack_gain_vs_constant_speed": paired_tightness(achieved, "constant_speed"),
        "paired_slack_gain_vs_top_speed_bound": paired_tightness(achieved, "top_speed"),
        "paired_slack_gain_vs_time_to_intercept": paired_tightness(achieved, "time_to_intercept"),
        "dominance_property_on_data": dominance_check(records),
        "seen_split": seen_split(achieved),
        "recovery_debt": debt_summary(feasible),
        "team_clock": team_clock_summary(records),
        "player_debt_split_half_reliability": split_half_reliability(feasible),
        "per_match_counts": records_per_match(records, achieved),
    }
