import argparse
import json
from pathlib import Path

from recovery_clock.debrief import (
    DebriefOptions,
    debrief_markdown,
    debrief_timeline_frame,
    match_debrief,
)
from recovery_clock.skillcorner_adapter import (
    load_match_off_ball_runs,
    open_match_session,
    player_short_names,
    team_short_names,
)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="recovery-clock-debrief")
    parser.add_argument("--match-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def write_debrief_outputs(debrief: dict, output_directory: Path) -> Path:
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "debrief.json"
    debrief_json = json.dumps(debrief, indent=2)
    json_path.write_text(debrief_json)
    markdown_path = output_directory / "debrief.md"
    markdown_text = debrief_markdown(debrief)
    markdown_path.write_text(markdown_text)
    timeline_path = output_directory / "timeline.csv"
    timeline = debrief_timeline_frame(debrief)
    timeline.to_csv(timeline_path, index=False)
    return markdown_path


def main() -> None:
    arguments = parse_arguments()
    session = open_match_session(arguments.match_dir)
    runs = load_match_off_ball_runs(arguments.match_dir)
    player_names = player_short_names(session)
    team_names = team_short_names(session)
    options = DebriefOptions(player_names=player_names, team_names=team_names)
    debrief = match_debrief(session.tracking, session.losses, session.attack_signs, runs, options)
    markdown_path = write_debrief_outputs(debrief, arguments.out)
    rendered_markdown = markdown_path.read_text()
    print(rendered_markdown)
