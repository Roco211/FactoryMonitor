"""离线自检（day215）：只测纯函数，不调模型。"""

import sys

from .conflicts import compare, _norm


def _t(name, fn):
    try:
        fn()
        return (name, True, "")
    except AssertionError as e:
        return (name, False, str(e) or "断言失败")
    except Exception as e:                       # noqa: BLE001
        return (name, False, f"{type(e).__name__}: {e}")


def _items(q, v, year="2024"):
    return [{"quantity": q, "value": v, "year": year, "quote": ""}]


def t_tolerance_tight():
    r = compare(_items("GDP", "9.01"), _items("GDP", "9.02"))
    assert len(r["mismatch"]) == 1, f"9.01 vs 9.02 应判矛盾，实际 {r['mismatch']}"


def t_tolerance_loose():
    # day216：原来只断言"没有 mismatch"，空结果天然满足 → 改成直接打 `_same`
    from .conflicts import _same
    assert _same("1", "1.0") is True, "_same(1, 1.0) 应为 True"
    assert _same("9.01", "9.02") is False, "_same(9.01, 9.02) 应为 False"


def t_other_time():
    r = compare(_items("人口", "6670", "2024"), _items("人口", "6669", "2023"))
    assert len(r["other_time"]) == 1 and not r["mismatch"], f"跨年应进 other_time，实际 {r}"


def t_unverified():
    a = [{"quantity": "人口", "value": "6670", "year": None, "quote": ""}]
    b = [{"quantity": "人口", "value": "6669", "year": None, "quote": ""}]
    r = compare(a, b)
    assert len(r["unverified"]) == 1, f"无年份应进 unverified，实际 {r['unverified']}"


def t_no_false_merge():
    a = _items("城镇常住人口", "94350")
    b = _items("乡村常住人口", "94358")
    r = compare(a, b)
    assert not r["pairs"], f"城镇/乡村 不该配成一对，实际 {r['pairs']}"
    # day216：同时直接断言归一化（否则 compare 被改坏时这条反而看不出来）
    assert "城镇" in _norm("城镇常住人口") and "乡村" in _norm("乡村常住人口")


def t_norm_keeps_place():
    assert _norm("城镇常住人口") != _norm("乡村常住人口")


def t_alias_same_value():
    # day218：同值不同名 → alias（不是矛盾、也不是"没发现"）
    r = compare(_items("人口减少量", "53"), _items("全国人口减少量", "53"))
    assert len(r["alias"]) == 1 and not r["mismatch"], f"应为 alias，实际 {r}"


def t_loose_region_prefix():
    # day218：只差地名前缀、值不同 → loose（线索），不能进 mismatch
    r = compare(_items("地区生产总值", "9.01"), _items("浙江省地区生产总值", "9.02"))
    assert len(r["loose"]) == 1, f"应为 loose，实际 {r['loose']}"
    assert not r["mismatch"], f"loose 不该并进 mismatch，实际 {r['mismatch']}"


def t_extraction_shape():
    # day303：抽取侧的第一条自检——**只管形状，不管抽得对不对**。
    from .shapes import check_items
    good = [{"quantity": "城镇人口", "value": "94350", "year": "2024", "quote": "…"}]
    assert check_items(good) == [], check_items(good)
    bad = [
        {"quantity": "城镇人口"},                       # 缺 value
        {"quantity": "", "value": "1"},                 # 空 quantity
        {"quantity": "a", "value": "b", "year": 2024},  # year 是数字
    ]
    problems = check_items(bad)
    assert len(problems) == 3, problems


TESTS = [
    ("同值不同名 → alias", t_alias_same_value),
    ("只差地名前缀 → loose", t_loose_region_prefix),
    ("容差：9.01 vs 9.02 判矛盾", t_tolerance_tight),
    ("容差：1 vs 1.0 判一致", t_tolerance_loose),
    ("跨年进 other_time", t_other_time),
    ("无年份进 unverified", t_unverified),
    ("城镇/乡村 不误配", t_no_false_merge),
    ("归一化保留城乡", t_norm_keeps_place),
    ("抽取结果形状（day303 新增）", t_extraction_shape),
]


def run() -> int:
    bad = 0
    for name, fn in TESTS:
        n, ok, why = _t(name, fn)
        print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else f"  <- {why}"))
        bad += 0 if ok else 1
    print(f"\n{len(TESTS) - bad}/{len(TESTS)} 通过")
    return 0 if bad == 0 else 1
