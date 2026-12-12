"""day303：抽取侧的"形状检查"。

**它不判断抽得对不对**，只判断"抽回来的东西长得像不像一条合法条目"。
没有它，`--replay` 里存的东西一旦结构变了（少字段、year 变成数字、value 变成列表），
后面的 `compare` 会给出一个看起来正常的空结果——那是最难发现的坏。
"""
import re

_YEAR = re.compile(r"\d{4}年?|\d{4}-\d{2}")  # 用 fullmatch；match 会放过前缀


def check_items(items, where="items"):
    """返回问题列表；空列表 = 形状没问题。"""
    problems = []
    if not isinstance(items, list):
        return [f"{where}: 不是 list，是 {type(items).__name__}"]
    for i, it in enumerate(items):
        tag = f"{where}[{i}]"
        if not isinstance(it, dict):
            problems.append(f"{tag}: 不是 dict")
            continue
        for k in ("quantity", "value"):
            if k not in it:
                problems.append(f"{tag}: 缺字段 {k}")
            elif isinstance(it[k], bool) or not isinstance(it[k], (str, int, float)):
                problems.append(f"{tag}: {k} 不是字符串/数字（{it[k]!r}）")
            elif isinstance(it[k], str) and not it[k].strip():
                problems.append(f"{tag}: {k} 是空字符串")
        y = it.get("year")
        if y is not None and not (isinstance(y, str) and _YEAR.fullmatch(y.strip())):
            problems.append(f"{tag}: year 形状可疑（{y!r}）")
        if "quote" in it and not isinstance(it["quote"], str):
            problems.append(f"{tag}: quote 不是字符串")
    return problems
