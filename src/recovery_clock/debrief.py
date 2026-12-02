from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from recovery_clock.match_model import MatchTracking, PossessionLoss, RecoverySettings
from recovery_clock.record_measures import recovery_debt, seen_at_both
from recovery_clock.recovery import LossOutcome, match_loss_outcomes
from recovery_clock.runreach import (
    COACHABLE,
    TRACKED,
    UNREACHABLE,
    OffBallRun,
    RunReachSettings,
    match_run_verdicts,
)

STRUCTURALLY_EXPOSED_BUCKET = "structurally_exposed"
RECOVERABLE_MISSED_BUCKET = "recoverable_missed"
WELL_RECOVERED_BUCKET = "well_recovered"
UNREACHABLE_RUN_BUCKET = UNREACHABLE
COACHABLE_RUN_BUCKET = COACHABLE

TRANSITION_BUCKETS = (
    STRUCTURALLY_EXPOSED_BUCKET,
    RECOVERABLE_MISSED_BUCKET,
    WELL_RECOVERED_BUCKET,
)
RUN_BUCKETS = (UNREACHABLE_RUN_BUCKET, COACHABLE_RUN_BUCKET)
TIMELINE_COLUMNS = ("start_seconds", "end_seconds", "category", "summary")


@dataclass(frozen=True)
class DebriefOptions:
    recovery_settings: RecoverySettings = field(default_factory=RecoverySettings)
    runreach_settings: RunReachSettings = field(default_factory=RunReachSettings)
    player_names: dict[int, str] | None = None
    team_names: dict[int, str] | None = None
    player_top_speeds: dict[int, float] | None = None


def resolved_team_name(team_id: int, team_names: dict[int, str] | None) -> str:
    if team_names is not None and team_id in team_names:
        return team_names[team_id]
    return f"Team {team_id}"


def resolved_player_name(player_id: int, player_names: dict[int, str] | None) -> str:
    if player_names is not None and player_id in player_names:
        return player_names[player_id]
    return f"Player {player_id}"


def classify_transition_bucket(feasible_count: int, missed_count: int) -> str:
    if feasible_count == 0:
        return STRUCTURALLY_EXPOSED_BUCKET
    if missed_count > 0:
        return RECOVERABLE_MISSED_BUCKET
    return WELL_RECOVERED_BUCKET


def seen_missed_defender_entry(record: pd.Series, player_names: dict[int, str] | None) -> dict:
    player_id = int(record["player_id"])
    player_name = resolved_player_name(player_id, player_names)
    possible_seconds = float(record["envelope_time"])
    debt_seconds = float(record["debt_seconds"])
    return {
        "player_id": player_id,
        "player_name": player_name,
        "possible_seconds": round(possible_seconds, 2),
        "debt_seconds": round(debt_seconds, 2),
    }


def seen_missed_defender_rows(records: pd.DataFrame, player_names: dict[int, str] | None) -> list[dict]:
    feasible = np.isfinite(records["envelope_time"])
    not_recovered = ~np.isfinite(records["actual_time"])
    seen_both = seen_at_both(records)
    debts = recovery_debt(records)
    filtered = records.loc[feasible & not_recovered & seen_both]
    eligible = filtered.copy()
    eligible["debt_seconds"] = debts.loc[eligible.index]
    ordered = eligible.sort_values(["debt_seconds", "player_id"], ascending=[False, True])
    return [seen_missed_defender_entry(record, player_names) for _, record in ordered.iterrows()]


def transition_summary_text(
    bucket: str,
    team_name: str,
    counts: dict[str, int],
    seen_missed: list[dict],
) -> str:
    upfield = counts["upfield_defenders"]
    could_recover = counts["could_recover_count"]
    recovered = counts["recovered_count"]
    missed = counts["missed_count"]
    if bucket == STRUCTURALLY_EXPOSED_BUCKET:
        return f"{team_name} transition: structurally exposed (0 of {upfield} upfield could recover)."
    if bucket == WELL_RECOVERED_BUCKET:
        return f"{team_name} transition: well recovered ({recovered} of {could_recover} recovered)."
    if seen_missed:
        names = ", ".join(entry["player_name"] for entry in seen_missed)
        return f"{team_name} transition: {missed} missed recovery (seen: {names})."
    return f"{team_name} transition: {missed} missed recovery (guessed)."


