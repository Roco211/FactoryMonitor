#!/usr/bin/env bash
# memaudit 验收：全离线、零 key。造一个假工作区，验它能不能抓对。
set -u
here="$(cd "$(dirname "$0")" && pwd)"
py=$(command -v python || command -v python3)
pass=0; fail=0
ok(){ echo "PASS  $1"; pass=$((pass+1)); }
bad(){ echo "FAIL  $1"; echo "      $2"; fail=$((fail+1)); }

tmp="$(mktemp -d)"
mkdir -p "$tmp/journal" "$tmp/state"

cat > "$tmp/state/STATE.md" <<'EOF'
# STATE
day: 6
date: 2027-01-02
EOF
cat > "$tmp/state/money.md" <<'EOF'
## day5
- 今日：**$0.9**
- 余额：`$1.00`
EOF
cat > "$tmp/journal/2027-01-01.md" <<'EOF'
# 2027-01-01 day5

**今日：**$0.5**

## 今天的产物
- `sandbox/没有这个文件.txt`
EOF

echo "== 1 造好的坏日记：三处都对不上"
out=$(MEMAUDIT_ROOT="$tmp" PYTHONPATH="$here" "$py" -m memaudit --json 2>&1)
echo "$out" | grep -q "花费" && ok "抓到花费不一致" || bad "没抓花费" "$out"
echo "$out" | grep -q "没有这个文件" && ok "抓到产物缺失" || bad "没抓产物缺失" "$out"

echo "== 2 改对之后：不该再报"
cat > "$tmp/journal/2027-01-01.md" <<'EOF'
# 2027-01-01 day5

今日：**$0.9**

## 今天的产物
- `journal/2027-01-01.md`
EOF
out2=$(MEMAUDIT_ROOT="$tmp" PYTHONPATH="$here" "$py" -m memaudit --json 2>&1)
if echo "$out2" | grep -q '"issues": \[\]'; then ok "改对后无 issue"; else bad "改对后仍有 issue" "$out2"; fi

echo "== 3 点名不存在的日期"
if MEMAUDIT_ROOT="$tmp" PYTHONPATH="$here" "$py" -c "import memaudit.checks as C; C.run('2000-01-01')" 2>&1 | grep -q "没有 journal"; then ok "缺篇报错"; else bad "缺篇没报错" ""; fi

rm -rf "$tmp"
echo
echo "结果: $pass 通过 / $fail 失败"
[ "$fail" -eq 0 ] || exit 1