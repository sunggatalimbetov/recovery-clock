import argparse
from pathlib import Path

import matplotlib

from recovery_clock.attack_direction import known_attack_direction
from recovery_clock.counter_moment import CounterCandidate, best_counter, moment_title
from recovery_clock.figure import MomentView, render_moment
from recovery_clock.match_model import RecoverySettings
from recovery_clock.skillcorner_adapter import (
    discover_match_directories,
    pitch_half_dimensions,
    player_short_names,
)


def build_view(candidate: CounterCandidate) -> MomentView:
    loss = candidate.loss
    session = candidate.session
    title = moment_title(candidate)
    player_names = player_short_names(session)
    attack_direction = known_attack_direction(session.attack_signs, loss)
    return MomentView(
        match=session.tracking,
        start_index=candidate.window[0],
        end_index=candidate.window[1],
        attack_direction=attack_direction,
        losing_team_id=loss.losing_team_id,
        records=candidate.records,
        title=title,
        player_names=player_names,
        danger_seconds=candidate.danger_seconds,
        danger_label=candidate.danger_kind,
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
    half_length, half_width = pitch_half_dimensions(candidate.session)
    figure = render_moment(view, half_length, half_width)
    figure.savefig(arguments.out, dpi=150)
    print(view.title)
