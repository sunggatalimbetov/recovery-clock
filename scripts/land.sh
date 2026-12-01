#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo "usage: mise run land <pull request number>" >&2
    exit 2
fi

pull_request="$1"
main_directory="$(git worktree list --porcelain | sed -n '1s/^worktree //p')"
pull_request_fields="$(gh pr view "${pull_request}" --json state,headRefName,headRefOid -q '.state + " " + .headRefName + " " + .headRefOid')"
read -r state branch head_commit <<< "${pull_request_fields}"
if [ "${state}" != "OPEN" ]; then
    echo "pull request ${pull_request} is ${state}, not open" >&2
    exit 1
fi

branch_directory="$(git worktree list --porcelain | awk -v ref="branch refs/heads/${branch}" '/^worktree /{path=substr($0, 10)} $0 == ref {print path}')"
if [ -n "${branch_directory}" ]; then
    if [ "$(git -C "${branch_directory}" rev-parse HEAD)" != "${head_commit}" ] || [ -n "$(git -C "${branch_directory}" status --porcelain)" ]; then
        echo "${branch_directory} has work that is not pushed to the pull request" >&2
        exit 1
    fi
fi

run_count=0
for _ in $(seq 1 24); do
    run_count="$(gh run list --commit "${head_commit}" --json databaseId -q 'length')"
    [ "${run_count}" -gt 0 ] && break
    sleep 5
done
if [ "${run_count}" -eq 0 ]; then
    echo "no CI run started for ${head_commit} after 2 minutes" >&2
    exit 1
fi

if ! gh pr checks "${pull_request}" --watch --interval 15 > /dev/null; then
    echo "CI is not green on ${head_commit}: gh pr checks ${pull_request}" >&2
    exit 1
fi
echo "CI green on ${head_commit}"

gh pr merge "${pull_request}" --merge --match-head-commit "${head_commit}"
if [ -n "${branch_directory}" ]; then
    git -C "${main_directory}" worktree remove "${branch_directory}"
fi
gh api -X DELETE "repos/{owner}/{repo}/git/refs/heads/${branch}" > /dev/null 2>&1 || echo "remote branch ${branch} was already deleted"
git -C "${main_directory}" pull -q --ff-only
git -C "${main_directory}" branch -d "${branch}"
git -C "${main_directory}" log --oneline -1
