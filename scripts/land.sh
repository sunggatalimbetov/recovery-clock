#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo "usage: mise run land <pull request number>" >&2
    exit 2
fi

pull_request="$1"
main_directory="$(git worktree list --porcelain | sed -n '1s/^worktree //p')"
read -r branch head_commit < <(gh pr view "${pull_request}" --json headRefName,headRefOid -q '.headRefName + " " + .headRefOid')
if [ -z "${head_commit:-}" ]; then
    echo "pull request ${pull_request} not found" >&2
    exit 1
fi

run_ids=""
for _ in $(seq 1 24); do
    run_ids="$(gh run list --commit "${head_commit}" --json databaseId -q '.[].databaseId')"
    [ -n "${run_ids}" ] && break
    sleep 5
done
if [ -z "${run_ids}" ]; then
    echo "no CI run started for ${head_commit} after 2 minutes" >&2
    exit 1
fi

for run_id in ${run_ids}; do
    if ! gh run watch "${run_id}" --exit-status > /dev/null; then
        echo "CI run ${run_id} failed: gh run view ${run_id} --log-failed" >&2
        exit 1
    fi
done
echo "CI green on ${head_commit}"

gh pr merge "${pull_request}" --merge --match-head-commit "${head_commit}"
gh api -X DELETE "repos/{owner}/{repo}/git/refs/heads/${branch}" > /dev/null 2>&1 || echo "remote branch ${branch} was already deleted"
git -C "${main_directory}" pull -q --ff-only

branch_directory="$(git worktree list --porcelain | awk -v ref="branch refs/heads/${branch}" '/^worktree /{path=substr($0, 10)} $0 == ref {print path}')"
if [ -n "${branch_directory}" ]; then
    git -C "${main_directory}" worktree remove "${branch_directory}"
fi
git -C "${main_directory}" branch -d "${branch}"
git -C "${main_directory}" log --oneline -1
