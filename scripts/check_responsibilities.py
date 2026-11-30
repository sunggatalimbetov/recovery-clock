import ast
import re
import sys
from pathlib import Path

RESPONSIBILITIES_PATH = Path("RESPONSIBILITIES.md")
SOURCE_DIRECTORIES = (Path("src"), Path("tests"), Path("scripts"))
LISTED_NAME_PATTERN = re.compile(r"^- `(?:\w+\.)?(\w+)`", re.MULTILINE)


def defined_names(source_path: Path) -> set[str]:
    tree = ast.parse(source_path.read_text())
    definitions = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return {node.name for node in ast.walk(tree) if isinstance(node, definitions)}


def source_names() -> set[str]:
    source_paths = [path for directory in SOURCE_DIRECTORIES for path in directory.rglob("*.py")]
    name_sets = [defined_names(path) for path in source_paths]
    return set().union(*name_sets)


def listed_names() -> set[str]:
    text = RESPONSIBILITIES_PATH.read_text()
    return set(LISTED_NAME_PATTERN.findall(text))


def main() -> int:
    in_code = source_names()
    in_document = listed_names()
    unlisted = sorted(in_code - in_document)
    stale = sorted(in_document - in_code)
    for name in unlisted:
        print(f"defined but not in {RESPONSIBILITIES_PATH}: {name}")
    for name in stale:
        print(f"listed in {RESPONSIBILITIES_PATH} but not defined: {name}")
    return 1 if unlisted or stale else 0


if __name__ == "__main__":
    sys.exit(main())
