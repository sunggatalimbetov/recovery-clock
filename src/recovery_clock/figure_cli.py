import argparse
from pathlib import Path

import matplotlib

from recovery_clock.counter_moment import CounterCandidate, best_counter, moment_title
from recovery_clock.figure import MomentView, render_moment
from recovery_clock.match_model import RecoverySettings
from recovery_clock.skillcorner_adapter import (
    discover_match_directories,
    first_danger_kind,
    pitch_half_dimensions,
    player_short_names,
)


def build_view(candidate: CounterCandidate) -> MomentView:
    loss = candidate.loss
    danger_kind = first_danger_kind(candidate.events, loss, candidate.match.frame_rate)
    return MomentView(
        match=candidate.match,
        start_index=candidate.window[0],
        end_index=candidate.window[1],
        plot_sign=candidate.signs[(loss.period, loss.losing_team_id)],
        losing_team_id=loss.losing_team_id,
        records=candidate.records,
        title=moment_title(candidate, danger_kind),
        player_names=player_short_names(candidate.match_directory),
        danger_seconds=candidate.danger_seconds,
        danger_label="shot" if danger_kind == "shoot" else "box entry",
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-figure")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--match-id", type=str)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    matplotlib.use("Agg")
    match_directories = discover_match_directories(arguments.data_dir)
    if arguments.match_id:
        match_directories = [path for path in match_directories if path.name == arguments.match_id]
    candidate = best_counter(match_directories, RecoverySettings())
    view = build_view(candidate)
    half_length, half_width = pitch_half_dimensions(candidate.match_directory)
    figure = render_moment(view, half_length, half_width)
    figure.savefig(arguments.out, dpi=150)
    print(view.title)
