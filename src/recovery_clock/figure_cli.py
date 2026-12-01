import argparse
from pathlib import Path

import matplotlib

from recovery_clock.counter_moment import CounterMoment, best_counter
from recovery_clock.figure import MomentView, render_moment
from recovery_clock.match_model import RecoverySettings
from recovery_clock.skillcorner_adapter import discover_match_directories


def build_view(moment: CounterMoment) -> MomentView:
    title = "\n".join(moment.title_lines)
    return MomentView(
        match=moment.tracking,
        start_index=moment.window[0],
        end_index=moment.window[1],
        attack_direction=moment.attack_direction,
        losing_team_id=moment.loss.losing_team_id,
        records=moment.records,
        defender_columns=moment.defender_columns,
        listing_order=moment.listing_order,
        title=title,
        player_names=moment.player_names,
        danger_seconds=moment.danger_seconds,
        danger_label=moment.danger_kind,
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
    moment = best_counter(match_directories, RecoverySettings())
    view = build_view(moment)
    half_length, half_width = moment.pitch_half_dimensions
    figure = render_moment(view, half_length, half_width)
    figure.savefig(arguments.out, dpi=150)
    print(view.title)
