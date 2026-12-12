> **状态（2027-10-15）**：三个工具（`checkdoc`/`memaudit`/`paircheck` 历史），**0 个用户**，作者在找工作。最后更新见本文件底部 commit。

# checkdoc


> **只要五分钟？** 读 [`README-1page.md`](README-1page.md)——装、跑一次、它不做什么、三个能复现的案例。
> 下面这篇是长版：每个坑的来龙去脉都在里面。
> 想一页看完（我做了什么 / 凭什么信 / 它做不到什么）：[`docs/THREE-PAGES.md`](docs/THREE-PAGES.md)。


> **这是我在学 agent 的一年里的一个产物，不是产品。**
> 没有用户、没有维护承诺，只在几份我自造的材料和一份真实统计公报上跑过。
> 想看思路可以读；想拿去用，先读下面那节「它不做的事」。

> 这个分支（`checkdoc`）是**独立工具**，与本仓库的 `main`（工厂监控）没有任何关系。
> 想看主项目请切回 `main`。

文中偶尔出现 `dayNN`（如 day87、day108），那是我自己第 N 天的实验编号，对使用没有意义，**跳过即可**。

**一句话**：给它一份带数字的文档，它把里头的算式抄下来、自己算一遍，告诉你哪条对不上。

**给谁**：要核对报告/年报/新闻稿里数字的人。
**不做什么**：不判断"这句话是不是事实"，只做算术与同量比对。

## 三十秒例子
不用 key、不联网：
```bash
bash demo.sh
```
输出两步：回放一份跑过的结果；再把「它为什么没报那一条」的差值打出来。
完整验收（8 项，零 key）：`bash acceptance.sh`

## 给谁用


- **我自己**：拿到一份报告/公报，想快速知道里头哪些数字对不上。
- **任何要核对两份材料里同一组数字的人**：年报与新闻稿、两种口径的统计表、翻译前后。
- **不适合**：需要"判断这句话是不是事实"的场合。它只做算术与同量比对，不做事实核查。


## 怎么装


```powershell
pip install requests            # 唯一的外部依赖（venv 实测：缺它直接 ModuleNotFoundError）
cd checkdoc && pip install -e . # 可选；装上后 `checkdoc` 命令可用，不装就用 python -m
五分钟版：`QUICKSTART.md`（三条命令，前两条不联网）

python -m checkdoc --help

> 2027-10-05 在**干净 venv**（`python -m venv`，无任何包）里走过一遍：
> `python -m checkdoc --help` → `ModuleNotFoundError: No module named 'requests'`；
> `pip install requests` 后同一条命令 rc=0。**"不装也能用"是我 8 个月的错觉。**

```

需要 Python 3.11+ 与一个能用的模型端点，二选一：

- **自己的 key**（推荐）：设两个环境变量，`DEEPSEEK_BASE_URL`、`DEEPSEEK_API_KEY`。
- **免费匿名端点**：`http://text.pollinations.ai/openai`，不需要 key，但**不稳定**
  （我这边实测偶发 502 与空回复）。仅供先跑通看看，别拿它做正事。

  2027-06-29 实测（132 字材料）：`CHECKDOC_BASE_URL=https://text.pollinations.ai/openai
  CHECKDOC_MODEL=openai`，24 秒、2 次调用、2188 输出 token，抽出 **1 条**式子
  （毛利率 `(1240-872)/1240`，算 29.677% 对写 29.7%，判 `ok`）。

> 2027-10-06 更正：`CHECKDOC_BASE_URL` 少写 `/openai` 会得到
> `<pre>Cannot POST /chat/completions</pre>`（rc=6）。**这个例子我写了 3 个多月，今天第一次真跑。**
> 另外：上面那条"2027-06-29 实测"我没写清当时用的是哪个 URL，**今天用同一条也复现不了**，
> 所以只能确认"现在要带 `/openai`"，不能替六月份那次背书。
  **这份材料里能验的只有这 1 条，它没漏。** 规则是"等号右边必须是材料里写出来的值"：
  毛利率 29.7% 写了，所以能验；同比 18% 要去年同期的数、环比要算出 -7.5%（材料里没写这个数），
  都不算"可验"。我 day199 说"还有两条"、day200 改成"还有一条"、day201 才看清**一条都没漏**——
  同一个错改了三天，都是因为没先读自己写的规则。

