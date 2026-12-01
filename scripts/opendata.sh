opendata_commit="4340d274572876239c154c90bc507a9b3250a656"
raw_base="https://raw.githubusercontent.com/SkillCorner/opendata/${opendata_commit}/data"
lfs_base="https://media.githubusercontent.com/media/SkillCorner/opendata/${opendata_commit}/data"

download() {
    local url="$1"
    local target="$2"
    mkdir -p "$(dirname "${target}")"
    if [ ! -s "${target}" ]; then
        curl -fsSL --retry 3 --retry-delay 5 "${url}" -o "${target}.part"
        if [[ "$(head -c 40 "${target}.part")" == *git-lfs* ]]; then
            echo "got a Git LFS pointer instead of data: ${url}" >&2
            rm -f "${target}.part"
            exit 1
        fi
        mv "${target}.part" "${target}"
    fi
}

download_match() {
    local match_id="$1"
    local match_directory="$2/matches/${match_id}"
    download "${raw_base}/matches/${match_id}/${match_id}_match.json" "${match_directory}/${match_id}_match.json"
    download "${raw_base}/matches/${match_id}/${match_id}_dynamic_events.csv" "${match_directory}/${match_id}_dynamic_events.csv"
    download "${lfs_base}/matches/${match_id}/${match_id}_tracking_extrapolated.jsonl" "${match_directory}/${match_id}_tracking_extrapolated.jsonl"
}
