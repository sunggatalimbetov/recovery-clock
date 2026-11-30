import subprocess
import sys

DATA_SUFFIXES = (
    ".csv",
    ".jsonl",
    ".gz",
    ".parquet",
    ".feather",
    ".pickle",
    ".npy",
    ".npz",
    ".h5",
    ".xlsx",
    ".zip",
    ".tar",
)


def tracked_files() -> list[str]:
    completed = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True)
    return completed.stdout.splitlines()


def data_files(paths: list[str]) -> list[str]:
    return [path for path in paths if path.lower().endswith(DATA_SUFFIXES)]


def main() -> int:
    offending_files = data_files(tracked_files())
    for path in offending_files:
        print(f"data file tracked in git: {path}")
    return 1 if offending_files else 0


if __name__ == "__main__":
    sys.exit(main())
