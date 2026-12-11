# checkdoc

**一句话**：给它一份带数字的文档，它把里头的算式抄下来、自己算一遍，告诉你哪条对不上。

**给谁**：要核对报告/年报/新闻稿里数字的人。
**不做什么**：不判断"这句话是不是事实"，只做算术与同量比对。

## 三十秒例子

```powershell
python -m checkdoc 三季报.txt --cross-sentence
```

```
n_eq 2  false [1]
[('4.1%', '37.0968%', False), ('14.1%', '14.0884%', True)]
```

材料写"研发投入 4,600 万元，占营收的 4.1%"，营收 1.24 亿——实算是 **37.1%**，差 9 倍。
这条错误是加 `--cross-sentence` 才抓到的（基数在上一句，见「已知的限制」）。


对一份材料做数值验算：把写出来的算式抄下来、自己算一遍、比一比对不对。
两份材料时，还能对同一批"量"的两次陈述比一比（`--kind conflicts`）。

## 给谁用

- **我自己**：拿到一份报告/公报，想快速知道里头哪些数字对不上。
- **任何要核对两份材料里同一组数字的人**：年报与新闻稿、两种口径的统计表、翻译前后。
- **不适合**：需要"判断这句话是不是事实"的场合。它只做算术与同量比对，不做事实核查。

## 怎么装

```powershell
pip install -e packages\checkdoc     # 可选；不装也能用 python -m checkdoc
python -m checkdoc --help
```

需要 Python 3.11+ 与一个能用的端点（`DEEPSEEK_BASE_URL` + `DEEPSEEK_API_KEY`，
或 `sandbox\toolkit\llm_endpoint_pollinations.json` 那条免费匿名路）。

## 一个最小例子

```powershell
python -m checkdoc sandbox\day84\tiny.txt --json out.json
```

```
{n_eq: 1, stated: "2487 / 6548 = 38.0%", computed: 37.9817%, ok: true}
```

## 容差怎么理解（实测）

`--tol-rel` 的单位是**百分数**，内部除以 100。拿 9.01 与 9.02（相对差 0.111%）实测：

| `--tol-rel` | 内部 `tol_rel` | 判定 |
|---|---|---|
| 0（默认） | 0 | 矛盾 |
| 0.01 | 0.0001 | 矛盾 |
| 0.05 | 0.0005 | 矛盾 |
| 0.2 | 0.002 | **一致** |
| 1.0 | 0.01 | 一致 |

默认 0 的意思是"只认 `_same` 的按小数位容差"，**不比相对差**。
1. **验算数字**：把材料里的式子（`712 + 528 = 1,240`）抽出来，逐条算一遍，看写着的值对不对。
2. **找矛盾**：两份材料（比如正文和附表）里同一个量给了不同的值。

两个 kind 都是"模型只抄、程序算、模型判"的三段式。**它不负责判断这个数字在业务上有没有意义**，只负责"写着的"和"算出来的"对不对得上、两份材料对不对得上。

## 安装

```powershell
pip install -e packages\checkdoc
checkdoc --help
checkdoc --version      # 0.1.0
```

**它现在能装到别的目录了**（day77 之前不行：`verify.py` 里写死了 `C:\Roco Agent Space\sandbox\toolkit`，
换台机器必炸）。要验：

```powershell
pip install --no-deps --target $env:TEMP\checkdoc_test packages\checkdoc
cd C:\; $env:PYTHONPATH="$env:TEMP\checkdoc_test"; python -c "import checkdoc.verify"
```

## 三分钟验收（这是 day108 的真实输出，不是我编的）

```powershell
checkdoc sandbox\day87\seg_a.txt sandbox\day87\seg_b_tab.txt --kind conflicts --json out.json --year 2024
```

```json
{
  "n_a": 3, "n_b": 2, "pairs": 2,
  "mismatch": [
    {"key": "地区生产总值", "year": "2024", "a": 9.01, "b": 9.02,
     "a_quote": "地区生产总值 9.01 万亿元",
     "b_quote": "地区生产总值（万亿元）9.02"},
    {"key": "年末人口", "year": "2024", "a": 6670, "b": 6669,
     "a_quote": "年末常住人口 6670 万人",
     "b_quote": "年末常住人口（万人）6669"}
  ],
  "other_time": [],
  "only_a": ["地区生产总值增长率"],
  "warn": null
}
```

