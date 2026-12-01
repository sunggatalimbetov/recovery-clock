#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/opendata.sh"

match_id="1886347"
cache_directory="${HOME}/.cache/recovery-clock-opendata/${opendata_commit}"
work_directory="$(mktemp -d)"
trap 'rm -rf "${work_directory}"' EXIT

download_match "${match_id}" "${cache_directory}"

uv run recovery-clock-evaluate --data-dir "${cache_directory}" --out "${work_directory}/out" | tail -n 20
uv run python scripts/check_real_data_output.py "${work_directory}/out/results.json"
uv run python scripts/check_kloppy_parity.py "${cache_directory}/matches/${match_id}"
