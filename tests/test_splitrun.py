import unittest

from checkdoc.splitrun import split_extract, why_not


def fake_extractor(per_block_items):
    """按调用次数返回固定条目，模拟"每段抽到几条"。"""
    state = {"i": 0}

    def _ex(text, tag, default_year=None, baseline_n=None):
        i = state["i"]
        state["i"] += 1
        n = per_block_items[i] if i < len(per_block_items) else 0
        items = [{"quantity": f"q{i}_{j}", "value": j, "year": None,
                  "quote": f"quote{j}", "year_from": "missing"} for j in range(n)]
        return items, {"n": n, "tries": [n], "degraded": False}

    return _ex


class TestSplitExtract(unittest.TestCase):

    def test_merges_items_from_all_blocks(self):
        text = "第一段。\n\n第二段。\n\n第三段。"
        items, meta = split_extract(text, "A", target=4,
                                    extractor=fake_extractor([1, 2, 3]))
        self.assertEqual(len(items), 6)
        self.assertEqual(meta["blocks"], 3)
        self.assertEqual(meta["per_block"], [1, 2, 3])

    def test_any_degraded_marks_whole(self):
        def _ex(text, tag, default_year=None, baseline_n=None):
            n = 1
            return [{"quantity": "q", "value": 1, "year": None,
                     "quote": "x", "year_from": "missing"}], {"n": n, "degraded": True}

        items, meta = split_extract("a\n\nb", "A", target=1, extractor=_ex)
        self.assertTrue(meta["degraded"])

    def test_why_not_when_one_side_splits(self):
        n, why = why_not("a。\n\nb。", "单段", target=2)
        self.assertIsNotNone(n)
        self.assertIsNone(why)

    def test_why_not_when_neither_splits(self):
        n, why = why_not("单段", "单段", target=400)
        self.assertIsNone(n)
        self.assertIn("无意义", why)


if __name__ == "__main__":
    unittest.main()
