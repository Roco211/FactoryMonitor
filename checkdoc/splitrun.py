"""分段重抽（day285）。

`decide` 会建议 `split`：单边条目比配对多得多，多半是一次要它抽太多、
或者两侧粒度不同。这个模块把"切段 → 每段各抽 → 合并"做出来。

**它不改判据**：合并后的 items 照旧交给 `conflicts.compare`，
所以下面的事一件都没变（`_norm`、`_tol_of`、loose/alias 桶）。
变的只有"一次喂多少"。
"""

from . import conflicts
from .splitter import split_by_paragraph


def split_extract(text, tag, target=400, default_year=None, extractor=None):
    """按段抽，返回 (items, meta)。

    extractor 可注入，测试里用假的，免得每个用例都烧钱。
    extractor 的签名要跟 `conflicts.extract_checked` 一致：
    (text, tag, default_year=None, baseline_n=None) -> (items, meta)
    """
    ex = extractor or conflicts.extract_checked
    blocks = split_by_paragraph(text, target_chars=target)
    items, metas = [], []
    for i, blk in enumerate(blocks):
        got, meta = ex(blk["text"], f"{tag}#{i + 1}", default_year)
        items.extend(got)
        metas.append(meta)
    return items, {
        "blocks": len(blocks),
        "per_block": [m.get("n") for m in metas],
        "degraded": any(m.get("degraded") for m in metas),
        "metas": metas,
    }


def why_not(text_a, text_b, target=400):
    """不真跑也能说的：两侧各会切几段。切不开时返回原因。"""
    a = split_by_paragraph(text_a, target_chars=target)
    b = split_by_paragraph(text_b, target_chars=target)
    if len(a) < 2 and len(b) < 2:
        return None, f"两侧都只有 1 段（A {len(a)} / B {len(b)}），split 无意义"
    return (len(a), len(b)), None
