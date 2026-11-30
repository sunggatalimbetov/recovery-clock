import ast
import re
import sys
from pathlib import Path

RESPONSIBILITIES_PATH = Path("RESPONSIBILITIES.md")
SOURCE_DIRECTORIES = (Path("src"), Path("tests"), Path("scripts"))
HEADING_PATTERN = re.compile(r"^## (\S+\.py)")
BULLET_PATTERN = re.compile(r"^- `(\w+)`")


def defined_names(source_path: Path) -> set[tuple[str, str]]:
    tree = ast.parse(source_path.read_text())
    definitions = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    file_key = source_path.as_posix()
    return {(file_key, node.name) for node in ast.walk(tree) if isinstance(node, definitions)}


def source_names() -> set[tuple[str, str]]:
    source_paths = [path for directory in SOURCE_DIRECTORIES for path in directory.rglob("*.py")]
    name_sets = [defined_names(path) for path in source_paths]
    return set().union(*name_sets)


def listed_names() -> set[tuple[str, str]]:
    listed = set()
    current_file = None
    for line in RESPONSIBILITIES_PATH.read_text().splitlines():
        heading = HEADING_PATTERN.match(line)
        bullet = BULLET_PATTERN.match(line)
        if heading:
            current_file = heading.group(1)
        elif bullet and current_file:
            listed.add((current_file, bullet.group(1)))
    return listed


def report(label: str, entries: list[tuple[str, str]]) -> None:
    for file_key, name in entries:
        print(f"{label}: {file_key}: {name}")


def main() -> int:
    in_code = source_names()
    in_document = listed_names()
    unlisted = sorted(in_code - in_document)
    stale = sorted(in_document - in_code)
    report(f"defined but not in {RESPONSIBILITIES_PATH}", unlisted)
    report(f"listed in {RESPONSIBILITIES_PATH} but not defined", stale)
    return 1 if unlisted or stale else 0


if __name__ == "__main__":
    sys.exit(main())
