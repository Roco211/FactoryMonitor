"""day277：归一化的边界。剥多一层就多一批假矛盾（day63）。"""
import unittest

from checkdoc.conflicts import _norm, _strip_region


class TestNorm(unittest.TestCase):
    def test_years_end_prefix_is_stripped(self):
        # day276 的漏报：only_a ['人口'] / only_b ['年末人口']
        self.assertEqual(_norm("年末人口"), _norm("人口"))

    def test_resident_suffix_is_stripped(self):
        self.assertEqual(_norm("年末常住人口"), _norm("人口"))

    def test_different_populations_stay_apart(self):
        self.assertNotEqual(_norm("城镇人口"), _norm("农村人口"))
        self.assertNotEqual(_norm("户籍人口"), _norm("常住人口"))

    def test_year_start_is_not_stripped(self):
        # 年初是另一个时点，必须保持分开
        self.assertNotEqual(_norm("年初人口"), _norm("人口"))

    def test_gdp_is_not_empty(self):
        self.assertNotEqual(_norm("GDP"), "")


class TestStripRegion(unittest.TestCase):
    """day278：指标对象前缀（只影响 loose/alias）。"""

    def test_object_prefix_is_stripped(self):
        self.assertEqual(_strip_region("地区生产总值增长率"), "增长率")

    def test_region_prefix_still_works(self):
        self.assertEqual(_strip_region("浙江省地区生产总值"), "地区生产总值")

    def test_unrelated_keys_untouched(self):
        self.assertEqual(_strip_region("城镇人口"), "城镇人口")


class TestDigitBoundary(unittest.TestCase):
    """day281：`0-15岁` 不许变成 `015岁`。"""

    def test_range_keeps_separator(self):
        self.assertEqual(_norm("0-15岁人口"), "0-15岁人口")

    def test_dash_variants_unify(self):
        self.assertEqual(_norm("0—15岁人口"), _norm("0-15岁人口"))
        self.assertEqual(_norm("0~15岁人口"), _norm("0-15岁人口"))

    def test_year_like_number_untouched(self):
        self.assertEqual(_norm("2024年"), "2024年")


if __name__ == "__main__":
    unittest.main()