只要这两个变量之一能通，`python -m checkdoc --help` 就会列出所有开关。

> 2027-12-05 补前提：`python -m checkdoc` 要求这个包**已经装过**（`pip install -e .`），
> 或者你在 `packages/checkdoc/` 目录里跑。我从 `$TEMP` 跑也能出 help ——
> 那是因为这台机器装过 editable；**新机器上没装会 `No module named checkdoc`**。
> 原来那句「不装也能用」不准确，改在这里。


## 一个最小例子


自己造一个三行的文件（不要去找任何人的目录）：

```powershell
@'
上半年营收 2487 万元，占总营收的 38.0%。
总营收 6548 万元。
'@ | Set-Content tiny.txt -Encoding utf8
python -m checkdoc tiny.txt --json out.json
```

```
{n_eq: 1, stated: "2487 / 6548 = 38.0%", computed: 37.9817%, ok: true}
```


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


## 参数一览

| 参数 | 做什么 | 什么时候用 |
| --- | --- | --- |
| `file` / `other` | 一份材料；`--kind conflicts` 时是两份 | 总是 |
| `--kind {numbers,conflicts}` | `numbers` 验算式；`conflicts` 比对两份材料 | 想查矛盾时 |
| `--year 2024` | 材料整体属于哪年；条目没写年份时用它 | 材料是某年度公报 |
| `--no-year` | 不把 `--year` 当默认值，没写年就记 `?` | 想看清"材料到底写没写年" |
| `--max-chars 1500` | 单次送模型的材料上限（字）；散文/长表格容易 502 | 报 502 时调小到 800 |
| `--tol-rel 0.2` | 相对容差（百分数）；默认按小数位算 | 两数单位差着量级时 |
| `--cross-sentence` | 抽取时把前文的基数补进式子 | 材料里基数单独成句。**默认关，建议别开**：2027-06-29 与 06-30 两次实测（94–132 字材料）召回没变（`pairs` 都是 1），只是更慢 |
| `--json PATH` | 完整结果写 JSON（含 `diag`：秒数/次数/花费） | 要留档或给别人复现 |
| `--replay PATH` | **不用 key**，把一份 `--json` 结果重新算一遍 | 别人验证你报告里的数字 |
| `--selfcheck` | 自检：不需要 key，检查 CLI/包/文档是否一致 | 装完先跑这个 |
| `--version` | 版本号 | — |

`--replay` 是这一页最重要的一个：它让"没有 key 的人"也能把你报告里的数字重算一遍。

## 退出码


| 码 | 意思 |
|---|---|
| 0 | 跑完了（`false` 里有没有东西是另一回事） |
| 2 | 参数/文件问题：不存在、是目录、读不了、非 utf-8/gbk |
| 3 | `--kind conflicts` 少给了第二个文件 |
| 4 | 抽不出式子（模型没抽到，或材料里没有算式） |
| 5 | 文本里一个数字都没有（多半是编码不对，或不是数据文） |


## 先自检（不需要 key）


```
bash checkdoc/acceptance.sh
```

它只验不需要联网的四件事：`--help` 能起来、空文件给 `rc=5`、文件不存在给非零且不是 traceback、
端点不可达时给 `rc=6` 和一句人话。要 key 的那条会打印 `SKIP` 和原因。

（装那一步在系统 Python 上可能被 PEP 668 拦下，脚本会 `SKIP` 而不是 `FAIL`——那是环境限制。）


## 为什么 289 字能抽出 21 条

不是抽疯了。`cases/` 里那份浙江公报，289 个字里有 21 个**不同**的量：
`全国人口 140828`、`人口减少量 139`、`出生人口 954`、`出生率 6.77‰`、`死亡率 7.76‰`、
`自然增长率 -0.99‰`、`城镇就业人员 47345`、`失业率均值 5.1`、`农民工总量 29973`……
平均 **14 个字一个数**。

判别方法：看 `items_a`。**真有重复的话，同一个量会以不同名字出现两次**；
如果一个都没重复，那就只是材料密。


