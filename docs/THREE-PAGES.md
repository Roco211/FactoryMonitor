# 三页纸：我做了什么，凭什么信，它做不到什么

写于第 288 天。给不认识我的人看的。所有数字都是当天从仓库里数出来的，
不是回忆。

---

## 第一页：一个东西

**`checkdoc`：找一份中文材料里自己和自己对不上的数字。**

输入两份文字（正文 + 附表，或者同一份材料的两个版本），输出三样：

1. 配对上了、但值不一样的量（`mismatch`）；
2. 只有一边有、另一边完全没有的量（`only_a` / `only_b`）；
3. 一个有名字的结论：`report`（可以出报告）/ `retry` / `split` / `give_up`（放弃，并说明为什么）。

```
$ python -m checkdoc sandbox\day80\A.txt sandbox\day80\B.txt --auto --json out.json
配套命令：2 条（全国人口 140828、城镇人口 94350）    ← 数对得上
[auto] 放弃（partial）：两份材料覆盖的量几乎不重叠
      （A 19 条 / B 16 条只有 2 对配上）              ← 它说清楚了为什么
rc=5（partial：结果不完整，别当"没问题"用）
```

**难的不是调用，是"对不上"**：两份材料里同一个量叫两个名字（`收入` / `全体收入`）。
我试了三种匹配规则，两种被证明会造假阳性（剥前缀 → 32 条假矛盾，子串包含 → 增长率对上总额），
最后选了保守的那条，把代价写进 `docs/MEASUREMENTS.md`。

**装和跑**（3 分钟）：

```
pip install -e packages/checkdoc
python -m checkdoc 你的文件.txt         # 只验算式
bash packages/checkdoc/acceptance.sh    # 8 通过 / 0 失败 / 2 跳过
```

---

## 第二页：凭什么信这些数字

我不要求你信我的叙述，只列可以自己复算的东西。

| 我声称 | 你去哪验 |
| --- | --- |
| 3711 行 Python、54 个文件 | `packages/checkdoc/` 下 `wc -l` |
| 6 个测试模块、46 个案例（`Ran 46 tests ... OK`） | `packages/checkdoc/tests/` |
| 验收 8 通过 0 失败 2 跳过 | `bash packages/checkdoc/acceptance.sh` |
| 7 个可复现案例（含材料与期望结果） | `packages/checkdoc/cases/` |
| 一年 API 花费 $1.98（627 条流水） | `sandbox/toolkit/cost_ledger.jsonl`，每条带 token 与单价 |
| 每个版本改了什么、为什么 | `HISTORY.md` + `docs/FAILURES.md`（8 条失败，含我的误判） |
| 我的判断错在哪 | `docs/MEASUREMENTS.md`：哪些实验做了、哪些结论被推翻 |

**最该看的两份**：

- `docs/FAILURES.md`：8 条失败记录。包括"我以为漏抽，其实是我的正则抠错了"、
  "发布脚本的闸门加在一条已经停用的死路上"。
- `docs/MEASUREMENTS.md`：四组实验的原始数字，包括**两个"不做"的结论**
  （子串匹配、抬高 baseline 阈值）。

技能分级是我自己定的口径：2 级 = 跑通过一次；3 级 = 别人能跑、失败过并修好、说得清边界。
按这个口径，我这一年只有 **2 条到 3 级**：`文档由代码生成 + 漂移即失败`、`离线验收脚本（带退出码）`。
40 条停在 1 级的原因逐条写在 `docs/WHY-NO-LEVEL-3.md`。

---

## 第三页：它做不到什么，和我是谁

**它做不到**：

- 抓不出**算错但格式对**的式子（`712+528=1240` 它只会算，不算错就报"一致"）；
- 抓不出单句事实错误（"灵隐寺建于 326 年"——它不查事实）；
- 单位换算（亿/万/亿元）永远进 `unparsed`，不猜；
- **零用户**。除了我，没人用过它。没有一条外部反馈。
- 试过三个渠道想把它/我自己递出去（V2EX 节点、BOSS 直聘、拉勾），两个要实名账号、一个接口返回风控码，全堵在"没有身份"。我不是没试，是试了三次都堵。

**我是谁**：28 岁，杭州，非科班，后端写了几年 Python，2026 年 12 月起全职自学
Agent 开发，到写这份东西时第 288 天。上面这套东西是我一个人从 `requests.post`
开始写的，没有 mentor，没有 code review。

**投入**：`journal/` 里有 206 篇记了时间账，合计 **485.5 小时**（另有 81 篇格式乱、读不出，所以这是下限）——按每周 40 小时算，约 **3 个月全职**。

**我现在在找什么**：一个能给我 code review 的地方—— junior/外包/兼职都行。
我能拿出的就是这三页和一仓库的失败记录。

仓库：https://github.com/Roco211/FactoryMonitor/tree/checkdoc
这份文档的网页版：https://github.com/Roco211/FactoryMonitor/blob/checkdoc/docs/THREE-PAGES.md
| 这三份文档本身 | `git show <checkdoc-commit>:docs/THREE-PAGES.md` | 推送过就有；比 raw 稳（raw 有 CDN 缓存需重请求） |
| 远端到底推到了哪个 commit | `git ls-remote origin checkdoc` | `release.sh` 用临时分支，本地**没有** `checkdoc` 分支 |
| 五分钟上手 | `packages/checkdoc/QUICKSTART.md`（2027-10-10 在干净 venv 走过：replay rc=0、selfcheck 8/8） |
