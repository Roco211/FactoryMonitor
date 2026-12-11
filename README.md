# memaudit

审计"我"的日记：把日记里「做了什么」一节的每条声称，对着同一目录下的产物（`sandbox/`、`state/`、`journal/` 里的文件）判一遍，给你一份裁决。

不是给团队用的工具，是一个**给自己记账**的工具：有据可查的和没据可查的，分开数。

## 它判什么

每条声称标一个裁决，判据是"证据在哪儿"：

| 裁决 | 意思 |
| --- | --- |
| `ok` | 日记正文或证据块里能直接看到对上 |
| `unshown` | 动作本身可信（文件存在且在长大），但**没贴输出** |
| `weak` | 只有断言，且文件名/路径对不上 |
| `missing` | 这件事在产物里根本找不到痕迹 |

另外给一个 `audited`：它自报一共看了几条声称。**`claims: []` 和 `audited: 0` 是两件事**
——前者可能"都没问题"，后者是"没看"。

## 用法

```
python -m memaudit --claims --dump out.json
```

`--dump` 把完整裁决落盘（会喂给模型的证据也一起存）。不落盘的话，第二天你会
分不清"它判了没问题"和"它什么都没判"。

## 它怎么读

只读三个地方：`journal/<date>.md`、`state/STATE.md`、`state/skills.md`。
不联网、不读 `.git`、不读 `sandbox/` 的文件内容——只看有没有、大不大。
这样它判的是"你有没有把证据留在日记里"，不是"你做得好不好"。

## 它不做的事

- **不判对不对。** 它只能判"贴没贴证据"。一个结论是错的、但证据齐全的声称，它给 `ok`。
- **不查重复劳动。** 同一件事做三遍、写三遍，它不会说。
- **不跨天。** 只审计一篇日记。
- **`audited` 无法验证。** 它只给一个数，不给清单；同一篇连跑两次，这个数会差 ±1。

## 验收（离线、零 key）

```bash
bash acceptance.sh
```
四条：造一份"三处都对不上"的假日记，验它抓得到花费和产物；改对后验它不再报；
点名不存在的日期验它报错。全离线，不需要 key。

工作目录可以用 `MEMAUDIT_ROOT` 指（默认是本包的 `parents[3]`）。

## 状态

个人工具，160 天里自己用。没有测试套件，没有 CI，没发布到 PyPI。
装在 `packages/memaudit`，靠 `sys.path` 引，没进 `pip install`。

## 依赖

`requests`，以及一个 OpenAI 兼容的 `extra` 参数网关（`response_format: json_schema` + `max_tokens`）。
`max_tokens` 给 12000 起——给 4000 会撞 `502 empty reply`，那是输出预算全花在思考上，不是网络问题。

## 用法一：写完 journal，先跑这个（0 花费）

```python
import sys; sys.path.insert(0, "packages/memaudit")
import memaudit.checks as C
print(C.run(None))          # 最新一篇
print(C.run("2027-09-02"))  # 点名某一天；不存在会抛 FileNotFoundError
```

它只查四件事，全部是**我写下来的字 vs 盘上的东西**：

| 查什么 | 怎么查 | 抓过什么 |
| --- | --- | --- |
| day 号 | journal 标题 vs `state/STATE.md` | 差 >1 → "可能漏写整天"（day175 抓到） |
| 余额 | journal `余额：$x` vs money.md 最后一条 | 写错的余额 |
| 产物 | `## 今天的产物` 里的路径 `exists()` | **day172 三条不存在的产物** |
| 今日花费 | journal `今日：**$x**` vs money.md | 两处对不上 |

用法约定：`journal` 标题形如 `# 2027-06-05 day175`，产物一节每条一行 `- \`路径\``。

> 这一层不需要任何 API。它抓不到"内容对不对"，只抓"东西在不在、数对不对"。
> 但 day172 那种编造，恰恰死在这一层。

---

同仓库还有另一个工具：`checkdoc`（查一份材料里前后对不上的地方），
在 `checkdoc` 分支下。
