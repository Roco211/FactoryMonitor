"""day274：把一份材料切成几段，供 `split` 动作分别抽取。

为什么按行切、不按字数硬切：硬切会把一句话拦腰截断，
`毛利率 29.7%` 切在 `29.` 和 `7%` 之间，两边都抽不出来。
所以优先在空行切，其次在换行切；单行超长时只能硬切，**并且要标记**。
"""
from __future__ import annotations


def split_by_paragraph(text: str, target_chars: int = 800, hard_limit: int = 4000):
    """返回 [{"text":..., "hard": bool}]。

    - 空文本 → []
    - 段落合起来不够 target_chars 就并成一段
    - 单段超过 hard_limit → 硬切，`hard=True`（调用方该知道这段可能截断句子）
    """
    if target_chars <= 0:
        raise ValueError("target_chars 必须为正")
    if hard_limit < target_chars:
        raise ValueError("hard_limit 不能小于 target_chars")

    text = text.strip()
    if not text:
        return []

    # 先按空行切段，段内保留换行
    blocks = [b.strip() for b in text.split("\n\n") if b.strip()]
    if len(blocks) == 1:
        blocks = [b.strip() for b in text.split("\n") if b.strip()]

    out, buf = [], ""
    for b in blocks:
        if len(b) > hard_limit:
            if buf:
                out.append({"text": buf, "hard": False})
                buf = ""
            for i in range(0, len(b), hard_limit):
                out.append({"text": b[i : i + hard_limit], "hard": True})
            continue
        if buf and len(buf) + 1 + len(b) > target_chars:
            out.append({"text": buf, "hard": False})
            buf = b
        else:
            buf = f"{buf}\n{b}" if buf else b
    if buf:
        out.append({"text": buf, "hard": False})
    return out
