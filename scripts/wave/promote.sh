#!/usr/bin/env bash
# wave-next（Wave の記事の待機ブランチ）を main にマージして push する。
# アプリ（wave-apps）を prod に出したときに .github/workflows/promote-wave.yml から呼ばれる。手元でも動く。
#
# Wave の記事の PR は wave-next に入れる。main に入ると即公開されるので、
# 画面より先に記事が出ないよう、アプリのリリースのときにまとめて main へ入れる。
#
# - wave-next に main に無いコミットが無ければ、何もしない
# - マージがぶつかったら止める（手で直す）。push はしない
# - マージした結果をビルドし、Wave の記事に問題があれば止める。push はしない
# - DRY_RUN=true なら、マージと検査だけして push しない
# - push が他の人の push と重なって弾かれたら、取り直して 3 回までやり直す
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
