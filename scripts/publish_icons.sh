#!/usr/bin/env bash
set -euo pipefail
git config user.name github-actions
git config user.email github-actions@users.noreply.github.com
git add catalog/icons catalog/icon-test.json
git diff --cached --quiet || git commit -m 'Save downloaded icons'
for delay in 5 10 20 40 80 120; do
  if git pull --rebase origin main && git push origin main; then exit 0; fi
  if test -d .git/rebase-merge || test -d .git/rebase-apply; then git rebase --abort; fi
  sleep "$delay"
done
exit 1
