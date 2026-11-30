import argparse
from pathlib import Path

import matplotlib
import pandas as pd

from recovery_clock.figure import MomentView, render_moment
from recovery_clock.match_model import RecoverySettings
from recovery_clock.recovery import match_recovery_records, window_frame_range
from recovery_clock.skillcorner_adapter import (
    attack_signs,
    discover_match_directories,
    find_possession_losses,
    first_shot_frame,
    load_match_tracking,
    pitch_half_dimensions,
    player_short_names,
    possession_loss_moments,
    read_dynamic_events,
    read_top_speeds,
    team_short_names,
)

EARLY_FEASIBLE_SECONDS = 3.0
WELL_DETECTED_FRACTION = 0.8


def missed_recoveries_per_loss(records: pd.DataFrame) -> pd.Series:
    feasible_early = records["envelope_time"] <= EARLY_FEASIBLE_SECONDS
    never_recovered = records["actual_time"].isna()
    well_detected = records["detected_fraction"] >= WELL_DETECTED_FRACTION
    missed = feasible_early & never_recovered & well_detected
    return missed.groupby(records["loss_frame"]).sum()


def pick_moment(records: pd.DataFrame, moments: pd.DataFrame) -> pd.Series:
    missed_counts = missed_recoveries_per_loss(records)
    scored_moments = moments.set_index("loss_frame")
    scored_moments["missed_recoveries"] = missed_counts
    shot_moments = scored_moments.loc[scored_moments["lead_to_shot"].astype(bool)]
    best_frame = shot_moments["missed_recoveries"].idxmax()
    return shot_moments.loc[best_frame].rename(best_frame)


def moment_title(moment: pd.Series, losing_team: str, loss_records: pd.DataFrame, shot_seconds: float) -> str:
    clock_text = f"{int(moment['minute_start'])}:{int(moment['second_start']):02d}"
    possible_count = int((loss_records["envelope_time"] <= shot_seconds).sum())
    actual_count = int((loss_records["actual_time"] <= shot_seconds).sum())
    return (
        f"{losing_team} lose the ball at {clock_text}; "
        f"{moment['regaining_team']} shoot {shot_seconds:.1f} s later.\n"
        f"{possible_count} of {len(loss_records)} {losing_team} players caught upfield could have been back "
        f"goal-side of the ball before the shot. Only {actual_count} got there."
    )


def shot_seconds_after_loss(
    events: pd.DataFrame, loss_frame: int, window_frames: int, frame_rate: float
) -> float:
    shot_frame = first_shot_frame(events, loss_frame, loss_frame + window_frames)
    if shot_frame is None:
        return float("nan")
    return (shot_frame - loss_frame) / frame_rate


def build_view(match_directory: Path, settings: RecoverySettings) -> MomentView:
    match = load_match_tracking(match_directory)
    events = read_dynamic_events(match_directory)
    losses = find_possession_losses(events)
    signs = attack_signs(events)
    top_speeds = read_top_speeds(match_directory.parent.parent / "aggregates")
    records = match_recovery_records(match, losses, signs, top_speeds, settings)
    moment = pick_moment(records, possession_loss_moments(events))
    loss = next(loss for loss in losses if loss.frame_number == moment.name)
    start_index, end_index = window_frame_range(match, loss, settings)
    loss_records = records.loc[records["loss_frame"] == moment.name]
    shot_seconds = shot_seconds_after_loss(
        events, loss.frame_number, end_index - start_index, match.frame_rate
    )
    losing_team = team_short_names(match_directory)[loss.losing_team_id]
    return MomentView(
        match=match,
        start_index=start_index,
        end_index=end_index,
        plot_sign=signs[(loss.period, loss.losing_team_id)],
        losing_team_id=loss.losing_team_id,
        records=loss_records,
        title=f"Match {match.match_id}. " + moment_title(moment, losing_team, loss_records, shot_seconds),
        player_names=player_short_names(match_directory),
        shot_seconds=shot_seconds_after_loss(
            events, loss.frame_number, end_index - start_index, match.frame_rate
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-figure")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--match-id", type=str, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    matplotlib.use("Agg")
    match_directories = discover_match_directories(arguments.data_dir)
    match_directory = next(path for path in match_directories if path.name == arguments.match_id)
    view = build_view(match_directory, RecoverySettings())
    half_length, half_width = pitch_half_dimensions(match_directory)
    figure = render_moment(view, half_length, half_width)
    figure.savefig(arguments.out, dpi=150)
    print(view.title)