这两条就是手写材料里埋的：9.01 vs 9.02（"万亿元"下差 100 亿）、6670 vs 6669（差 1 万人）。
**注意 `only_a` 里那条"增长率"不是漏报**，是 B 表里没有这个量——没有的东西不配对。

## 配置（不配就跑不起来）

没有配置文件，只读环境变量：

| 变量 | 说明 | 我这台机器上的值 |
|---|---|---|
| `CHECKDOC_BASE_URL` | OpenAI 兼容端点（末尾不要带 `/chat/completions`） | `http://127.0.0.1:3425/v1` |
| `CHECKDOC_API_KEY` | Bearer token | `magpie`（本地代理的假 key） |
| `CHECKDOC_MODEL` | 模型名（必须是端点认识的完整名） | `opencode-go/deepseek-v4.1-flash` |
| `CHECKDOC_LEDGER` | 台账 jsonl 路径 | 默认 `~/.checkdoc/cost_ledger.jsonl` |

> 这里原来写着"填 DeepSeek 的 sk- key"，是错的。我这台机器上跑的全是**本地代理**，
> key 是 `magpie`，不是任何厂商的真 key；真拿一个 `sk-` 开头的东西填进去反而会 401。
> 任何 OpenAI 兼容端点都行，但**端点必须支持 `response_format: json_schema`**——不支持的话
> `conflicts` 的严格模式会退化成 `json_object`（`meta.fallback=True`）。

> 台账是**一本还是两本**：包只认 `~/.checkdoc/cost_ledger.jsonl`；
> `sandbox\toolkit\cost_ledger.jsonl` 那本是我做实验用的。两本不合，各算各的
> （分开是因为实验台账里有很多不花钱的回放，混在一起分不清）。

> 改了包结构（比如新加 `__init__.py`）之后**必须重装一次**：
> editable 安装的 finder 是安装时生成的，不重装的话 Python 仍然按旧结构去找模块。
> 今天就踩过：加了 `__init__.py` 但 `checkdoc.__file__` 还是 `None`（命名空间包），`__version__` 取不到。

## 用法

```powershell
# 验算（默认 kind）
checkdoc 材料.txt

# 找矛盾：A 是正文，B 是附表
checkdoc --kind conflicts 正文.txt 附表.txt

# 落盘
checkdoc 材料.txt --json out\numbers.json
checkdoc --kind conflicts A.txt B.txt --json out\conflicts.json
```

`--max-chars`（默认 1500）：只取材料前 N 个字符。**默认值偏小**，长材料要显式调大。
`--json` 指向的目录不存在时会自动创建（day72 之前会在钱花完之后崩）。

## 报告里怎么读

### numbers

| 字段 | 意思 |
|---|---|
| `n_eq` / `n_checked` | 抽出几条式子 / 实际验算了几条 |
| `false` | 算下来"写着的值 ≠ 算出来的值"的式子编号 |
| `fixed` | 模型判 false，但程序复核在容差内 → 改判 true |
| `suspect` | 模型判 true，但程序复核数值差超容差 |
| `unparsed` | **抠不出数字的式子**（不再是静默消失，见下） |

容差由"写出来的那个数打印了几位小数"决定（`0.5 × 10^-位数`），不写死。

### conflicts

| 字段 | 意思 |
|---|---|
| `pairs` | 按"量名 + 年份"配上的对数 |
| `mismatch` | **两侧年份都已知、且值不等** → 这才是矛盾 |
| `unverified` | 有一侧没有年份（比如表格没有年份列）→ **不是矛盾，也不是一致** |
`--json` 的输出里多一个 `diag`：`secs` / `calls` / `out_tokens` / `tries` / `degraded`。
它只有诊断用途，不参与判定——day113 想回头查一次 79 秒，旧结果里没有这些字段，查不了。

| `other_time` | 两侧年份都已知但不同 → 不同时点，不算矛盾 |
| `only_a` / `only_b` | 只在一边出现的量 |