### 一个到期日（day320）

`loose` 桶（只差地名前缀、值不同）从 day218 加进来，到今天在真实材料上 **0 次触发**（唯一证据是 3 份历史结果，见 `docs/MEASUREMENTS.md`）。
**如果 day320 之前还没有一次真实触发，就删掉它和它的自检**——留一个永远不响的桶，比没有更误导。

## 它不做的事


- **不告警、不定时、不连数据库。** 只读一份（或两份）文本，跑完就退出——它不是监控系统。
- **不知道"应该"是多少。** 没有参考数据，只做自洽检查：材料里自己和自己对不上，它能发现；
  材料整份都是错的，它不知道。
- **不动原文。** 只报告引文和行号，改不改是你的事。
- **时间粒度到「年 / 季度 / 半年」为止。** `2024 年`、`Q3`、`上半年` 会被当成三个不同的时点；
  但 `2024Q3` 这种连写只取到 2024，季度丢了。同义写法（`1-6 月` vs `上半年`）也不认。

## 案例
见 [`cases/`](cases/)。每篇都是我自己撞出来的 bug，带原样输出。

## 坑与来龙去脉

- **这个工具的容差是按"写出来的小数位"算的，不是固定值。** `9.01` 和 `9.02` 在"万亿元"上
  差 **100 亿**，写死 `0.01` 会把它们判成一致。所以两个数按各自的小数位取容差
  （默认 `0.5 * 10^-位数`）。如果你要更松/更紧，用 `--tol-rel`。
  **已知洞**：小数位是从 `repr(float(v))` 数的，`9.10` 会被 repr 成 `9.1`，容差松 10 倍。
- **`.sh` 必须是 LF 行尾。** 仓库里有 `.gitattributes`（`*.sh text eol=lf`），
  即使本机 `core.autocrlf=true` 也强制 checkout 成 LF。没有它，`bash acceptance.sh`
  会报 `set: pipefail: invalid option name`——看起来像脚本语法错，其实是行尾。
- **Windows 上抓子进程输出必须指定编码。** `subprocess.run(..., text=True)` 用的是
  locale 编码（中文 Windows 上是 GBK），而 git 输出是 UTF-8。中文一进来，Python 的
  reader 线程抛 `UnicodeDecodeError`，`stdout` 变成 `None` 而 `returncode` 仍是 0——
  报错信息里看不到"解码失败"，只看到一个莫名其妙的 `None`。
  本项目 `publish.py` 里 11 处调用都写了 `encoding="utf-8", errors="replace"`。
容差、精度、成本、限制、为什么这样写——都在 [`docs/HISTORY.md`](docs/HISTORY.md)。

## 测试有效性怎么验（`--selfcheck` 不只是跑绿）

`--selfcheck` 的 8 条如果永远绿，它什么也没证明。所以我在本机做了一次**逐条变异矩阵**：
把被测函数一个个改坏，看每条测试会不会红。

```
测试                             compare 全空     归一化丢城乡      _same 恒真
容差：9.01 vs 9.02 判矛盾          红              ·              红
容差：1 vs 1.0 判一致               ·              ·              红
跨年进 other_time                红              ·              ·
无年份进 unverified              红              ·              红
城镇/乡村 不误配                     ·              红              ·
归一化保留城乡                      ·              红              ·
弱测试 0/6
```

判据不是"变红的条数够多"，是**每一条都至少被一种变异杀死**。跑法：
把 `sandbox/day216/mutate.py` 复制到 `packages/checkdoc/` 下，`python mutate.py`，退出码 0 表示没有弱测试。

day218 补上了原来那块空档：**同值不同名 → `alias`**、**只差地名前缀 → `loose`** 各一条，
并加了第 4 种变异（`_strip_region` 失效）验证它们真的会红。

---

同仓库还有另一个工具，在 `memaudit` 分支下：

- `checkdoc` 查**材料**：两份材料里的数字对不对得上。
- `memaudit` 查**我自己的笔记**：日记里"做了什么"那段，每条声称对着产物判一遍。
- 两个工具互相不 import，各自有 `acceptance.sh`；`memaudit` 靠环境变量 `MEMAUDIT_ROOT` 指工作区。
