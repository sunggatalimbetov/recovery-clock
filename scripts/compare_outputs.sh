#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ] || [ -z "$1" ]; then
    echo "usage: mise run compare-outputs <build data folder, absolute or relative to the repo root> [base ref, default origin/main]" >&2
    exit 2
fi

data_directory="$(cd "$1" && pwd)"
base_ref="${2:-origin/main}"
head_directory="$(git rev-parse --show-toplevel)"
work_directory="$(mktemp -d)"
base_directory="${work_directory}/base-checkout"

cleanup() {
    git -C "${head_directory}" worktree remove --force "${base_directory}" 2>/dev/null || true
    rm -rf "${work_directory}"
}
trap cleanup EXIT

write_outputs() {
    local repository="$1"
    local out="${work_directory}/run"
    mkdir -p "${out}"
    (
        cd "${repository}"
        uv run -q recovery-clock-evaluate --data-dir "${data_directory}" --out "${out}/evaluate" > "${out}/evaluate.txt"
        uv run -q recovery-clock-calibrate --data-dir "${data_directory}" --out "${out}/calibrate" > "${out}/calibrate.txt"
        uv run -q recovery-clock-open-questions --question 1 --data-dir "${data_directory}" --out "${out}/q1" > "${out}/q1.txt"
        uv run -q recovery-clock-open-questions --question 2 --data-dir "${data_directory}" --out "${out}/q2" > "${out}/q2.txt"
        uv run -q recovery-clock-figure --data-dir "${data_directory}" --out "${out}/moment.png" > "${out}/figure.txt"
        uv run -q recovery-clock-proof-figure --results "${out}/evaluate/results.json" --out "${out}/proof.png"
        uv run -q recovery-clock-replay --data-dir "${data_directory}" --out "${out}/replay.gif" > "${out}/replay.txt"
    )
}

git -C "${head_directory}" fetch -q origin
git -C "${head_directory}" worktree add -q --detach "${base_directory}" "${base_ref}"
echo "writing outputs at ${base_ref}"
write_outputs "${base_directory}"
mv "${work_directory}/run" "${work_directory}/base"
echo "writing outputs at the working tree"
write_outputs "${head_directory}"
mv "${work_directory}/run" "${work_directory}/head"

differences=0
while IFS= read -r file; do
    relative="${file#"${work_directory}/base/"}"
    if [ -f "${file}" ] && cmp -s "${file}" "${work_directory}/head/${relative}"; then
        echo "same  ${relative}"
    else
        echo "DIFF  ${relative}"
        differences=1
    fi
done < <(cd "${work_directory}" && find base head -type f | cut -d/ -f2- | sort -u | sed "s|^|${work_directory}/base/|")
exit "${differences}"
