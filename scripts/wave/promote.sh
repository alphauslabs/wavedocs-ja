#!/usr/bin/env bash
# Merge wave-next (the staging branch for Wave articles) into main and push.
# Called by .github/workflows/promote-wave.yml when the app (wave-apps) is released to prod. Also works locally.
#
# PRs for Wave articles go to wave-next. Anything on main is published immediately,
# so Wave articles are merged into main together at app release time, never ahead of the UI they describe.
#
# - If wave-next has no commits missing from main, do nothing
# - If the merge conflicts, stop without pushing (resolve by hand)
# - Build the merged result and stop without pushing if the Wave articles have problems
# - With DRY_RUN=true, merge and check only; do not push
# - If the push is rejected because someone else pushed meanwhile, refetch and retry (up to 3 times)
set -euo pipefail
cd "$(dirname "$0")/../.."

DRY_RUN="${DRY_RUN:-false}"
MKDOCS="${MKDOCS:-mkdocs}"
OUT="${GITHUB_OUTPUT:-/dev/null}"
SITE_DIR="$(mktemp -d)"

for attempt in 1 2 3; do
  git fetch -q origin main wave-next
  git checkout -q -B main origin/main

  if git merge-base --is-ancestor origin/wave-next origin/main; then
    echo "wave-next に、main に無いコミットは無い。何もしない"
    echo "promoted=false" >> "$OUT"
    exit 0
  fi

  echo "main に入れるコミット:"
  git log --oneline origin/main..origin/wave-next

  if ! git merge -q --no-ff --no-edit -m "Wave の記事を公開する（wave-next を main へ）" origin/wave-next; then
    echo "❌ マージがぶつかった。ぶつかったファイル:"
    git diff --name-only --diff-filter=U
    git merge --abort
    echo "wave-next に main を取り込む PR を出して直してから、もう一度動かす"
    exit 1
  fi

  echo "マージした結果をビルドして検査する"
  "$MKDOCS" build -d "$SITE_DIR" 2>&1 | python3 scripts/wave/check.py

  if [ "$DRY_RUN" = "true" ]; then
    echo "DRY_RUN なので push しない"
    echo "promoted=false" >> "$OUT"
    exit 0
  fi

  if git push -q origin main; then
    echo "✅ main に入れた"
    echo "promoted=true" >> "$OUT"
    exit 0
  fi
  echo "push が弾かれた（ほかの push と重なった）。取り直してやり直す（$attempt 回目）"
  sleep 5
done

echo "❌ 3 回やり直しても push できなかった"
exit 1
