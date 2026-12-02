import argparse
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

from recovery_clock.counter_moment import CounterMoment, best_counter
from recovery_clock.figure import MomentView, draw_moment_row, render_moment
from recovery_clock.match_model import RecoverySettings
from recovery_clock.run_figure import RunClipView, best_run_moment, draw_run_row
from recovery_clock.runreach.lens import RunReachSettings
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


def render_combined_moment(
    view: MomentView, half_length: float, half_width: float, run_view: RunClipView
) -> plt.Figure:
    figure, axes = plt.subplots(
        2,
        3,
        figsize=(16, 10.6),
        gridspec_kw={"width_ratios": [1.7, 1, 0.75], "hspace": 0.42},
    )
    draw_moment_row((axes[0, 0], axes[0, 1], axes[0, 2]), view, half_length, half_width)
    draw_run_row((axes[1, 0], axes[1, 1], axes[1, 2]), run_view)
    figure.text(0.5, 0.96, f"A. Transition recovery — {view.title}", ha="center", va="top", fontsize=11)
    figure.text(0.5, 0.48, run_view.title, ha="center", va="top", fontsize=11)
    figure.subplots_adjust(top=0.89, bottom=0.06, left=0.04, right=0.98)
    return figure


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="recovery-clock-figure")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--match-id", type=str)
    parser.add_argument("--with-run", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def selected_match_directories(data_directory: Path, match_id: str | None) -> list[Path]:
    match_directories = discover_match_directories(data_directory)
    if match_id:
        return [path for path in match_directories if path.name == match_id]
    return match_directories


def save_combined_moment(
    view: MomentView,
    half_length: float,
    half_width: float,
    match_directories: list[Path],
    output_path: Path,
) -> None:
    run_settings = RunReachSettings()
    run_view = best_run_moment(match_directories, run_settings)
    figure = render_combined_moment(view, half_length, half_width, run_view)
    figure.savefig(output_path, dpi=150, bbox_inches="tight")
    print(view.title)
    print(run_view.title)


def main() -> None:
    arguments = parse_arguments()
    matplotlib.use("Agg")
    match_directories = selected_match_directories(arguments.data_dir, arguments.match_id)
    recovery_settings = RecoverySettings()
    moment = best_counter(match_directories, recovery_settings)
    view = build_view(moment)
    half_length, half_width = moment.pitch_half_dimensions
    if arguments.with_run:
        save_combined_moment(view, half_length, half_width, match_directories, arguments.out)
        return
    figure = render_moment(view, half_length, half_width)
    figure.savefig(arguments.out, dpi=150)
    print(view.title)
