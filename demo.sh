#!/usr/bin/env bash
# demo.sh —— 不用 key、不联网，30 秒看到 checkdoc 在做什么。
# 用法：bash demo.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
py="${PYTHON:-}"
if [ -z "$py" ]; then
  for c in python3 python py; do command -v "$c" >/dev/null 2>&1 && py="$c" && break; done
fi
[ -n "$py" ] || { echo "找不到 python3/python"; exit 1; }
cd "$here"

echo "== 1. 回放一份已经跑过的结果（零花费）"
"$py" -m checkdoc --replay "$here/cases/example-run.json" || true

echo
echo "== 2. 它为什么没报那一条：看差值"
"$py" - "$here/cases/example-run.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
for p in d["pairs"]:
    a, b = float(p["a"]), float(p["b"])
    if abs(a - b) > 1e-9:
        print(f"  {p['key']}: {p['a']} vs {p['b']}  差 {abs(a-b):g}")
print("  （差值小于容差的不进 mismatch）")
PY