`unverified` 里每条带 `hint`：当 B 的值跟 A 的任何年份都不相等时，会写一句"值得人工看一眼"。

**为什么单列 `unverified` 而不是直接报矛盾**：day64 把真矛盾精确率做到 1/3，三条里两条是"不同年份被当成矛盾"。
处理方式是**降级并说明原因**，不是"报得更响"。

## 精度（诚实版）

只写我自己跑过的，**没有跑过的空白不填**。按材料性质分三栏——
**别把"手写材料"和"真实材料"读成同一件事。**

| 材料性质 | 场景 | 材料 | 次数 | 结果 |
|---|---|---|---|---|
| **真实** | numbers：2024 统计公报 人口/就业段 | `A.txt` 289 字 | 2 | `n_eq 8`、`false []`（day82 修 `firstnum` 后 8/8 可判） |
| **真实** | conflicts：公报正文 + 表 1 | `A.txt` / `B.txt` | 1 | `pairs 1`、`mismatch 0`——0 误报，但两段共有量只有 2 个 |
| **真实** | conflicts：公报人口段 vs 居民收支表（跨来源） | `A.txt` / `seg_table.txt` | 1 | `pairs 0` → `warn: no_comparable_quantity`；两份材料本来不重叠 |
| 手写 | conflicts：正文 vs 附表（GDP/人口两值不一致） | `seg_a.txt` / `seg_b_tab.txt` | 4 | `mismatch 2`（day92 修 `_year` 后稳定；之前 `mis 1` 是年份字段被填成值） |
| 手写 | conflicts：正文 vs 正文 | `seg_a.txt` / `seg_b_txt.txt` | 2 | `mismatch 2` |
| 手写 | conflicts：4 行表 | `seg_b4.txt` | 1 | `n_b 4`、`tries [4]`、`mismatch 2` |
| 手写 | conflicts：14 行表 | `seg_b14.txt` 332 字 | 1 | `n_b 14`、`tries [14]`、`mismatch 0`（`--no-year`，标题年份没继承） |
| 合成 | conflicts：同指标一对、只改一个数 | `syn_a.txt` / `syn_b.txt` 94 字 | 1 | `pairs 4`、`mismatch 1`（94350/94358）——抓到了预埋差异 |

**真实材料里"同指标、两份独立来源"的样本：0 份。** 跨来源这条线目前只在合成材料上验证过。

### 一些数字（不是精度，是花的钱）
- 14 行表：38 秒、`out=3104` 个输出 token、`$0.0019`。
- 两份 94 字的合成段：34 秒、`$0.0017`。

### 四个桶现在各是什么状态（空桶清单）

报告里除了 `mismatch`，还有几个"不算矛盾但要说一声"的桶。**它们大部分现在是空的，空不等于没事。**

| 桶 | 装什么 | 触发条件 | 到今天为止触发过 |
|---|---|---|---|
| `unverified` | 有一侧年份缺失、判不了是不是同一时点 | `_year()` 返回 `?` 且两侧至少有一侧是 `?` | 有（`--no-year` 时 2 条；真实材料上 0 次） |
| `other_time` | 两侧年份不同 | 两侧都读出了年份且不相等 | **day107 起有**（改完年份提示词后，2023 vs 2024 两段稳定出 2 条；此前 0 次是因为模型把 year 填 null） |
| `loose` | 名字只差地区前缀、值不同 | `_strip_region` 后能对上，且值不相等 | **1 次/2 次尝试**（day93 造对撞材料时触发，之后没再出现） |
| `alias` | 名字只差前缀、值相同 | 两套归一化后能对上，且值相等 | 只在合成材料上（2 对） |

**为什么把它们列出来**：一个从不触发的桶和一个"检查过、没问题"的桶，在报告里长得一模一样。
`other_time` 至今 0 次，要么是材料里没有跨年同量，要么是我的年份读法有洞——**我没分出来。**

### 没做到的

- **表格材料的"矛盾"只在手写材料上抓到过**：`seg_b_tab`（我手写的两张小表）稳定 `mismatch 2`；
  真实公报的表格还没造出过一对真矛盾（真实材料里"同指标两份来源"的样本是 0 份）。