def transition_counts(records: pd.DataFrame) -> dict[str, int]:
    feasible = np.isfinite(records["envelope_time"])
    recovered = np.isfinite(records["actual_time"])
    missed = feasible & ~recovered
    seen_both = seen_at_both(records)
    could_recover_total = feasible.sum()
    recovered_total = recovered.sum()
    missed_total = missed.sum()
    guessed_total = (~seen_both).sum()
    return {
        "upfield_defenders": len(records),
        "could_recover_count": int(could_recover_total),
        "recovered_count": int(recovered_total),
        "missed_count": int(missed_total),
        "guessed_count": int(guessed_total),
    }


def transition_moment_entry(
    match: MatchTracking,
    outcome: LossOutcome,
    options: DebriefOptions,
) -> dict:
    records = pd.DataFrame(outcome.records)
    counts = transition_counts(records)
    bucket = classify_transition_bucket(counts["could_recover_count"], counts["missed_count"])
    seen_missed = seen_missed_defender_rows(records, options.player_names)
    frame_range = outcome.window_frame_range
    assert frame_range is not None
    start_frame = int(match.frame_numbers[frame_range[0]])
    end_frame = int(match.frame_numbers[frame_range[1]])
    start_seconds = round(start_frame / match.frame_rate, 2)
    end_seconds = round(end_frame / match.frame_rate, 2)
    team_name = resolved_team_name(outcome.loss.losing_team_id, options.team_names)
    summary = transition_summary_text(bucket, team_name, counts, seen_missed)
    return {
        "moment_id": f"loss_{outcome.loss.frame_number}",
        "bucket": bucket,
        "period": outcome.loss.period,
        "loss_frame": outcome.loss.frame_number,
        "start_seconds": start_seconds,
        "end_seconds": end_seconds,
        "losing_team_id": outcome.loss.losing_team_id,
        "losing_team": team_name,
        **counts,
        "seen_missed_defenders": seen_missed,
        "summary": summary,
    }


def sort_transition_bucket(bucket: str, moments: list[dict]) -> list[dict]:
    if bucket == RECOVERABLE_MISSED_BUCKET:
        return sorted(
            moments,
            key=lambda moment: (
                -len(moment["seen_missed_defenders"]),
                -moment["missed_count"],
                moment["start_seconds"],
            ),
        )
    if bucket == STRUCTURALLY_EXPOSED_BUCKET:
        return sorted(
            moments,
            key=lambda moment: (-moment["upfield_defenders"], moment["start_seconds"]),
        )
    return sorted(
        moments,
        key=lambda moment: (-moment["recovered_count"], moment["start_seconds"]),
    )


def bucket_transitions(
    match: MatchTracking,
    outcomes: list[LossOutcome],
    options: DebriefOptions,
) -> tuple[dict[str, list[dict]], int]:
    buckets: dict[str, list[dict]] = {name: [] for name in TRANSITION_BUCKETS}
    dropped_count = 0
    for outcome in outcomes:
        if outcome.drop_reason is not None or not outcome.records:
            dropped_count += 1
            continue
        entry = transition_moment_entry(match, outcome, options)
        buckets[entry["bucket"]].append(entry)
    ordered = {name: sort_transition_bucket(name, moments) for name, moments in buckets.items()}
    return ordered, dropped_count


def run_summary_text(
    verdict: str,
    row: pd.Series,
    team_name: str,
    defender_name: str | None,
) -> str:
    subtype = str(row["subtype"]) if row["subtype"] else "off-ball"
    horizon = float(row["horizon_seconds"])
    if verdict == UNREACHABLE:
        gap = float(row["best_reach_gap"])
        return f"{team_name} {subtype} run ({horizon:.1f}s): unreachable ({gap:.1f}m gap)."
    budget = float(row["reaction_budget"])
    label = defender_name if defender_name is not None else "guessed defender"
    return f"{team_name} {subtype} run ({horizon:.1f}s): coachable ({label}, {budget:.2f}s budget)."


def coachable_defender_identity(
    row: pd.Series,
    player_names: dict[int, str] | None,
) -> tuple[int | None, str | None]:
    if row["verdict"] != COACHABLE:
        return None, None
    seen_both = bool(row["responsible_seen_at_start"]) and bool(row["responsible_seen_at_end"])
    raw_defender_id = row["best_defender_id"]
    if not seen_both or pd.isna(raw_defender_id):
        return None, None
    defender_id = int(raw_defender_id)
    defender_name = resolved_player_name(defender_id, player_names)
    return defender_id, defender_name


