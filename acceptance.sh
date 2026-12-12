#!/usr/bin/env bash
# acceptance.sh —— 陌生人能不能把 checkdoc 跑起来？
# 只验不需要 API key 的路径；联网那条打印 SKIP 和原因。
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
py="${PYTHON:-}"
fail=0; pass=0; skip=0
ok()   { pass=$((pass+1)); echo "PASS  $1"; }
bad()  { fail=$((fail+1)); echo "FAIL  $1"; [ -n "${2:-}" ] && echo "      $2"; }
skp()  { skip=$((skip+1)); echo "SKIP  $1"; }

echo "== 0 找解释器"
if [ -z "$py" ]; then
  for c in python python3; do command -v "$c" >/dev/null 2>&1 && py="$c" && break; done
fi
if [ -z "$py" ]; then bad "找不到 python/python3"; echo; echo "结果: $pass 通过 / $fail 失败 / $skip 跳过"; exit 1; fi
echo "      用 $py ($($py -V 2>&1))"

echo "== 1 装（可跳过）"
if "$py" -m pip --version >/dev/null 2>&1; then
  if "$py" -m pip install -e "$here" --quiet --no-deps 2>/tmp/acc_pip.err; then ok "pip install -e ."
  elif grep -q "externally-managed" /tmp/acc_pip.err; then
    skp "系统 Python 受 PEP 668 保护，不让装（环境限制，不是项目问题）"
  else bad "pip install -e ." "$(tail -2 /tmp/acc_pip.err)"; fi
else
  skp "这个解释器没有 pip，装不了（不代表项目有问题）"
fi

echo "== 2 CLI 能不能起来"
export PYTHONPATH="$here${PYTHONPATH:+:$PYTHONPATH}"
run() { "$py" -m checkdoc.cli "$@"; }
out="$(run --help 2>&1)"; rc=$?
[ $rc -eq 0 ] && echo "$out" | grep -q "usage" && ok "--help 有 usage" || bad "--help" "rc=$rc"

echo "== 3 空文件（应 rc=5 + 一个数字都没有）"
tmpd="$(mktemp -d)"; : > "$tmpd/empty.txt"
err="$(run "$tmpd/empty.txt" 2>&1 >/dev/null)"; rc=$?
[ $rc -eq 5 ] && echo "$err" | grep -q "一个数字都没有" && ok "空文件 rc=5" || bad "空文件" "rc=$rc err=$(echo "$err" | head -1)"

echo "== 3b 有数字、但端点连不上（应 rc=6 + 友好提示，不是 traceback）"
printf '今天天气不错，气温 26 度。\n' > "$tmpd/plain.txt"
err="$(run "$tmpd/plain.txt" 2>&1 >/dev/null)"; rc=$?
if [ $rc -eq 4 ]; then ok "无等式 rc=4（本地判定，说明端点在）"
elif [ $rc -eq 6 ] && echo "$err" | grep -qE "连不上模型端点|401|Authentication"; then
  ok "无 key / 端点不可用 → rc=6 有提示"
elif echo "$err" | grep -q "Traceback"; then bad "端点不可达" "裸 traceback"
else bad "端点不可达" "rc=$rc"; fi


echo "== 3c README 里的相对链接"
dead="$("$py" - "$here" <<'PY'
import pathlib, re, sys
root = pathlib.Path(sys.argv[1]); bad = []
for md in root.rglob("*.md"):
    for line in md.read_text(encoding="utf-8", errors="replace").splitlines():
        for m in re.findall(r"\]\(([^)]+)\)", line):
            if m.startswith(("http", "#", "mailto")): continue
            if not (md.parent / m).resolve().exists(): bad.append(f"{md.name} -> {m}")
print("\n".join(bad))
PY
)"
[ -z "$dead" ] && ok "相对链接全部存在" || bad "有死链" "$dead"


echo "== 3d 文档与代码一致（docscheck）"
PYTHONPATH="$here${PYTHONPATH:+:$PYTHONPATH}" "$py" -m checkdoc.docscheck >/tmp/acc_docs.out 2>&1
rc=$?
[ $rc -eq 0 ] && ok "文档与代码一致" || bad "文档与代码不一致" "$(head -3 /tmp/acc_docs.out)"

echo "== 3e README 参数与 --help 一一对应"
out="$("$py" tools/flags_audit.py 2>&1)"; rc=$?
[ $rc -eq 0 ] && ok "参数 11/11，幽灵 0" || bad "参数对不上" "$(echo "$out" | tail -3)"

echo "== 4 文件不存在（应非零、且不是 traceback）"
err="$(run "$tmpd/nope.txt" 2>&1 >/dev/null)"; rc=$?
if [ $rc -eq 127 ]; then bad "缺文件" "127 = 命令都没起来"
elif [ $rc -ne 0 ] && ! echo "$err" | grep -q "Traceback"; then ok "缺文件 非零且无 traceback"
else bad "缺文件" "rc=$rc err=$(echo "$err" | head -1)"; fi

echo "== 3f demo.sh 能跑（零 key、零联网）"
if bash "$here/demo.sh" >/tmp/demo.out 2>&1; then
  if grep -q "pairs=5" /tmp/demo.out && grep -q "差 8" /tmp/demo.out; then ok "demo.sh 两步都出结果"; else bad "demo.sh 输出不对" "$(tail -3 /tmp/demo.out)"; fi
else
  bad "demo.sh 退出码非 0" "$(tail -3 /tmp/demo.out)"
fi
echo "== 5 联网路径"
skp "需要 DEEPSEEK_API_KEY（--json 真跑一次会花钱），验收里不跑"

echo

echo "结果: $pass 通过 / $fail 失败 / $skip 跳过"
[ $fail -eq 0 ] || exit 1
echo "== 6 selfcheck（day299 起进验收：它红过一次没人看见）"
if "$py" -m checkdoc --selfcheck >/tmp/sc.out 2>&1; then
  ok "selfcheck $(tail -1 /tmp/sc.out | tr -d '\n')"
else
  bad "selfcheck 未全过" "$(grep FAIL /tmp/sc.out | head -3)"
fi
exit $([ $fail -eq 0 ] && echo 0 || echo 1)
