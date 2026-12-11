"""day157：LLM 层最小版——把 journal 的"做了什么"逐条对证据。

证据只给三样：产物文件在不在、有多大、正文里有没有贴命令输出（``` 块）。
**不给时间**：这个环境里时间不可验（day156）。
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "sandbox" / "toolkit"))
import agent_run                      # noqa: E402

SYS = "你是审计员。只根据给出的证据判断，不要替作者补理由。"

LAST = {}

SCHEMA = {
    "name": "claims",
    "strict": True,
    "schema": {
    "type": "object",
    "additionalProperties": False,
    "required": ["audited", "claims"],
    "properties": {
        "audited": {"type": "integer"},
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["claim", "verdict", "why"],
                "properties": {
                    "claim": {"type": "string"},
                    # day158：weak 原来是"一切说不清的"垃圾桶——里面有"根本没做"和
                    # "做了但没贴输出"两种。拆成 unshown，让报告能分开数。
                    "verdict": {"type": "string", "enum": ["ok", "unshown", "weak", "missing"]},
                    "why": {"type": "string"},
                },
            },
        }
    },
    },
}


def build(journal_text, artifacts):
    ev = []
    for a in artifacts:
        p = pathlib.Path(a) if pathlib.Path(a).is_absolute() else pathlib.Path.cwd() / a
        ev.append(f"- {a}: {'存在' if p.exists() else '不存在'}"
                  + (f"（{p.stat().st_size} 字节）" if p.exists() else ""))
    # day157 v2：v1 只告诉它"有 2 段代码块"，于是 5 条里 3 条只能判 weak。
    #            现在把代码块原文当证据塞进去——它是"作者贴的输出"，至少能被引用来对。
    blocks = re.findall(r"```[a-zA-Z]*\n([\s\S]*?)```", journal_text)
    return (
        "## 作者在笔记的「做了什么」里声称的事（按小节抄）\n"
        + journal_text
        + "\n\n## 证据\n产物清单：\n" + ("\n".join(ev) or "（无）")
        + "\n正文里贴出的代码/输出块：\n"
        + ("\n---\n".join(b.strip() for b in blocks) or "（无）")
        + "\n\n先数「做了什么」里有几条『我做了 X』的声称，填进 audited；"
        + "再逐条判定（0 条也要填 audited，不要给空数组当答案）。"
        + "\n\n"
        "只针对「做了什么」那一节里的**可验证动作**（跑了什么、改了什么、看到什么输出），"
        "逐条给 claim/verdict/why（why 不超过 20 个字）。verdict：ok=正文/证据块里能直接对上；"
        "unshown=动作本身可信、只是没贴输出（比如'改了某个函数'而文件确实存在且变大）；"
        "weak=只有作者一句断言，文件也对不上；missing=声称的动作在这个环境里不可能留下痕迹。"
        "不要评价情绪和计划。"
    )


def ask(journal_text, artifacts, max_tokens=12000):
    """day157：v1 直接 json.loads 空/截断的 content，炸 `Unterminated string`——
    checkdoc 里 day149 加过三轮翻倍重试，这里又忘了。现在照抄同一套。"""
    msgs = [{"role": "system", "content": SYS},
            {"role": "user", "content": build(journal_text, artifacts)}]
    cap = max_tokens
    attempts = (1, 2, 3)          # day161：原来写 (1,2) 却判 attempt==3，那两处 raise 是死代码
    for attempt in attempts:
        try:
            r, ep, billed = agent_run.call(
                msgs, [], None, ep_name="proxy",
                extra={"max_tokens": cap,
                       "response_format": {"type": "json_schema", "json_schema": SCHEMA}},
                timeout=400,
            )
        except RuntimeError as e:
            # day157：502 "empty reply" 也是预算不够（day149 的结论），不是网络问题。
            if attempt == attempts[-1]:
                raise
            print(f"[claims#{attempt}] cap={cap} 失败：{str(e)[:60]}… 翻倍重试", file=sys.stderr)
            cap = min(16000, cap * 2)
            continue
        ch = r["choices"][0]
        content = ch["message"].get("content") or ""
        u = r.get("usage") or {}
        print(f"[claims#{attempt}] cap={cap} finish={ch.get('finish_reason')} "
              f"out={u.get('completion_tokens')} cost=${agent_run.metrics(r, 0)['cost']:.6f}",
              file=sys.stderr)
        try:
            body = json.loads(content)
            break
        except json.JSONDecodeError as e:
            if attempt == attempts[-1]:
                raise RuntimeError(f"claims 三轮都解析不了（最后 cap={cap}）：{e}") from e
            cap = min(16000, cap * 2)
    LAST.clear(); LAST.update(body)
    return body.get("claims") or []
