import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from recovery_clock.evaluation import seen_at_both
from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings
from recovery_clock.open_questions import (
    MINIMUM_MATCHES_PER_PLAYER,
    MINIMUM_RECORDS_PER_PLAYER_MATCH,
    area_under_curve,
    cluster_bootstrap,
    fit_logistic,
    intraclass_correlation,
    least_squares_residuals,
    log_loss,
    logistic_probabilities,
    missed_recoveries,
    percentile_interval,
)
from recovery_clock.recovery import match_recovery_records, window_frame_range
from recovery_clock.skillcorner_adapter import (
    PossessionTimeline,
    attack_signs,
    block_depth_at_loss,
    discover_match_directories,
    find_possession_losses,
    first_danger,
    load_match_tracking,
    pitch_half_dimensions,
    player_role_groups,
    possession_shares,
    possession_timeline,
    read_dynamic_events,
)

MINIMUM_UNIT_WINDOW_SECONDS = 3.0
BASELINE_COLUMNS = ["distance_to_goal_line", "lateral_position", "upfield_count"]
TEST_COLUMNS = [*BASELINE_COLUMNS, "missed_recoveries"]
REFERENCE_ROLE_GROUP = "centre back"


@dataclass(frozen=True)
class MatchInputs:
    match: MatchTracking
    timeline: PossessionTimeline
    records: pd.DataFrame
    signs: dict[tuple[int, int], float]
    half_length: float


def window_exclusion_reason(match: MatchTracking, frame_range: tuple[int, int]) -> str | None:
    start_index, end_index = frame_range
    window_seconds = (end_index - start_index) / match.frame_rate
    if window_seconds < MINIMUM_UNIT_WINDOW_SECONDS:
        return "window under 3 s"
    ball_x = float(match.ball_x[start_index])
    ball_y = float(match.ball_y[start_index])
    if np.isnan(ball_x) or np.isnan(ball_y):
        return "dropped by the code: ball missing at the loss"
    return None


def unit_row(inputs: MatchInputs, loss: PossessionLoss, attack_sign: float, start_index: int) -> dict:
    match = inputs.match
    records = inputs.records
    ball_x = float(match.ball_x[start_index])
    ball_y = float(match.ball_y[start_index])
    loss_records = records.loc[records["loss_frame"] == loss.frame_number] if len(records) else records
    missed = missed_recoveries(loss_records).get(loss.frame_number, 0) if len(loss_records) else 0
    guessed = int((~seen_at_both(loss_records)).sum()) if len(loss_records) else 0
    danger = first_danger(inputs.timeline, loss, match.frame_rate)
    return {
        "status": "unit",
        "match_id": match.match_id,
        "distance_to_goal_line": inputs.half_length - (-attack_sign * ball_x),
        "lateral_position": abs(ball_y),
        "upfield_count": len(loss_records),
        "missed_recoveries": int(missed),
        "guessed_records": guessed,
        "danger": float(danger is not None),
    }


def loss_unit(inputs: MatchInputs, loss: PossessionLoss, settings: RecoverySettings) -> dict:
    attack_sign = inputs.signs.get((loss.period, loss.losing_team_id))
    frame_range = window_frame_range(inputs.match, loss, settings)
    if attack_sign is None:
        return {"status": "dropped by the code: no attack side"}
    if frame_range is None:
        return {"status": "dropped by the code: window under 2 s"}
    status = window_exclusion_reason(inputs.match, frame_range)
    if status is not None:
        return {"status": status}
    return unit_row(inputs, loss, attack_sign, frame_range[0])


def question_one_units(data_directory: Path, settings: RecoverySettings) -> pd.DataFrame:
    rows = []
    for match_directory in discover_match_directories(data_directory):
        match = load_match_tracking(match_directory)
        events = read_dynamic_events(match_directory)
        timeline = possession_timeline(events)
        losses = find_possession_losses(timeline)
        signs = attack_signs(timeline)
        records = match_recovery_records(match, losses, signs, settings)
        half_length, _ = pitch_half_dimensions(match_directory)
        inputs = MatchInputs(match, timeline, records, signs, half_length)
        rows.extend(loss_unit(inputs, loss, settings) for loss in losses)
    return pd.DataFrame(rows)


