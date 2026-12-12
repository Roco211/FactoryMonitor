# 5 分钟：从零到看见一次判定

只做三件事。**前两件不联网、不花钱。**

```bash
git clone -b checkdoc https://github.com/Roco211/FactoryMonitor.git
cd FactoryMonitor
pip install requests            # 唯一硬依赖
```

## 1. 离线跑一个存好的案例（最快）

```bash
python -m checkdoc --replay cases/example-run.json
```

期望看到（最后三行）：

```
  n_a=6 n_b=6 pairs=5 mismatch=1 loose=0 alias=1 other_time=0 unverified=0
  落盘时 mismatch=1 → 一致
  ! 城镇人口 94350 vs 94358
```

`mismatch=1` 是这条材料里唯一的真冲突：正文写 94350，附表写 94358。

## 2. 自检：8 条内置断言（不联网）

```bash
python -m checkdoc --selfcheck
```

期望最后一行 `8/8 通过`。**它红了就说明这个包本身坏了**，先别看别的东西。

## 3. 真跑一次（要一个 OpenAI 兼容端点）

```bash
export CHECKDOC_BASE_URL=https://text.pollinations.ai/openai
export CHECKDOC_MODEL=openai
python -m checkdoc tiny.txt
```

免 key 端点 2027-10-06 实测：47 字材料，`rc=0`，耗时约 25 秒。
**注意 `/openai` 后缀必须有**，否则上游回 `<pre>Cannot POST /chat/completions</pre>`。

## 跑不动的时候，先看这两条

- `ModuleNotFoundError: No module named 'requests'` → 你没装依赖。
- `rc=6` + 一大段 HTML → 端点 URL 缺 `/openai`。

更多：`README.md`、`docs/CASES.md`（7 个案例）、`docs/FAILURES.md`（8 条失败记录）。
