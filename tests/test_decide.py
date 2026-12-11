"""day272：自决层的判据测试。全离线，无 key。

每个案例写清"为什么该这么决定"——因为这一层的对错只能由人来定。
"""
import unittest

from checkdoc.decide import decide


def meta(n, degraded=False):
    return {"n": n, "tries": [n], "degraded": degraded}


def res(pairs=0, unverified=0, only_a=0, only_b=0, loose=0):
    return {
        "pairs": [{"key": f"k{i}", "a": 1, "b": 1} for i in range(pairs)],
        "unverified": [{"key": f"u{i}"} for i in range(unverified)],
        "only_a": [f"a{i}" for i in range(only_a)],
        "only_b": [f"b{i}" for i in range(only_b)],
        # day286：`decide` 现在要看 loose——它是"名字换了叫法"的唯一证据
        "loose": [{"key": f"l{i}", "a": 1, "b": 1} for i in range(loose)],
    }


class TestDecide(unittest.TestCase):
    def test_degraded_splits(self):
        # 抽取塌了，先别归因
        r = decide(meta(2, degraded=True), meta(9), res(pairs=1))
        self.assertEqual(r["action"], "split")

    def test_zero_pairs_no_year_retries_year(self):
        # 两侧各有东西却 0 配对：最可能是年份没读出来
        r = decide(meta(6), meta(6), res(0, 0, 6, 6), have_year=False)
        self.assertEqual(r["action"], "retry_year")

    def test_zero_pairs_with_year_gives_up(self):
        # 补过年份还是 0 配对，再重试就是烧钱
        r = decide(meta(6), meta(6), res(0, 0, 6, 6), have_year=True)
        self.assertEqual(r["action"], "give_up")

    def test_empty_side_gives_up(self):
        # 一侧抽不出，换年份没用
        r = decide(meta(0), meta(6), res())
        self.assertEqual(r["action"], "give_up")

    def test_many_unverified_splits(self):
        # 配上了但一半判不了，重来
        r = decide(meta(8), meta(8), res(pairs=6, unverified=4))
        self.assertEqual(r["action"], "split")

    def test_many_one_sided_splits(self):
        # 单边条目远多于配对：两侧切分粒度不同
        r = decide(meta(10), meta(10), res(pairs=4, unverified=0, only_a=5, only_b=4))
        self.assertEqual(r["action"], "split")

    def test_clean_reports(self):
        r = decide(meta(6), meta(6), res(pairs=5, unverified=0, only_a=1))
        self.assertEqual(r["action"], "report")


class TestNotSplittable(unittest.TestCase):
    """day275：切不开的材料，不许给 split。"""

    def test_short_material_gives_up_instead_of_split(self):
        r = decide(meta(3), meta(3), res(pairs=1, only_a=2, only_b=2), splittable=False)
        self.assertEqual(r["action"], "give_up")
        self.assertIn("切不开", r["why"])

    def test_unknown_splittable_still_splits(self):
        r = decide(meta(3), meta(3), res(pairs=1, only_a=2, only_b=2), splittable=None)
        self.assertEqual(r["action"], "split")

    def test_degraded_also_respects_splittable(self):
        r = decide(meta(2, degraded=True), meta(9), res(pairs=1), splittable=False)
        self.assertEqual(r["action"], "give_up")


class TestNoCommonGround(unittest.TestCase):
    """day281：覆盖不重叠 ≠ 切分粒度不同。"""

    def test_no_common_ground_when_lopsided(self):
        r = decide(meta(21), meta(18), res(pairs=2, only_a=19, only_b=16))
        self.assertEqual(r["action"], "give_up")
        self.assertIn("不重叠", r["why"])

    def test_few_items_still_split(self):
        # 条目少的时候，还是按"粒度"处理
        r = decide(meta(3), meta(3), res(pairs=1, only_a=2, only_b=2))
        self.assertEqual(r["action"], "split")


class TestLooseBeatsNoCommonGround(unittest.TestCase):
    """day286：有 loose 匹配时不许判 no_common_ground，要交给 split。"""

    def test_loose_rescues_split(self):
        r = decide(meta(12), meta(10), res(pairs=2, only_a=12, only_b=10, loose=4))
        self.assertEqual(r["action"], "split")
        self.assertIn("前缀", r["why"])

    def test_no_loose_still_gives_up(self):
        r = decide(meta(12), meta(10), res(pairs=2, only_a=12, only_b=10, loose=0))
        self.assertEqual(r["action"], "give_up")


if __name__ == "__main__":
    unittest.main()
