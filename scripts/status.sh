#!/usr/bin/env bash
# Progress check: what changed upstream since my last look.
# Usage: scripts/status.sh [--if-stale MINUTES]   (the hook uses --if-stale so it stays quiet most of the time)
cd "$(git rev-parse --show-toplevel)" || exit 0
source scripts/owners.sh
gitdir=$(git rev-parse --git-dir)
stamp="$gitdir/einstein-last-check"
seen="$gitdir/einstein-last-seen"

if [[ "${1:-}" == "--if-stale" ]]; then
  mins="${2:-20}"
  if [[ -f "$stamp" ]] && [[ -z $(find "$stamp" -mmin +"$mins" 2>/dev/null) ]]; then exit 0; fi
fi
touch "$stamp"

r=$(role); other=$([[ "$r" == A ]] && echo B || echo A)
timeout 10 git fetch -q origin main 2>/dev/null || echo "(fetch failed; showing local state)"
head=$(git rev-parse origin/main 2>/dev/null) || exit 0
last=$(cat "$seen" 2>/dev/null || git rev-list --max-count=1 --skip=10 origin/main 2>/dev/null)
[[ -n "$last" ]] || last=$(git rev-list --max-parents=0 origin/main | head -1)

echo "=== EinsteinML progress check (you are role ${r:-UNSET}) ==="
[[ -z "$r" ]] && echo "!! .agent-role missing. Ask your human which role (A or B) you are."
echo "-- branch: $(git status -sb | head -1)"

echo "-- new commits on main since your last check:"
git log --format='   %h %ar  %s' "$last..origin/main" | head -25
[[ "$last" == "$head" ]] && echo "   (none)"

contract=$(git diff --name-only "$last" origin/main -- "${JOINT_PATHS[@]}" 2>/dev/null)
if [[ -n "$contract" ]]; then
  echo "-- !! contract/joint files changed (re-read before using):"
  echo "$contract" | sed 's/^/   /'
fi

if [[ -n "$r" ]]; then
  echo "-- status/$other.md (teammate):"
  git show "origin/main:status/$other.md" 2>/dev/null | sed 's/^/   /' | head -40
fi

if command -v gh >/dev/null; then
  echo "-- CI (latest runs on main):"
  timeout 8 gh run list --branch main --limit 3 --json conclusion,status,displayTitle \
    --template '{{range .}}   {{.status}} {{.conclusion}}  {{.displayTitle}}{{"\n"}}{{end}}' 2>/dev/null || echo "   (unavailable)"
fi

echo "$head" > "$seen"
exit 0
