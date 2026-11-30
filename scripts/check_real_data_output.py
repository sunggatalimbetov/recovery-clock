import json
import sys
from pathlib import Path

MINIMUM_RECORDS = 100


def read_results(results_path: Path) -> dict:
    return json.loads(results_path.read_text())


def problems_in(results: dict) -> list[str]:
    problems = []
    if results["matches"] != 1:
        problems.append(f"expected 1 match, got {results['matches']}")
    if results["defender_loss_records"] < MINIMUM_RECORDS:
        problems.append(f"only {results['defender_loss_records']} defender records")
    if results["achieved_recoveries"] < 1:
        problems.append("no achieved recoveries")
    return problems


def main() -> int:
    results = read_results(Path(sys.argv[1]))
    problems = problems_in(results)
    for problem in problems:
        print(problem)
    summary = f"{results['defender_loss_records']} records, {results['achieved_recoveries']} recoveries"
    print("real-data run failed" if problems else f"real-data run ok: {summary}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
