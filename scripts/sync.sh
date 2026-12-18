#!/usr/bin/env bash
# Commit -> pull --rebase -> checks -> push. Usage: scripts/sync.sh "area: what changed"
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
source scripts/owners.sh

msg="${1:-}"
[[ -n "$msg" ]] || { echo "usage: scripts/sync.sh \"area: what changed\""; exit 2; }
r=$(role)
[[ -n "$r" ]] || { echo "No .agent-role. Ask your human: echo A > .agent-role (or B)"; exit 2; }

git add -A
if [[ "${ALLOW_FOREIGN:-0}" != "1" ]]; then
  foreign=()
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    is_allowed "$r" "$f" || foreign+=("$f")
  done < <(git diff --cached --name-only)
  if (( ${#foreign[@]} )); then
    echo "REFUSED: staged files outside role $r's paths (see AGENTS.md section 0):"
    printf '  %s\n' "${foreign[@]}"
    echo "Unstage them (git restore --staged <f>), or rerun with ALLOW_FOREIGN=1 if your human approved."
    exit 3
  fi
fi

if git diff --cached --quiet; then
  echo "Nothing new to commit; syncing anyway."
else
  git commit -q -m "[$r] $msg"
  echo "Committed: [$r] $msg"
fi

if ! git pull -q --rebase origin main; then
  echo
  echo "REBASE CONFLICT. See AGENTS.md section 1: resolve, then 'git rebase --continue' and rerun sync."
  git status -s
  exit 4
fi

if ! scripts/check.sh; then
  echo
  echo "CHECKS FAILED after rebase. Not pushed. Fix it if it's in your area; otherwise note it in status/$r.md and tell your human."
  exit 5
fi

git push -q origin HEAD:main
echo "Pushed $(git rev-parse --short HEAD) to main."
if [[ -z $(git log -5 --format=%h -- "status/$r.md") ]]; then
  echo "Reminder: status/$r.md wasn't touched in your last 5 commits. Update it."
fi