def optional_rounded_seconds(value: float | None) -> float | None:
    if value is None or pd.isna(value):
        return None
    numeric_value = float(value)
    return round(numeric_value, 2)


def run_moment_entry(match: MatchTracking, row: pd.Series, options: DebriefOptions) -> dict:
    verdict = str(row["verdict"])
    frame_start = int(row["frame_start"])
    critical_frame = int(row["critical_frame"])
    start_seconds = round(frame_start / match.frame_rate, 2)
    end_seconds = round(critical_frame / match.frame_rate, 2)
    attacking_team_id = int(row["attacking_team_id"])
    team_name = resolved_team_name(attacking_team_id, options.team_names)
    defender_id, defender_name = coachable_defender_identity(row, options.player_names)
    summary = run_summary_text(verdict, row, team_name, defender_name)
    budget = optional_rounded_seconds(row["reaction_budget"])
    horizon_seconds = float(row["horizon_seconds"])
    best_reach_gap = float(row["best_reach_gap"])
    seen_both = bool(row["seen_at_start"]) and bool(row["seen_at_end"])
    return {
        "run_id": str(row["run_id"]),
        "bucket": verdict,
        "period": int(row["period"]),
        "frame_start": frame_start,
        "critical_frame": critical_frame,
        "start_seconds": start_seconds,
        "end_seconds": end_seconds,
        "attacking_team_id": attacking_team_id,
        "attacking_team": team_name,
        "subtype": str(row["subtype"]),
        "horizon_seconds": round(horizon_seconds, 2),
        "best_reach_gap_metres": round(best_reach_gap, 2),
        "best_defender_id": defender_id,
        "best_defender_name": defender_name,
        "best_reaction_budget_seconds": budget,
        "seen_at_both": seen_both,
        "summary": summary,
    }


def sort_run_bucket(bucket: str, moments: list[dict]) -> list[dict]:
    if bucket == UNREACHABLE_RUN_BUCKET:
        return sorted(
            moments,
            key=lambda moment: (-moment["best_reach_gap_metres"], moment["start_seconds"]),
        )
    return sorted(
        moments,
        key=lambda moment: (
            not moment["seen_at_both"],
            -(moment["best_reaction_budget_seconds"] or 0.0),
            moment["start_seconds"],
        ),
    )


def bucket_off_ball_runs(
    match: MatchTracking,
    verdicts: pd.DataFrame,
    options: DebriefOptions,
) -> tuple[dict[str, list[dict]], int, int]:
    buckets: dict[str, list[dict]] = {name: [] for name in RUN_BUCKETS}
    tracked_count = 0
    dropped_count = 0
    for _, row in verdicts.iterrows():
        verdict = row["verdict"]
        if verdict is None or pd.isna(verdict):
            dropped_count += 1
        elif verdict == TRACKED:
            tracked_count += 1
        elif verdict in buckets:
            entry = run_moment_entry(match, row, options)
            buckets[verdict].append(entry)
    ordered = {name: sort_run_bucket(name, moments) for name, moments in buckets.items()}
    return ordered, tracked_count, dropped_count


def timeline_rows(
    transitions: dict[str, list[dict]],
    off_ball_runs: dict[str, list[dict]],
) -> list[dict]:
    rows = []
    for bucket, moments in transitions.items():
        for moment in moments:
            row = {
                "start_seconds": moment["start_seconds"],
                "end_seconds": moment["end_seconds"],
                "category": f"transition:{bucket}",
                "summary": moment["summary"],
            }
            rows.append(row)
    for bucket, moments in off_ball_runs.items():
        for moment in moments:
            row = {
                "start_seconds": moment["start_seconds"],
                "end_seconds": moment["end_seconds"],
                "category": f"run:{bucket}",
                "summary": moment["summary"],
            }
            rows.append(row)
    return sorted(rows, key=lambda item: (item["start_seconds"], item["end_seconds"], item["category"]))


def debrief_timeline_frame(debrief: dict) -> pd.DataFrame:
    columns = list(TIMELINE_COLUMNS)
    return pd.DataFrame(debrief["timeline"], columns=columns)


