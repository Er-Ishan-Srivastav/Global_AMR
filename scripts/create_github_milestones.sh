#!/usr/bin/env bash
set -euo pipefail

if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI (gh) is required." >&2
  exit 1
fi
OWNER_REPO="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
for ITEM in "S0|Day 2" "S1|Day 4" "CP1|Day 5" "CP2|Day 10" "CP3|Day 13" "v1.0|Day 15"; do
  TITLE="${ITEM%%|*}"
  DESCRIPTION="${ITEM#*|}"
  EXISTING="$(gh api "repos/${OWNER_REPO}/milestones?state=all" --paginate --jq ".[] | select(.title == \"${TITLE}\") | .number" | head -n 1)"
  if [[ -n "${EXISTING}" ]]; then
    echo "Milestone already exists: ${TITLE} (#${EXISTING})"
  else
    gh api --method POST "repos/${OWNER_REPO}/milestones" \
      -f title="${TITLE}" -f description="${DESCRIPTION} checkpoint"
    echo "Created milestone ${TITLE}"
  fi
done
