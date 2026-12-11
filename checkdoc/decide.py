"""day272 起：一层"自决"——看到结果之后，决定下一步做什么。

这一层**不调模型**。它的输入是已经拿到的数字（抽取条数、配对结果、失败标记），
输出四种动作之一。理由是：先让"决定"这件事可测，再谈要不要请模型来判。
"""
from __future__ import annotations

ACTIONS = ("report", "retry_year", "split", "give_up")


def decide(meta_a, meta_b, result, have_year=False, splittable=None):
    """返回 {"action": ..., "why": ...}。

    meta_a/meta_b: extract_checked 的返回（{"n","tries","degraded"} 或 None）
    result:  compare 的返回（pairs/mismatch/unverified/only_a/only_b/...）
    have_year: 这次调用有没有传 --year
    splittable: 这份材料切得开吗（None = 不知道，不拦）
    """
    na = (meta_a or {}).get("n")
    nb = (meta_b or {}).get("n")
    pairs = len(result.get("pairs") or [])
    unv = len(result.get("unverified") or [])
    oa = len(result.get("only_a") or [])
    ob = len(result.get("only_b") or [])

    # 0. day275：要给 split 之前，先问"切得开吗"。
    #    52 字的材料切出来还是一段——给一条做不到的建议，比不给建议更坏。
    def _split(why):
        if splittable is False:
            return {"action": "give_up", "why": f"{why}；但材料太短，切不开（split 不可用）"}
        return {"action": "split", "why": why}

    # 1. 抽取塌了：先别归因，重抽（split 会把一批拆成几批，比整篇重抽便宜）
    if (meta_a or {}).get("degraded") or (meta_b or {}).get("degraded"):
        return _split("有一侧抽取被判定为塌缩（degraded）")

    # 2. 两边都有东西，但一条都对不上：最可能是名字不一致或年份没读出来
    if pairs == 0 and (na or 0) > 0 and (nb or 0) > 0:
        if not have_year:
            return {"action": "retry_year", "why": f"两侧各 {na}/{nb} 条却 0 配对，先补年份再试"}
        return {"action": "give_up", "why": f"补了年份仍然 0 配对（{na}/{nb} 条）"}

    # 3. 只有一侧有东西：不是配对问题，是读不出来
    if (na or 0) == 0 or (nb or 0) == 0:
        return {"action": "give_up", "why": f"一侧抽不出（{na}/{nb}），换 --year 也没用"}

    # 4. 配上了，但大半进不了"能判"的桶：值得重来一次
    if pairs and unv / max(pairs, 1) >= 0.5:
        return _split(f"配对 {pairs} 条里 {unv} 条年份未确认，比例过高")

    # 5a. day281：配得极少、单边极多——不是粒度，是**两份材料覆盖的量不重叠**。
    #     这种材料怎么切都配不上，切分是错的方向。
    # day286：这里原来是个死锁——`no_common_ground` 要求 pairs 少，`split` 要求 pairs 多，
    #         而"名字对不上"正好卡在中间：配不上 3 对就永远进不了 split，
    #         可 split 本来是唯一能救"名字对不上"的动作。
    #         判据改成：**有 loose 匹配就不算"没有共同量"**，交给 split 去试。
    loose_n = len(result.get("loose") or [])
    if pairs <= 2 and (oa + ob) >= 10 and loose_n >= 2:
        return _split(f"只有 {pairs} 对配上，但有 {loose_n} 组前缀相近（可能是同一量换了叫法）")
    if pairs <= 2 and (oa + ob) >= 10:
        return {"action": "give_up",
                "why": f"两份材料覆盖的量几乎不重叠（A {oa} 条 / B {ob} 条只有 {pairs} 对配上），"
                       f"不是切分粒度问题"}

    # 5b. 一堆单边条目：名字没对齐，分段重抽比整篇重抽更容易对上
    if pairs and (oa + ob) >= 2 * pairs:
        return _split(f"单边条目 {oa}+{ob} 远多于配对 {pairs}，两侧切分粒度不同")

    return {"action": "report", "why": f"配对 {pairs} 条，无法判定的 {unv} 条，可以出报告"}
