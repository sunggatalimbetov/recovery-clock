#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo "usage: mise run fetch-data <output folder>" >&2
    exit 2
fi

source "$(dirname "$0")/opendata.sh"

output_directory="$1"
build_matches=(1886347 1986691 2006363 2007448 2007721 2011166)
check_matches=(1874553 1899585 1925299 1927964 1953632 1959846 1996435 1996436 2006229 2010085 2013725 2015213 2016236 2017461)

for match_id in "${build_matches[@]}"; do
    download_match "${match_id}" "${output_directory}/build"
    echo "${match_id} -> ${output_directory}/build"
done

for match_id in "${check_matches[@]}"; do
    download_match "${match_id}" "${output_directory}/check"
    echo "${match_id} -> ${output_directory}/check"
done
