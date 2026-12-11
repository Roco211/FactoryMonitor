"""day224：包里的第一个单元测试。之前所有验证都在 sandbox 脚本里，卸载包就全散了。"""
import unittest

from checkdoc.conflicts import MISS, _year, compare


class TestYear(unittest.TestCase):
    def test_unicode_boundary(self):
        # 回归：`\b` 在中文旁边不成立，「2024年末」曾经整年判丢。
        self.assertEqual(_year("2024年末"), "2024")
        self.assertEqual(_year("2024 年末"), "2024")
        self.assertEqual(_year("2023年"), "2023")

    def test_quarter_label(self):
        self.assertEqual(_year("Q3"), "L:Q3")
        self.assertEqual(_year("Q 3"), "L:Q3")
        self.assertEqual(_year("上半年"), "L:上半年")

    def test_value_is_not_year(self):
        # day92 的教训：模型会把数值本身填进 year。
        self.assertEqual(_year("6670", 6670), MISS)

    def test_no_time(self):
        self.assertEqual(_year(None), MISS)
        self.assertEqual(_year(""), MISS)
        self.assertEqual(_year("若干个"), MISS)

    def test_quarter_conflict(self):
        A = [{"quantity": "营收", "year": "Q3", "value": 1240, "quote": "x"}]
        B = [{"quantity": "营收", "year": "Q3", "value": 1340, "quote": "y"}]
        r = compare(A, B)
        self.assertEqual([(p["key"], p["a"], p["b"]) for p in r["mismatch"]],
                         [("营收", 1240, 1340)])

    def test_quarter_mismatch_is_timing(self):
        A = [{"quantity": "营收", "year": "Q3", "value": 1240, "quote": "x"}]
        B = [{"quantity": "营收", "year": "Q4", "value": 1240, "quote": "y"}]
        r = compare(A, B)
        self.assertEqual(r["mismatch"], [])
        self.assertEqual(len(r["other_time"]), 1)


if __name__ == "__main__":
    unittest.main()
