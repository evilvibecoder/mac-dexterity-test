#!/bin/bash
# Puts the last commit into the test repository on GitHub (which has a short history of its own),
# with the build recipe where GitHub looks for it. Usage: bash mac/push_test_repo.sh "what changed"
set -e
cd "$(dirname "${BASH_SOURCE[0]}")/.."
URL=https://github.com/evilvibecoder/mac-dexterity-test.git
git fetch -q "$URL" main
PARENT=$(git rev-parse FETCH_HEAD)
export GIT_INDEX_FILE="$(git rev-parse --absolute-git-dir)/test-repo-index"
git read-tree HEAD
git update-index --add --cacheinfo "100644,$(git rev-parse HEAD:mac/github-build.yml),.github/workflows/mac.yml"
TREE=$(git write-tree)
rm -f "$GIT_INDEX_FILE"
C=$(git commit-tree "$TREE" -p "$PARENT" -m "$1" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
git push "$URL" "$C:refs/heads/main"