def debt_odds_ratio(units: pd.DataFrame) -> float | None:
    if units["danger"].sum() == 0 or units["missed_recoveries"].nunique() < 2:
        return None
    coefficients = fit_logistic(units[TEST_COLUMNS].to_numpy(dtype=float), units["danger"].to_numpy())
    if coefficients is None:
        return None
    return float(np.exp(coefficients[-1]))


def leave_one_match_out(units: pd.DataFrame, columns: list[str]) -> dict[str, float]:
    predictions = pd.Series(np.nan, index=units.index)
    for match_id in units["match_id"].unique():
        held_out = units["match_id"] == match_id
        training = units.loc[~held_out]
        coefficients = fit_logistic(training[columns].to_numpy(dtype=float), training["danger"].to_numpy())
        if coefficients is not None:
            held_out_features = units.loc[held_out, columns].to_numpy(dtype=float)
            predictions.loc[held_out] = logistic_probabilities(held_out_features, coefficients)
    predicted = predictions.notna()
    outcomes = units.loc[predicted, "danger"].to_numpy()
    probabilities = predictions.loc[predicted].to_numpy()
    return {"auc": area_under_curve(outcomes, probabilities), "log_loss": log_loss(outcomes, probabilities)}


def debt_verdict(units: pd.DataFrame, match_ids: list[str]) -> dict:
    units_by_match = {match_id: units.loc[units["match_id"] == match_id] for match_id in match_ids}
    odds_ratio = debt_odds_ratio(units)
    bootstrap = cluster_bootstrap(
        match_ids, lambda drawn: debt_odds_ratio(pd.concat([units_by_match[match_id] for match_id in drawn]))
    )
    interval = (float("nan"), float("nan")) if bootstrap["void"] else percentile_interval(bootstrap["values"])
    passed = not bootstrap["void"] and odds_ratio is not None and odds_ratio > 1 and interval[0] > 1
    return {
        "odds_ratio": odds_ratio,
        "interval": interval,
        "failed_draws": bootstrap["failed_draws"],
        "total_draws": bootstrap["total_draws"],
        "void": bootstrap["void"],
        "passed": bool(passed),
    }


def answer_question_one(data_directory: Path, settings: RecoverySettings) -> dict:
    all_losses = question_one_units(data_directory, settings)
    units = all_losses.loc[all_losses["status"] == "unit"].reset_index(drop=True)
    match_ids = sorted(units["match_id"].unique())
    verdict = debt_verdict(units, match_ids)
    return {
        "matches": len(match_ids),
        "loss_status_counts": all_losses["status"].value_counts().to_dict(),
        "units": len(units),
        "danger_units": int(units["danger"].sum()),
        "guessed_record_share": float(units["guessed_records"].sum() / max(units["upfield_count"].sum(), 1)),
        **verdict,
        "baseline_leave_one_match_out": leave_one_match_out(units, BASELINE_COLUMNS),
        "test_leave_one_match_out": leave_one_match_out(units, TEST_COLUMNS),
    }


def match_player_records(match_directory: Path, settings: RecoverySettings) -> pd.DataFrame:
    match = load_match_tracking(match_directory)
    events = read_dynamic_events(match_directory)
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    signs = attack_signs(timeline)
    records = match_recovery_records(match, losses, signs, settings)
    if records.empty:
        return records
    depths = {loss.frame_number: block_depth_at_loss(timeline, loss) for loss in losses}
    shares = possession_shares(timeline)
    roles = player_role_groups(match_directory)
    records["block_depth"] = records["loss_frame"].map(depths)
    records["possession_share"] = records["team_id"].map(shares)
    records["role_group"] = records["player_id"].map(roles)
    return records


