#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "usage: mise run fetch-data <output folder>" >&2
    exit 2
fi

output_directory="$1"
opendata_commit="4340d274572876239c154c90bc507a9b3250a656"
raw_base="https://raw.githubusercontent.com/SkillCorner/opendata/${opendata_commit}/data"
lfs_base="https://media.githubusercontent.com/media/SkillCorner/opendata/${opendata_commit}/data"
build_matches="1886347 1986691 2006363 2007448 2007721 2011166"
check_matches="1874553 1899585 1925299 1927964 1953632 1959846 1996435 1996436 2006229 2010085 2013725 2015213 2016236 2017461"

download() {
    local url="$1"
    local target="$2"
    mkdir -p "$(dirname "${target}")"
    if [ ! -s "${target}" ]; then
        curl -fsSL --retry 3 --retry-delay 5 "${url}" -o "${target}.part"
        mv "${target}.part" "${target}"
    fi
}

download_match() {
    local match_id="$1"
    local match_directory="$2/matches/${match_id}"
    download "${raw_base}/matches/${match_id}/${match_id}_match.json" "${match_directory}/${match_id}_match.json"
    download "${raw_base}/matches/${match_id}/${match_id}_dynamic_events.csv" "${match_directory}/${match_id}_dynamic_events.csv"
    download "${lfs_base}/matches/${match_id}/${match_id}_tracking_extrapolated.jsonl" "${match_directory}/${match_id}_tracking_extrapolated.jsonl"
    echo "${match_id} -> ${match_directory}"
}

for match_id in ${build_matches}; do
    download_match "${match_id}" "${output_directory}/build"
done

for match_id in ${check_matches}; do
    download_match "${match_id}" "${output_directory}/check"
done