- **同一份材料换一次运行，年份可能读不出来**（day68 vs day70）。所以上面这张表的"1 次""3 次"是**运行次数**，不是"三次都这样"。
- **`only_a`/`only_b` 里的量名是模型写的原始名**，同一个量写法不同就会被拆成两个（day63：正文"名义增长率" vs 表格"比上年增长"）。

### 我已经改掉的坏东西（留档，免得下次又犯）

- `except: continue` 让抠不出数的式子静默消失（day75 改成 `unparsed`）。
- 装好的包用 `sys.path.insert` 引工作区脚本（day75 把 `verify` 搬进包里）。
- `--json` 在目录不存在时崩在**钱已经花完之后**（day72 加 `_json` 自建目录）。
- 塌缩检测：抽出的条数掉到 baseline 一半以下时重抽，仍塌就整体标 `degraded`，**degraded 的结果不进报告**（day67）。

## 成本

一次 `conflicts` 大约 2 次模型调用：正文 300–600 字时约 `$0.01`，表格材料约 `$0.011`。
一次 `numbers` 8 条式子约 `$0.004`。

**失败也计费**：HTTP 502 + 空回复那次照样扣了 `$0.0096`。

## 范围说清楚（它不做什么）

- `numbers` 只验**式子**：`A + B = C`、`A / B = C%` 这种。一句"某市常住人口 2487 万人"
  没有算式，它不查——也不假装查过。**一段全是数字、没有等式的话，抽出 0 条式子，
  退出码是 `4`（没得验），不是"全部通过"**（day116 实测：三个数字的那段话，`rc=4`）。
- 编码只认 **utf-8 / gbk**。其它编码会明确报错，不去猜。
- `conflicts` 只比"同一个量"：量名相同、年份相同才配对。跨来源（全国 vs 某省）同量不同值
  不是矛盾，现在没有"主体"字段，别拿它做这种对比。
- **材料里一个年份都没写时，真差异会进 `unverified`，不进 `mismatch`**（day108 实测：
  `954 vs 956` 的出生人口，`mis []`、`unv 1`）。所以"`mismatch` 为空"**不等于"两份材料一致"**，
  它只等于"没有能确定是同一年同一量的差异"。读报告时先看 `unverified` 有几条。

## 已知的限制（都是量出来的，不是猜的）

- **跨句的基数抽不出来。** `研发投入 4,600 万元，占营收的 4.1%。` 基数是上一句的 1.24 亿——
  给它单独一句，抽出 **0 条**；把基数补进同一句，抽出 1 条并判 **false**（4600/12400 = 37.1% ≠ 4.1%）。
  同样的材料按句切开跑，四次合计 1 条，比整段还少。**`n_eq` 偏小的时候，先怀疑这个。**
  加 `--cross-sentence` 可以让它把前文基数补进式子：同一份材料 1 条 → 2 条，
  并抓到了 4600/12400 = 37.1% 那处（材料写 4.1%）。前文没有基数时它跳过，不编。
- **没有算式的话什么也不验**：`rc=4`，不是"全部通过"。
- **`mismatch` 为空 ≠ 两份材料一致**：先看 `unverified` 有几条。

## 退出码

| 码 | 意思 |
|---|---|
| 0 | 跑完了（`false` 里有没有东西是另一回事） |
| 2 | 参数/文件问题：不存在、是目录、读不了、非 utf-8/gbk |
| 3 | `--kind conflicts` 少给了第二个文件 |
| 4 | 抽不出式子（模型没抽到，或材料里没有算式） |
| 5 | 文本里一个数字都没有（多半是编码不对，或不是数据文） |

## 怎么跑回归

四组已知答案的材料，**全部走命令行**（不是直调函数）：

```powershell
python sandbox\day112\cli_regress.py
```

脚本对每组建 `--json`，只比 `mismatch` 与 `other_time` 的条数，退出码非 0 即失败。四组分别是：
表格材料、正文材料、同义改写的真实材料、跨年材料（`--no-year`）。

**这条命令跑绿 ≠ 函数正确**，反过来也一样：day111 我在函数上验过没问题，
命令行那次被 `cli.py` 里的 `_warn` 覆盖，day110 的判断整整两天没生效。
