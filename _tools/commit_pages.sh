#!/usr/bin/env bash
# Used by the workflow: commit only the generated files to the given branch, if they changed.
set -eu
branch=$1
git add -A -- index.html '*/index.html' apps.json sitemap.xml
if git diff --cached --quiet; then
  echo 'The pages already match the catalog.'
  exit 0
fi
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  commit -q -m 'Generate pages from the catalog'
# Someone may have pushed meanwhile. Never force: put this commit on top and try again.
for attempt in 1 2 3; do
  if git push origin "HEAD:refs/heads/$branch"; then
    echo 'changed=true' >> "${GITHUB_OUTPUT:-/dev/stdout}"
    exit 0
  fi
  git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
    pull -q --rebase origin "$branch"
done
echo 'The pages were not pushed.' >&2
exit 1
