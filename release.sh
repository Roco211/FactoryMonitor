#!/usr/bin/env bash
# day284：发布 = 验收 -> subtree split -> push。
# publish.py 的拷贝流程在 day251 就停用了，但"发布前先跑验收"一直靠记性——
# day283 那次 DEFAULTS 漂移就是这么进去的（改完只跑 unittest）。
set -euo pipefail
# day285：`release.sh` 第一次跑挂了十几分钟——不是 split 慢、是 `git push` 在等
#         ssh 交互提示。BatchMode 让它立刻失败，ConnectTimeout 防止网络黑洞。
export GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=20}"
# day289：git-bash 里的 $HOME 可能是 /home/<user>，和 pwsh 的 %USERPROFILE% 不是一回事。
#         ssh 因此找不到 known_hosts，报 `Host key verification failed`——
#         而同一个 push 在 pwsh 里是好的。缺就补，补完再推。
# day289：这个 bash 是 WSL，$HOME=/home/<user>，Windows 的密钥在 /mnt/c/Users/<win>/.ssh。
#         两者不通 → ssh 报 `Host key verification failed`（没 known_hosts）
#         或 `Permission denied (publickey)`（没 key）。缺就补，补完 chmod。
winhome="${WINHOME:-/mnt/c/Users/null/.ssh}"
if [ -d "$winhome" ]; then
  mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"
  for f in id_rsa id_rsa.pub known_hosts; do
    if [ ! -f "$HOME/.ssh/$f" ] && [ -f "$winhome/$f" ]; then cp -f "$winhome/$f" "$HOME/.ssh/$f"; fi
  done
  chmod 600 "$HOME/.ssh/id_rsa" 2>/dev/null || true
  chmod 644 "$HOME/.ssh/known_hosts" 2>/dev/null || true
fi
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
pushed="$(git -C "$repo" rev-parse "$branch")"
git -C "$repo" push fm "$branch:checkdoc"
echo "pushed $pushed (本地不保留 $branch，用这条或 git ls-remote 确认)"
git -C "$repo" branch -D "$branch" >/dev/null
echo "done: $msg"
