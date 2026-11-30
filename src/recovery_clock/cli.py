import argparse
import json
from pathlib import Path

from recovery_clock.evidence import build_evidence
from recovery_clock.match_model import RecoverySettings
from recovery_clock.pipeline import data_directory_records
from recovery_clock.report import evidence_markdown


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="recovery-clock-evaluate")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    settings = RecoverySettings()
    records = data_directory_records(arguments.data_dir, settings)
    evidence = build_evidence(records)
    evidence["settings"] = settings.__dict__
    arguments.out.mkdir(parents=True, exist_ok=True)
    results_path = arguments.out / "results.json"
    results_path.write_text(json.dumps(evidence, indent=2))
    report_path = arguments.out / "results.md"
    report_path.write_text(evidence_markdown(evidence))
    print(report_path.read_text())
