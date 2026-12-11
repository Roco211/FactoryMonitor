"""agent_run.py —— 一个能重复跑的 agent loop。day12 抽出来的。

为什么抽：这十一天我每做一个实验，就把"循环 + 解析 tool_calls + 打日志"重抄一遍，
抄了至少 6 次。更要命的是每次抄的字段还不一样（有的记 cached，有的不记），
导致我前面那些成本表口径不一。

这里定死三件事：
  1. 每一轮都记 in / cached / out / reasoning / cost —— 口径不再变
  2. 工具用"名字 -> (schema, 实现)"的注册表，谁都能往里加
  3. 可以走录音（day08 的 cassette），REPLAY=1 时一个网络请求都不发

用法：
  python agent_run.py --task "在 state/skills.md 里找出等级正好 2 的技能" --tools fs
  python agent_run.py --task "..." --cassette --json trace.json
  $env:REPLAY="1"; python agent_run.py --task "..." --cassette
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).parent

import requests


def _load(dirname, modname):
    """从工作区源码跑的时候才有；装到别处（或包里）返回 None。

    day77：原来这里是三行 sys.path.insert 直接指回 sandbox/day06、day08，
            换台机器必炸，而我一直到从干净目录装了一次才发现。
    """
    try:
        ws = pathlib.Path(__file__).resolve().parents[3]
    except IndexError:
        return None
    d = ws / "sandbox" / dirname
    if not d.is_dir():
        return None
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    try:
        return __import__(modname)
    except ImportError:
        return None


def endpoint(name=None):
    """端点：工作区里用 day06 的 llm.endpoint（带录音/多个 key），否则读环境变量。"""
    m = _load("day06", "llm")
    if m is not None:
        return m.endpoint(name)
    return {
        "base_url": (os.environ.get("CHECKDOC_BASE_URL")
                     or os.environ.get("DEEPSEEK_BASE_URL")
                     or "https://api.deepseek.com"),
        "api_key": os.environ.get("CHECKDOC_API_KEY") or os.environ.get("DEEPSEEK_API_KEY") or "",
        "model": os.environ.get("CHECKDOC_MODEL") or "opencode-go/deepseek-v4.1-flash",
    }


def _cassette():
    return _load("day08", "cassette")

SPENT = {"calls": 0, "billed_calls": 0, "if_billed": 0.0, "actually": 0.0}

# day16: 上面这个表跟着进程活，进程一退就没了——我今天想补记早上的成本，补不了。
#        改成每发一次真实请求就往 jsonl 追一行。
# day77：台账不能再写进包里（site-packages 只读 / 升级会丢）
# day86：账本曾经分两本（工作区 sandbox/toolkit 一本、~/.checkdoc 一本），
#        对账时差点以为"今天没花钱"。统一到工作区那本，用 CHECKDOC_LEDGER 才改。
_WS_LEDGER = pathlib.Path(__file__).resolve().parents[3] / "sandbox" / "toolkit" / "cost_ledger.jsonl"
# 装进 site-packages 之后 parents[3] 底下不会有 sandbox/toolkit，回退到家目录
if not _WS_LEDGER.parent.is_dir():
    _WS_LEDGER = pathlib.Path.home() / ".checkdoc" / "cost_ledger.jsonl"
LEDGER = pathlib.Path(os.environ.get("CHECKDOC_LEDGER") or _WS_LEDGER)
LEDGER.parent.mkdir(parents=True, exist_ok=True)


def _ledger_append(**row):
    row["ts"] = datetime.datetime.now().isoformat(timespec="seconds")
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


# day77：从干净目录装了一遍才发现，401 也被记成了 $0.00048。
#        400/401/403/404/413/422 是"请求没被受理"，一个 token 都没生成；
#        5xx/网络/超时 则可能真扣了，仍按 max_tokens 上界记。
_NEVER_BILLED = {400, 401, 403, 404, 413, 422}


def _ledger_append_failed(http, payload, snippet):
    """day46: 失败的调用也记账。day77 修正：没进模型的不记钱。"""
    est_out = int(payload.get("max_tokens") or 0)
    est = round(est_out * 1.2e-6, 8)          # 按 out 单价 $1.2/M 的上界估
    never = http in _NEVER_BILLED
    _ledger_append(in_tokens=0, out_tokens=0 if never else est_out,
                   if_billed=0.0 if never else est,
                   actually=0.0 if never else est,
                   est_worst_case=est, failed=True, http=http,
                   note=(snippet or "").replace("\n", " ")[:120])


def ledger_total():
    """跨进程的总账：读 jsonl 汇总。"""
    if not LEDGER.exists():
        return {"rows": 0, "actually": 0.0, "if_billed": 0.0}
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    return {"rows": len(rows),
            "actually": round(sum(r.get("actually", 0.0) for r in rows), 6),
            "if_billed": round(sum(r.get("if_billed", 0.0) for r in rows), 6)}


def ledger_since(n: int):
    """返回账本第 n 行之后的记录（day114：给 --json 落诊断用，不新增记录类型）。"""
    if not LEDGER.exists():
        return []
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    return rows[n:]


def spent():
    """到现在为止，这个进程里真花了多少 / 若全真发要多少。"""
    return {"calls": SPENT["calls"], "billed_calls": SPENT["billed_calls"],
            "if_billed": round(SPENT["if_billed"], 6),
            "actually": round(SPENT["actually"], 6)}


def report_spent(tag=""):
    d = spent()
    msg = (f"[花钱] {tag} 调用 {d['calls']} 次（计费 {d['billed_calls']} 次）"
           f" 真花 ${d['actually']:.6f} / 若全真发 ${d['if_billed']:.6f}")
    print(msg)
    return d


def call(messages, tools, use_cassette, ep_name=None, extra=None, timeout=None):
    if timeout is None:
        timeout = int(os.environ.get('LLM_TIMEOUT', '180'))
    """返回 (body, ep, billed)。

    billed=False 表示这次**没有真的发出去**（录音命中），账上一分钱没花。
    这个标记必须跟 body 一起传出去，否则回放的 cost 会被当成真花掉的。
    """
    ep = endpoint(ep_name)
    url = ep["base_url"].rstrip("/") + "/chat/completions"
    payload = {"model": ep["model"], "messages": messages}
    if extra:                       # day14: temperature / reasoning_effort 之类
        payload.update(extra)
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    if use_cassette:
        cas = _cassette()
        if cas is None:
            raise RuntimeError("要录音回放，但 cassette 不在（只有工作区源码里才有）")
        miss_before = cas.STATS["miss"]
        body, _ = cas.post_json(url, payload, timeout=timeout, model=ep["model"])
        billed = cas.STATS["miss"] > miss_before      # 没新增 miss = 回放
    else:
        billed = True
        try:
            r = requests.post(url, headers={"Content-Type": "application/json",
                                            "Authorization": f"Bearer {ep['api_key']}"},
                              json=payload, timeout=timeout)
        except Exception as e:                      # day46: 连不上/超时也要记账
            _ledger_append_failed(0, payload, f"{type(e).__name__}: {e}")
            # day194：陌生人第一跑最可能撞这里——裸 traceback 会让人以为程序坏了。
            base = url.rsplit("/v1/", 1)[0]
            raise RuntimeError(
                f"连不上模型端点 {base}（{type(e).__name__}）。"
                "检查 DEEPSEEK_BASE 与网络；没有端点就不要把带数字的文本喂给它。"
            ) from None
        if r.status_code != 200:
            _ledger_append_failed(r.status_code, payload, r.text[:300])
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")
        body = r.json()
    u = body.get("usage") or {}
    c = (u.get("opencode") or {}).get("list_cost", 0.0) or 0.0
    SPENT["calls"] += 1
    SPENT["if_billed"] += c
    if billed:
        SPENT["billed_calls"] += 1
        SPENT["actually"] += c
        _ledger_append(in_tokens=(u.get("prompt_tokens") or 0),
                       out_tokens=(u.get("completion_tokens") or 0),
                       if_billed=round(c, 8), actually=round(c, 8))
    return body, ep, billed


def metrics(body, seconds, billed=True):
    """口径（day13 拆开）：
      cost_if_billed        —— 这一次请求如果是真的，按定价该花多少
      cost_actually_billed  —— 账上真扣了多少（回放/命中时为 0）
      cost                  —— 别名 = cost_actually_billed（"真花了多少"）
    """
    u = body.get("usage") or {}
    oc = u.get("opencode") or {}
    cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    return {"in": u.get("prompt_tokens", 0), "cached": cached,
            "uncached_in": (oc.get("tokens") or {}).get("input",
                                                        u.get("prompt_tokens", 0)),
            "out": u.get("completion_tokens", 0),
            "reasoning": (u.get("completion_tokens_details") or {}).get(
                "reasoning_tokens", 0),
            "cost_if_billed": round(oc.get("list_cost", 0.0) or 0.0, 8),
            "cost_actually_billed": (round(oc.get("list_cost", 0.0) or 0.0, 8)
                                     if billed else 0.0),
            "cost": (round(oc.get("list_cost", 0.0) or 0.0, 8) if billed else 0.0),
            "billed": billed,
            "seconds": round(seconds, 1)}


def same_num(a, b, tol=1e-3):
    """相对容差比较。tol 必须在调用处写死，不许看完结果再调。
    两条都过不了 float 转换时抛错——不静默返回 False。"""
    fa, fb = float(str(a).replace(",", "")), float(str(b).replace(",", ""))
    if fa == fb:
        return True
    m = max(abs(fa), abs(fb))
    if m == 0:
        return True
    return abs(fa - fb) / m <= tol
