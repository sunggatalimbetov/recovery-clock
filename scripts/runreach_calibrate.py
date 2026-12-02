import argparse
import json
from dataclasses import asdict
from pathlib import Path

from recovery_clock.runreach import (
    RunReachSettings,
    extract_match_run_moments,
    pick_calibrated_parameters,
    sweep_runreach_grid,
)
from recovery_clock.skillcorner_adapter import (
    discover_match_directories,
    load_match_off_ball_runs,
    load_match_tracking,
    read_match_metadata,
)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="runreach-calibrate")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def load_all_run_moments(data_directory: Path, settings: RunReachSettings) -> list:
    match_directories = discover_match_directories(data_directory)
    moments = []
    for match_directory in match_directories:
        metadata = read_match_metadata(match_directory)
        tracking = load_match_tracking(match_directory, metadata)
        runs = load_match_off_ball_runs(match_directory)
        match_moments = extract_match_run_moments(tracking, runs, settings)
        moments.extend(match_moments)
    return moments


def main() -> None:
    arguments = parse_arguments()
    base_settings = RunReachSettings()
    moments = load_all_run_moments(arguments.data_dir, base_settings)
    grid_table = sweep_runreach_grid(moments, base_settings)
    chosen = pick_calibrated_parameters(grid_table)
    arguments.out.mkdir(parents=True, exist_ok=True)
    grid_path = arguments.out / "grid.csv"
    grid_table.to_csv(grid_path, index=False)
    summary = {"runs_judged": len(moments), "base_settings": asdict(base_settings), "chosen": chosen}
    summary_text = json.dumps(summary, indent=2)
    summary_path = arguments.out / "calibration.json"
    summary_path.write_text(summary_text + "\n")
    print(summary_text)


if __name__ == "__main__":
    main()