def moment_bullet_lines(moments: list[dict], heading: str, limit: int = 10) -> list[str]:
    lines = [f"### {heading} ({len(moments)})"]
    if not moments:
        lines.append("- None.")
        return lines
    for moment in moments[:limit]:
        start = moment["start_seconds"]
        end = moment["end_seconds"]
        summary = moment["summary"]
        lines.append(f"- [{start:.1f}s - {end:.1f}s] {summary}")
    return lines


def debrief_markdown(debrief: dict) -> str:
    match_id = debrief["match_id"]
    summary = debrief["summary"]
    transitions = debrief["transitions"]
    runs = debrief["off_ball_runs"]
    lines = [
        f"# Match Debrief: {match_id}",
        "",
        "Moments are listed individually; no cross-moment player scores or rankings are computed (ADR 0014). "
        "Guessed defenders stay unnamed (ADR 0007).",
        "",
        "## Transitions",
        f"- Guessed defender records: {summary['guessed_transition_defenders']} "
        f"(dropped losses: {summary['dropped_losses']})",
        "",
        *moment_bullet_lines(transitions[RECOVERABLE_MISSED_BUCKET], "Recoverable missed"),
        "",
        *moment_bullet_lines(transitions[STRUCTURALLY_EXPOSED_BUCKET], "Structurally exposed"),
        "",
        *moment_bullet_lines(transitions[WELL_RECOVERED_BUCKET], "Well recovered"),
        "",
        "## Off-Ball Runs",
        f"- Tracked runs: {summary['tracked_runs']}, guessed runs: {summary['guessed_runs']}, "
        f"dropped: {summary['dropped_runs']}",
        "",
        *moment_bullet_lines(runs[COACHABLE_RUN_BUCKET], "Coachable runs"),
        "",
        *moment_bullet_lines(runs[UNREACHABLE_RUN_BUCKET], "Unreachable runs"),
    ]
    return "\n".join(lines) + "\n"


def guessed_summary_counts(
    transitions: dict[str, list[dict]],
    off_ball_runs: dict[str, list[dict]],
) -> tuple[int, int]:
    transition_moments = [moment for moments in transitions.values() for moment in moments]
    guessed_transition_defenders = sum(moment["guessed_count"] for moment in transition_moments)
    run_moments = [moment for moments in off_ball_runs.values() for moment in moments]
    guessed_runs = sum(1 for moment in run_moments if not moment["seen_at_both"])
    return guessed_transition_defenders, guessed_runs


def match_debrief(
    match: MatchTracking,
    losses: list[PossessionLoss],
    attack_signs: dict[tuple[int, int], float],
    runs: list[OffBallRun],
    options: DebriefOptions | None = None,
) -> dict:
    active_options = options or DebriefOptions()
    outcomes = match_loss_outcomes(
        match,
        losses,
        attack_signs,
        active_options.recovery_settings,
        active_options.player_top_speeds,
    )
    transitions, dropped_losses = bucket_transitions(match, outcomes, active_options)
    verdicts = match_run_verdicts(
        match,
        runs,
        active_options.runreach_settings,
        active_options.player_top_speeds,
    )
    off_ball_runs, tracked_runs, dropped_runs = bucket_off_ball_runs(match, verdicts, active_options)
    timeline = timeline_rows(transitions, off_ball_runs)
    guessed_transition_defenders, guessed_runs = guessed_summary_counts(transitions, off_ball_runs)
    summary = {
        "structurally_exposed_transitions": len(transitions[STRUCTURALLY_EXPOSED_BUCKET]),
        "recoverable_missed_transitions": len(transitions[RECOVERABLE_MISSED_BUCKET]),
        "well_recovered_transitions": len(transitions[WELL_RECOVERED_BUCKET]),
        "guessed_transition_defenders": guessed_transition_defenders,
        "dropped_losses": dropped_losses,
        "unreachable_runs": len(off_ball_runs[UNREACHABLE_RUN_BUCKET]),
        "coachable_runs": len(off_ball_runs[COACHABLE_RUN_BUCKET]),
        "tracked_runs": tracked_runs,
        "guessed_runs": guessed_runs,
        "dropped_runs": dropped_runs,
        "timeline_events": len(timeline),
    }
    return {
        "match_id": match.match_id,
        "summary": summary,
        "transitions": transitions,
        "off_ball_runs": off_ball_runs,
        "timeline": timeline,
    }