def question_two_records(data_directory: Path, settings: RecoverySettings) -> tuple[pd.DataFrame, dict]:
    tables = [match_player_records(path, settings) for path in discover_match_directories(data_directory)]
    records = pd.concat(tables, ignore_index=True)
    feasible = records["envelope_time"].notna() & (records["envelope_time"] <= records["window_seconds"])
    kept = records.loc[feasible & seen_at_both(records)].copy()
    actual_or_end = kept["actual_time"].fillna(kept["window_seconds"])
    kept["debt"] = np.minimum(actual_or_end, kept["window_seconds"]) - kept["envelope_time"]
    control_columns = ["role_group", "required_start", "block_depth", "possession_share"]
    complete = kept[control_columns].notna().all(axis=1)
    counts = {
        "records": len(records),
        "feasible_seen_at_both": len(kept),
        "dropped_for_missing_controls": int((~complete).sum()),
        "dropped_for_excluded_role": int(kept["role_group"].isna().sum()),
    }
    return kept.loc[complete].reset_index(drop=True), counts


def controlled_debt(records: pd.DataFrame) -> pd.Series:
    role_dummies = pd.get_dummies(records["role_group"], dtype=float)
    role_dummies = role_dummies.drop(columns=[REFERENCE_ROLE_GROUP], errors="ignore")
    numeric_controls = records[["required_start", "block_depth", "possession_share"]]
    controls = pd.concat([role_dummies, numeric_controls], axis=1)
    return least_squares_residuals(controls, records["debt"])


def qualifying_player_matches(records: pd.DataFrame) -> pd.DataFrame:
    grouped = records.groupby(["player_id", "match_id"])["controlled_debt"]
    player_matches = grouped.agg(["mean", "size"]).reset_index()
    enough_records = player_matches.loc[player_matches["size"] >= MINIMUM_RECORDS_PER_PLAYER_MATCH]
    matches_per_player = enough_records.groupby("player_id")["match_id"].transform("size")
    return enough_records.loc[matches_per_player >= MINIMUM_MATCHES_PER_PLAYER].reset_index(drop=True)


def bootstrap_correlation(player_matches: pd.DataFrame, drawn_players: list) -> float | None:
    if len(set(drawn_players)) < 2:
        return None
    by_player = {
        player: player_matches.loc[player_matches["player_id"] == player, "mean"].to_numpy()
        for player in set(drawn_players)
    }
    values = np.concatenate([by_player[player] for player in drawn_players])
    group_labels = [
        np.full(len(by_player[player]), position) for position, player in enumerate(drawn_players)
    ]
    groups = np.concatenate(group_labels)
    return intraclass_correlation(values, groups)


def answer_question_two(data_directory: Path, settings: RecoverySettings, counts_only: bool) -> dict:
    records, counts = question_two_records(data_directory, settings)
    records["controlled_debt"] = controlled_debt(records)
    player_matches = qualifying_player_matches(records)
    counts["player_matches_entering"] = len(player_matches)
    counts["players_entering"] = int(player_matches["player_id"].nunique())
    if counts_only:
        return counts
    players = sorted(player_matches["player_id"].unique())
    player_means = player_matches["mean"].to_numpy()
    correlation = intraclass_correlation(player_means, player_matches["player_id"].to_numpy())
    bootstrap = cluster_bootstrap(players, lambda drawn: bootstrap_correlation(player_matches, drawn))
    interval = (float("nan"), float("nan")) if bootstrap["void"] else percentile_interval(bootstrap["values"])
    return {
        **counts,
        "intraclass_correlation": correlation,
        "interval": interval,
        "failed_draws": bootstrap["failed_draws"],
        "total_draws": bootstrap["total_draws"],
        "void": bootstrap["void"],
        "passed": bool(not bootstrap["void"] and interval[0] > 0),
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-open-questions")
    parser.add_argument("--question", type=int, choices=[1, 2], required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--counts-only", action="store_true")
    arguments = parser.parse_args()
    settings = RecoverySettings()
    if arguments.question == 1:
        result = answer_question_one(arguments.data_dir, settings)
    else:
        result = answer_question_two(arguments.data_dir, settings, arguments.counts_only)
    arguments.out.mkdir(parents=True, exist_ok=True)
    result_path = arguments.out / f"question_{arguments.question}.json"
    result_path.write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps(result, indent=2, default=str))
