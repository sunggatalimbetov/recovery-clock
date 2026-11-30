#!/usr/bin/env bash
set -euo pipefail

opendata_commit="4340d274572876239c154c90bc507a9b3250a656"
match_id="1886347"
raw_base="https://raw.githubusercontent.com/SkillCorner/opendata/${opendata_commit}/data"
lfs_base="https://media.githubusercontent.com/media/SkillCorner/opendata/${opendata_commit}/data"
cache_directory="${HOME}/.cache/recovery-clock-opendata/${opendata_commit}"
work_directory="$(mktemp -d)"
trap 'rm -rf "${work_directory}"' EXIT

download() {
    local url="$1"
    local target="${cache_directory}/$2"
    mkdir -p "$(dirname "${target}")"
    if [ ! -s "${target}" ]; then
        curl -fsSL --retry 3 --retry-delay 5 "${url}" -o "${target}.part"
        mv "${target}.part" "${target}"
    fi
}

download "${raw_base}/matches/${match_id}/${match_id}_match.json" "matches/${match_id}/${match_id}_match.json"
download "${raw_base}/matches/${match_id}/${match_id}_dynamic_events.csv" "matches/${match_id}/${match_id}_dynamic_events.csv"
download "${lfs_base}/matches/${match_id}/${match_id}_tracking_extrapolated.jsonl" "matches/${match_id}/${match_id}_tracking_extrapolated.jsonl"
download "${raw_base}/aggregates/aus1league_physicalaggregates_20242025.csv" "aggregates/aus1league_physicalaggregates_20242025.csv"

uv run recovery-clock-evaluate --data-dir "${cache_directory}" --out "${work_directory}/out" | tail -n 20
uv run python scripts/check_real_data_output.py "${work_directory}/out/results.json"
