#!/usr/bin/env bash
# day284：发布 = 验收 -> subtree split -> push。
# publish.py 的拷贝流程在 day251 就停用了，但"发布前先跑验收"一直靠记性——
# day283 那次 DEFAULTS 漂移就是这么进去的（改完只跑 unittest）。
set -euo pipefail
# day285：`release.sh` 第一次跑挂了十几分钟——不是 split 慢、是 `git push` 在等
#         ssh 交互提示。BatchMode 让它立刻失败，ConnectTimeout 防止网络黑洞。
export GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=20}"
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
