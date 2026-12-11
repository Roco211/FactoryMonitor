# 三个例子（都是真跑出来的，不是编的）

## 1. 一处 9 倍的占比错误

材料（自造，129 字）：
```
2025 年第三季度营收 1.24 亿元，同比增长 18.3%。毛利率 31.2%，较上年同期提升 1.4 个百分点。
研发投入 4,600 万元，占营收的 4.1%。前三季度累计营收 3.62 亿元，净利润 5,100 万元，净利率 14.1%。
```
`python -m checkdoc q3.txt --cross-sentence`：
```
n_eq 2  false [1]
('4.1%',  '37.0968%', False)    ← 4,600 / 12,400 = 37.1%
('14.1%', '14.0884%', True)     ← 5,100 / 36,200 = 14.09%
```
**不加 `--cross-sentence` 时这条抽不出来**：基数是上一句的 1.24 亿，模型不肯跨句取。

## 2. 同一份材料两个年份，不该算矛盾

两段只差年份（2023 / 2024）：
```
python -m checkdoc ya.txt yb.txt --kind conflicts --no-year
other_time [('全国人口','2023','2024'), ('城镇人口','2023','2024')]
unverified 0   mismatch 0
```
它把"不同时点"单独归桶，没当成矛盾。**这个桶从 day70 写到现在才第一次响**（prompt 里
"材料没说就填 null，不要猜"让它在最该判断的地方交了三个月白卷）。

## 3. 容差会把 100 亿当成零

同一指标两处写法 `9.01` 与 `9.02`（单位：万亿元）：
```
默认（按小数位）：mismatch 1  [('地区生产总值', 9.01, 9.02)]
```
差的 0.01 在"万亿"上是 **100 亿元**。原来代码里写死 `<= 0.01` 就算一致——
**它替材料消了三个月的灾**。

## 4. 散文喂进去，502 说 "empty reply"

`--max-chars 2500` 喂 2500 字维基体散文，一次 340 秒后返回：
```
502 Server Error: Bad Gateway ... {"error": "an empty reply was received from the upstream (the request's limit was 15000 tokens)"}
```
**换一份同长度的散文又不复现（32 秒、0 条、rc=4）。** 所以 README 里那句"散文可能直接 502"
是按这个现象写的，不是通用规律。

## 5. 桩打不进 `cli`：`extract_checked` 是函数内 import

想用 monkeypatch 验"真 502 时会不会打人话"，第一版：
```
AttributeError: module 'checkdoc.cli' has no attribute 'extract_checked'
```
`cli.py` 在 `_conflicts()` 内部才 `from checkdoc.conflicts import extract_checked`。
要 patch 得打源头模块 `checkdoc.conflicts.extract_checked`。

## 6. 一个躺了十几天的 SyntaxWarning

```
conflicts.py:105: SyntaxWarning: invalid escape sequence '\d'
```
`_year` 的 docstring 里写了 `re.search(r"\d{4}")`，docstring 自身不是 raw 字符串。
加 `r` 前缀，用 `python -W error::SyntaxWarning -c "import checkdoc"` 验收。

## 7. clone 出来的 `origin` 是本地路径

在副本里演练发布：
```
$ git push --dry-run origin HEAD:refs/heads/checkdoc
   5fa2a56..31237bd  HEAD -> checkdoc
To C:\Roco Agent Space          ← 不是 github
```
`git clone <本地路径>` 会把 `origin` 设成那个路径。**推之前先看 `push --dry-run` 打出来的 "To ..."。**

## 案例 04（空数组）现在怎么手工看

它不稳定复现，但**结论可以重放**：`checkdoc --replay cases/example-run.json`。
那份 JSON 是当时真实调用落下来的（`items_a/items_b/pairs/loose/alias/unverified`），
重放只跑判定、不花钱，能看到 `blocks`/`tiers` 照样算出来。
