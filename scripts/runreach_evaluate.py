import argparse
import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from recovery_clock.runreach import (
    RunReachSettings,
    build_runreach_evidence,
    match_run_evaluation_rows,
)
from recovery_clock.skillcorner_adapter import (
    discover_match_directories,
    load_match_off_ball_runs,
    load_match_tracking,
    read_match_metadata,
)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="runreach-evaluate")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def evaluate_all_matches(data_directory: Path, settings: RunReachSettings) -> pd.DataFrame:
    match_directories = discover_match_directories(data_directory)
    tables = []
    for match_directory in match_directories:
        metadata = read_match_metadata(match_directory)
        tracking = load_match_tracking(match_directory, metadata)
        runs = load_match_off_ball_runs(match_directory)
        match_rows = match_run_evaluation_rows(tracking, runs, settings)
        tables.append(match_rows)
    return pd.concat(tables, ignore_index=True)


def main() -> None:
    arguments = parse_arguments()
    settings = RunReachSettings()
    rows = evaluate_all_matches(arguments.data_dir, settings)
    evidence = build_runreach_evidence(rows, settings.reach_distance)
    evidence["settings"] = asdict(settings)
    arguments.out.mkdir(parents=True, exist_ok=True)
    csv_path = arguments.out / "run_verdicts.csv"
    rows.to_csv(csv_path, index=False)
    summary_text = json.dumps(evidence, indent=2)
    json_path = arguments.out / "results.json"
    json_path.write_text(summary_text + "\n")
    print(summary_text)


if __name__ == "__main__":
    main()
