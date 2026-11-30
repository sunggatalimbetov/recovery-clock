#!/usr/bin/env bash
set -euo pipefail

opendata_commit="4340d274572876239c154c90bc507a9b3250a656"
match_id="1886347"
raw_base="https://raw.githubusercontent.com/SkillCorner/opendata/${opendata_commit}/data"
lfs_base="https://media.githubusercontent.com/media/SkillCorner/opendata/${opendata_commit}/data"
work_directory="$(mktemp -d)"
data_directory="${work_directory}/data"
match_directory="${data_directory}/matches/${match_id}"
mkdir -p "${match_directory}" "${data_directory}/aggregates"

curl -fsSL "${raw_base}/matches/${match_id}/${match_id}_match.json" -o "${match_directory}/${match_id}_match.json"
curl -fsSL "${raw_base}/matches/${match_id}/${match_id}_dynamic_events.csv" -o "${match_directory}/${match_id}_dynamic_events.csv"
curl -fsSL "${lfs_base}/matches/${match_id}/${match_id}_tracking_extrapolated.jsonl" -o "${match_directory}/${match_id}_tracking_extrapolated.jsonl"
curl -fsSL "${raw_base}/aggregates/aus1league_physicalaggregates_20242025.csv" -o "${data_directory}/aggregates/aus1league_physicalaggregates_20242025.csv"

uv run recovery-clock-evaluate --data-dir "${data_directory}" --out "${work_directory}/out" > /dev/null
uv run python scripts/check_real_data_output.py "${work_directory}/out/results.json"
