#!/usr/bin/env bash
# day284：发布 = 验收 -> subtree split -> push。
# publish.py 的拷贝流程在 day251 就停用了，但"发布前先跑验收"一直靠记性——
# day283 那次 DEFAULTS 漂移就是这么进去的（改完只跑 unittest）。
set -euo pipefail
msg="${1:?用法: release.sh \"提交信息\"}"
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(git -C "$here" rev-parse --show-toplevel)"
cd "$here"
echo "== 1/3 验收"
bash acceptance.sh
echo "== 2/3 subtree split"
branch="pub-checkdoc-$$"
git -C "$repo" subtree split -P packages/checkdoc -b "$branch" >/dev/null
echo "== 3/3 push"
git -C "$repo" push fm "$branch:checkdoc"
git -C "$repo" branch -D "$branch" >/dev/null
echo "done: $msg"
