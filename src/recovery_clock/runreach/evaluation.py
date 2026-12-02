import numpy as np
import pandas as pd

from recovery_clock.match_model import MatchTracking
from recovery_clock.runreach.lens import RunReachSettings
from recovery_clock.runreach.rivals import rival_run_fields
from recovery_clock.runreach.verdicts import (
    COACHABLE,
    FRAMES_OUT_OF_RANGE,
    TRACKED,
    UNREACHABLE,
    OffBallRun,
    SmoothedTracking2D,
    build_run_moment,
    dropped_run_row,
    evaluated_run_row,
    frame_indices,
    smooth_match_2d,
)
from recovery_clock.statistics import match_bootstrap_mean


def empty_rival_fields() -> dict:
    return {
        "speed_disc_pairs_inside": 0,
        "drift_disc_pairs_inside": 0,
        "unravel_pairs_inside": 0,
        "speed_disc_unreachable": False,
        "drift_disc_unreachable": False,
        "unravel_unreachable": False,
        "monotonicity_breaches": 0,
    }


def dropped_evaluation_row(match_id: str, run: OffBallRun, horizon_seconds: float, drop_reason: str) -> dict:
    row = dropped_run_row(match_id, run, horizon_seconds, drop_reason)
    rivals = empty_rival_fields()
    row.update(rivals)
    return row


def single_evaluation_row(
    tracking: SmoothedTracking2D,
    run: OffBallRun,
    player_top_speeds: dict[int, float],
    settings: RunReachSettings,
) -> dict:
    match = tracking.match
    indices = frame_indices(match, run)
    if indices is None:
        return dropped_evaluation_row(match.match_id, run, np.nan, FRAMES_OUT_OF_RANGE)
    horizon_seconds = (indices[1] - indices[0]) / match.frame_rate
    moment_or_reason = build_run_moment(tracking, run, indices, player_top_speeds, settings)
    if isinstance(moment_or_reason, str):
        return dropped_evaluation_row(match.match_id, run, horizon_seconds, moment_or_reason)
    row = evaluated_run_row(match.match_id, run, moment_or_reason, settings)
    rivals = rival_run_fields(moment_or_reason, settings)
    row.update(rivals)
    return row


def match_run_evaluation_rows(
    match: MatchTracking,
    runs: list[OffBallRun],
    settings: RunReachSettings | None = None,
    player_top_speeds: dict[int, float] | None = None,
) -> pd.DataFrame:
    active_settings = settings or RunReachSettings()
    tracking = smooth_match_2d(match, active_settings)
    known_speeds = player_top_speeds or {}
    rows = [single_evaluation_row(tracking, run, known_speeds, active_settings) for run in runs]
    return pd.DataFrame(rows)


def bootstrap_or_empty(values: pd.Series, match_ids: pd.Series) -> dict[str, float]:
    if values.empty:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "n": 0}
    return match_bootstrap_mean(values, match_ids)


def soundness_summary(kept: pd.DataFrame) -> dict:
    total_pairs = int(kept["defender_pairs"].sum())
    ours_inside = int(kept["pairs_inside_lens"].sum())
    speed_inside = int(kept["speed_disc_pairs_inside"].sum())
    drift_inside = int(kept["drift_disc_pairs_inside"].sum())
    unravel_inside = int(kept["unravel_pairs_inside"].sum())
    run_sound = (kept["pairs_inside_lens"] == kept["defender_pairs"]).astype(float)
    tracked = kept.loc[kept["verdict"] == TRACKED]
    tracked_reachable = (tracked["best_defender_id"].notna()).astype(float)
    return {
        "defender_pairs": total_pairs,
        "ours_pair_soundness": ours_inside / total_pairs if total_pairs else float("nan"),
        "ours_pair_violation_rate": 1.0 - (ours_inside / total_pairs) if total_pairs else float("nan"),
        "speed_disc_pair_soundness": speed_inside / total_pairs if total_pairs else float("nan"),
        "drift_disc_pair_soundness": drift_inside / total_pairs if total_pairs else float("nan"),
        "unravel_pair_soundness": unravel_inside / total_pairs if total_pairs else float("nan"),
        "ours_run_soundness": bootstrap_or_empty(run_sound, kept["match_id"]),
        "tracked_run_soundness": bootstrap_or_empty(tracked_reachable, tracked["match_id"]),
    }


