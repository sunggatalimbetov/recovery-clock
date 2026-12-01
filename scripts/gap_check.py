import csv
import importlib
import importlib.metadata
import inspect
import pkgutil
import sys
from pathlib import Path

PACKAGES = {
    "kloppy": "kloppy",
    "databallpy": "databallpy",
    "unravel": "unravelsports",
    "floodlight": "floodlight",
}
SEARCH_WORDS = (
    "recover",
    "transition",
    "goal_side",
    "goalside",
    "turnover",
    "counter",
    "reachab",
    "envelope",
    "intercept",
    "pitch_control",
    "pressing",
    "pressure",
    "time_to",
)
SKILLCORNER_LABEL_WORDS = ("transition", "counter_press")


def is_function_or_class(member: object) -> bool:
    return inspect.isfunction(member) or inspect.isclass(member)


def module_names(module_name: str) -> list[str]:
    try:
        module = importlib.import_module(module_name)
    except Exception as import_error:
        return [f"{module_name} (import failed: {type(import_error).__name__})"]
    members = inspect.getmembers(module, is_function_or_class)
    return [f"{module_name}.{member_name}" for member_name, _ in members]


def public_names(package_name: str) -> list[str]:
    package = importlib.import_module(package_name)
    walked = pkgutil.walk_packages(package.__path__, prefix=f"{package_name}.")
    return [name for module_info in walked for name in module_names(module_info.name)]


def matching_names(package_name: str) -> list[str]:
    lowered = [(name, name.lower()) for name in public_names(package_name)]
    return sorted({name for name, lower in lowered if any(word in lower for word in SEARCH_WORDS)})


def report_kloppy(match_directory: Path) -> None:
    skillcorner = importlib.import_module("kloppy.skillcorner")
    match_id = match_directory.name
    dataset = skillcorner.load(
        meta_data=str(match_directory / f"{match_id}_match.json"),
        raw_data=str(match_directory / f"{match_id}_tracking_extrapolated.jsonl"),
        coordinates="skillcorner",
        limit=200,
    )
    player_data = next(iter(dataset.frames[0].players_data.values()))
    player_fields = [*vars(player_data), *player_data.other_data]
    detection_fields = [field for field in player_fields if "detect" in field.lower()]
    print(f"kloppy reads match {match_id}: {len(dataset.frames)} frames, player fields {player_fields}")
    print(f"kloppy detection fields: {detection_fields}")


def labelled_values(csv_path: Path) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    with csv_path.open() as csv_file:
        for row in csv.DictReader(csv_file):
            for column, value in row.items():
                if value and any(word in value.lower() for word in SKILLCORNER_LABEL_WORDS):
                    found.setdefault(column, set()).add(value)
    return found


def report_skillcorner_labels(match_directory: Path) -> None:
    for csv_path in sorted(match_directory.glob("*.csv")):
        for column, values in labelled_values(csv_path).items():
            print(f"SkillCorner {csv_path.name} {column}: {sorted(values)}")


def report_package(module_name: str, distribution_name: str) -> None:
    version = importlib.metadata.version(distribution_name)
    try:
        hits = matching_names(module_name)
    except Exception as package_error:
        print(f"{distribution_name} {version}: could not be scanned ({type(package_error).__name__})")
        return
    print(f"{distribution_name} {version}: {len(hits)} names match {SEARCH_WORDS}")
    for hit in hits:
        print(f"  {hit}")


def main() -> None:
    match_directory = Path(sys.argv[1])
    report_kloppy(match_directory)
    report_skillcorner_labels(match_directory)
    for module_name, distribution_name in PACKAGES.items():
        report_package(module_name, distribution_name)


if __name__ == "__main__":
    main()
