"""从一段材料里抽出「能验算的算式」。

这是 checkdoc 的第一段（我只写了一半）：`verify.py` 只接受「式子字符串列表」，
接不了文档。所以中间必须有一段：材料 → 式子。

规矩（day44/47/50 学来的）：
- 只抄不算是它的活，算是我这边 verify 的活，别混。
- 输出必须是字符串数组，不许带 id/字段（一旦带字段就会空转或超时）。
"""
from __future__ import annotations

import json
import pathlib
import sys



from . import llm as agent_run  # day77

SCHEMA = {
    "name": "eqs",
    "schema": {
        "type": "object",
        "properties": {
            "equations": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["equations"],
        "additionalProperties": False,
    },
    "strict": True,
}

SYS = (
    "你是审计员。从材料里找出所有**能验算的**算式：加总、占比、乘除、差额、"
    "同比环比、合计。每条写一行，形如 `23327 + 6908 + 3435 + 7644 = 41314`，"
    "等号右边一律抄材料里**写着**的那个值，不要自己算。"
    "只输出 JSON。"
)


V2_EXTRA = (
    " 如果一句里的百分比、占比、增速，它的基数是**同一段前文里写着的某个数**，"
    "把那个数补进式子（例如前文说营收 1.24 亿，本句说研发占营收 4.1%，就写成 "
    "`4600万元 / 1.24亿元 = 4.1%`）。基数在前文里**没有**写出来，就不要补、不要猜，"
    "那条跳过。"
)


def extract(text: str, tag: str = "extract", v2: bool = False) -> list[str]:
    sys_prompt = SYS + (V2_EXTRA if v2 else "")
    msgs = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": f"材料：\n{text}"},
    ]
    r, ep, billed = agent_run.call(
        msgs,
        [],
        None,
        ep_name="proxy",
        extra={
            "max_tokens": 16000,
            "response_format": {"type": "json_schema", "json_schema": SCHEMA},
        },
        timeout=400,
    )
    body = json.loads(r["choices"][0]["message"].get("content") or "{}")
    u = r.get("usage") or {}
    print(
        f"[extract:{tag}] out={u.get('completion_tokens')} cost=${agent_run.metrics(r, 0)["cost"]:.6f}",
        file=sys.stderr,
    )
    return body.get("equations", [])