def unreachable_summary(kept: pd.DataFrame) -> dict:
    free = kept.loc[kept["verdict"] != TRACKED]
    ours = (free["verdict"] == UNREACHABLE).astype(float)
    speed = free["speed_disc_unreachable"].astype(float)
    drift = free["drift_disc_unreachable"].astype(float)
    unravel = free["unravel_unreachable"].astype(float)
    match_ids = free["match_id"]
    return {
        "free_runs": len(free),
        "ours": bootstrap_or_empty(ours, match_ids),
        "speed_disc": bootstrap_or_empty(speed, match_ids),
        "drift_disc": bootstrap_or_empty(drift, match_ids),
        "unravel": bootstrap_or_empty(unravel, match_ids),
        "paired_gain_vs_speed_disc": bootstrap_or_empty(ours - speed, match_ids),
        "paired_gain_vs_drift_disc": bootstrap_or_empty(ours - drift, match_ids),
        "paired_gain_vs_unravel": bootstrap_or_empty(ours - unravel, match_ids),
    }


def nearest_defender_summary(kept: pd.DataFrame) -> dict:
    coachable = kept.loc[kept["verdict"] == COACHABLE]
    differs = (coachable["nearest_start_defender_id"] != coachable["best_defender_id"]).astype(float)
    nearest_cannot_reach = coachable["nearest_start_budget"].isna().astype(float)
    both_reach = coachable.loc[coachable["nearest_start_budget"].notna()]
    budget_gain = both_reach["reaction_budget"] - both_reach["nearest_start_budget"]
    return {
        "coachable_runs": len(coachable),
        "nearest_not_best_placed": bootstrap_or_empty(differs, coachable["match_id"]),
        "nearest_cannot_reach": bootstrap_or_empty(nearest_cannot_reach, coachable["match_id"]),
        "paired_budget_gain_when_both_reach": bootstrap_or_empty(budget_gain, both_reach["match_id"]),
    }


def property_checks_summary(kept: pd.DataFrame, reach_distance: float) -> dict:
    ours_unreachable = kept["best_reach_gap"] > reach_distance
    speed_dominance = kept["speed_disc_unreachable"] & ~ours_unreachable
    drift_dominance = kept["drift_disc_unreachable"] & ~ours_unreachable
    return {
        "monotonicity_breaches": int(kept["monotonicity_breaches"].sum()),
        "dominance_vs_speed_disc_breaches": int(speed_dominance.sum()),
        "dominance_vs_drift_disc_breaches": int(drift_dominance.sum()),
    }


def summarize_runreach_subset(kept: pd.DataFrame, reach_distance: float = 3.0) -> dict:
    tracked_count = int((kept["verdict"] == TRACKED).sum())
    unreachable_count = int((kept["verdict"] == UNREACHABLE).sum())
    coachable_count = int((kept["verdict"] == COACHABLE).sum())
    return {
        "runs_judged": len(kept),
        "verdict_counts": {
            TRACKED: tracked_count,
            UNREACHABLE: unreachable_count,
            COACHABLE: coachable_count,
        },
        "soundness": soundness_summary(kept),
        "unreachable_of_free": unreachable_summary(kept),
        "nearest_defender_baseline": nearest_defender_summary(kept),
        "property_checks": property_checks_summary(kept, reach_distance),
    }


def build_runreach_evidence(rows: pd.DataFrame, reach_distance: float = 3.0) -> dict:
    kept = rows.loc[rows["drop_reason"].isna()]
    dropped = rows.loc[rows["drop_reason"].notna()]
    drop_counts = dropped["drop_reason"].value_counts().to_dict()
    drop_reasons = {str(reason): int(count) for reason, count in drop_counts.items()}
    longer_horizon = kept.loc[kept["horizon_seconds"] >= 1.0]
    all_seen = kept.loc[kept["all_defenders_seen_at_start"] & kept["runner_seen_at_start"]]
    focal_seen = kept.loc[kept["seen_at_start"] & kept["seen_at_end"]]
    return {
        "matches": int(rows["match_id"].nunique()) if not rows.empty else 0,
        "total_runs": len(rows),
        "runs_judged": len(kept),
        "runs_dropped": len(dropped),
        "drop_reasons": drop_reasons,
        "headline": summarize_runreach_subset(kept, reach_distance),
        "horizon_at_least_1s": summarize_runreach_subset(longer_horizon, reach_distance),
        "all_seen_at_start": summarize_runreach_subset(all_seen, reach_distance),
        "seen_at_both": summarize_runreach_subset(focal_seen, reach_distance),
    }
