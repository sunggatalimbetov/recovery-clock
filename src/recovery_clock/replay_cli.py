import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FFMpegWriter, FuncAnimation, PillowWriter
from mplsoccer import Pitch

from recovery_clock.attack_direction import AttackDirection, known_attack_direction
from recovery_clock.counter_moment import CounterCandidate, best_counter, moment_title
from recovery_clock.match_model import RecoverySettings
from recovery_clock.record_measures import (
    could_be_back_by,
    could_be_back_count,
    seen_at_both,
    was_back_by,
    was_back_count,
)
from recovery_clock.skillcorner_adapter import (
    discover_match_directories,
    pitch_half_dimensions,
    player_short_names,
)

DEFENDING_COLOUR = "#257de0"
ATTACKING_COLOUR = "#f47230"
GUESSED_COLOUR = "#b0b0b0"
BALL_COLOUR = "#1f1f1f"
TEXT_COLOUR = "#1f1f1f"
HOLD_SECONDS = 2.0
KEY_TEXT = (
    "Blue: team that lost the ball. Orange: team that won it. "
    "Ring: could have been back goal-side by now. Shaded: actually back. Grey: off camera, not named."
)


@dataclass(frozen=True)
class ReplayScene:
    candidate: CounterCandidate
    attack_direction: AttackDirection
    upfield_columns: np.ndarray
    upfield_seen: np.ndarray
    names: list[str]
    danger_label: str
    headline: str


def build_scene(candidate: CounterCandidate, player_names: dict[int, str]) -> ReplayScene:
    match = candidate.session.tracking
    loss = candidate.loss
    records = candidate.records
    column_of = {int(player_id): column for column, player_id in enumerate(match.player_ids)}
    seen = seen_at_both(records).to_numpy()
    names = [
        player_names.get(int(player_id), str(player_id)) if is_seen else ""
        for player_id, is_seen in zip(records["player_id"], seen, strict=True)
    ]
    title_lines = moment_title(candidate).splitlines()
    attack_direction = known_attack_direction(candidate.session.attack_signs, loss)
    return ReplayScene(
        candidate=candidate,
        attack_direction=attack_direction,
        upfield_columns=np.array([column_of[int(player_id)] for player_id in records["player_id"]]),
        upfield_seen=seen,
        names=names,
        danger_label=candidate.danger_kind,
        headline=title_lines[0],
    )


def frame_positions(scene: ReplayScene, row: int) -> tuple[np.ndarray, np.ndarray]:
    match = scene.candidate.session.tracking
    return scene.attack_direction.display(match.player_x[row], match.player_y[row])


def team_masks(scene: ReplayScene) -> tuple[np.ndarray, np.ndarray]:
    match = scene.candidate.session.tracking
    is_losing_team = match.player_team_ids == scene.candidate.loss.losing_team_id
    return is_losing_team, ~is_losing_team


def status_text(scene: ReplayScene, elapsed_seconds: float) -> str:
    records = scene.candidate.records
    could_count = could_be_back_count(records, elapsed_seconds)
    did_count = was_back_count(records, elapsed_seconds)
    danger_note = f"   {scene.danger_label}" if elapsed_seconds >= scene.candidate.danger_seconds else ""
    return (
        f"{elapsed_seconds:4.1f} s after the loss   could be back: {could_count}   "
        f"actually back: {did_count}{danger_note}"
    )


def draw_frame(axis: plt.Axes, pitch: Pitch, scene: ReplayScene, offset: int) -> None:
    candidate = scene.candidate
    match = candidate.session.tracking
    row = candidate.window[0] + offset
    elapsed_seconds = offset / match.frame_rate
    axis.clear()
    pitch.draw(ax=axis)
    player_x, player_y = frame_positions(scene, row)
    defending, attacking = team_masks(scene)
    axis.scatter(player_x[attacking], player_y[attacking], s=70, color=ATTACKING_COLOUR, zorder=3)
    axis.scatter(player_x[defending], player_y[defending], s=70, color=DEFENDING_COLOUR, zorder=3)
    draw_upfield_defenders(axis, scene, player_x, player_y, elapsed_seconds)
    ball_x, ball_y = scene.attack_direction.display(match.ball_x[row], match.ball_y[row])
    axis.scatter([ball_x], [ball_y], s=30, color=BALL_COLOUR, zorder=5)
    axis.set_title(status_text(scene, elapsed_seconds), fontsize=11, color=TEXT_COLOUR)


def draw_upfield_defenders(
    axis: plt.Axes, scene: ReplayScene, player_x: np.ndarray, player_y: np.ndarray, elapsed_seconds: float
) -> None:
    records = scene.candidate.records
    could_be_back = could_be_back_by(records, elapsed_seconds).to_numpy()
    was_back = was_back_by(records, elapsed_seconds).to_numpy()
    for index, column in enumerate(scene.upfield_columns):
        colour = DEFENDING_COLOUR if scene.upfield_seen[index] else GUESSED_COLOUR
        x_value, y_value = player_x[column], player_y[column]
        axis.scatter([x_value], [y_value], s=70, color=colour, zorder=4)
        if could_be_back[index]:
            axis.scatter(
                [x_value], [y_value], s=260, facecolors="none", edgecolors=colour, linewidths=2, zorder=4
            )
        if was_back[index]:
            axis.scatter([x_value], [y_value], s=260, color=colour, alpha=0.35, zorder=3)
        if scene.names[index]:
            axis.annotate(
                scene.names[index], (x_value, y_value), xytext=(6, 6), textcoords="offset points", fontsize=8
            )


def animation_writer(out_path: Path, frames_per_second: int) -> FFMpegWriter | PillowWriter:
    if out_path.suffix == ".gif":
        return PillowWriter(fps=frames_per_second)
    return FFMpegWriter(fps=frames_per_second, bitrate=3000)


def render_replay(scene: ReplayScene, half_length: float, half_width: float, out_path: Path) -> None:
    match = scene.candidate.session.tracking
    window_frames = scene.candidate.window[1] - scene.candidate.window[0] + 1
    hold_frames = int(HOLD_SECONDS * match.frame_rate)
    offsets = list(range(window_frames)) + [window_frames - 1] * hold_frames
    pitch = Pitch(pitch_type="skillcorner", pitch_length=2 * half_length, pitch_width=2 * half_width)
    figure, axis = plt.subplots(figsize=(10, 7))
    figure.suptitle(scene.headline, fontsize=12, color=TEXT_COLOUR)
    figure.text(0.5, 0.04, KEY_TEXT, ha="center", fontsize=8, color=TEXT_COLOUR, wrap=True)
    animation = FuncAnimation(figure, lambda offset: draw_frame(axis, pitch, scene, offset), frames=offsets)
    animation.save(str(out_path), writer=animation_writer(out_path, round(match.frame_rate)))


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-replay")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--match-id", type=str)
    parser.add_argument("--out", type=Path, required=True, help="a .gif, or a .mp4 (needs ffmpeg installed)")
    arguments = parser.parse_args()
    matplotlib.use("Agg")
    match_directories = discover_match_directories(arguments.data_dir)
    if arguments.match_id:
        match_directories = [path for path in match_directories if path.name == arguments.match_id]
    candidate = best_counter(match_directories, RecoverySettings())
    player_names = player_short_names(candidate.session)
    scene = build_scene(candidate, player_names)
    half_length, half_width = pitch_half_dimensions(candidate.session)
    render_replay(scene, half_length, half_width, arguments.out)
    print(f"Wrote {arguments.out}")
