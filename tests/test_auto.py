"""day273：`--auto` 的外围行为（全离线）。"""
import unittest

from checkdoc.cli import _auto_warn, _guess_year


class TestAuto(unittest.TestCase):
    def test_wanted_split_is_surfaced(self):
        self.assertEqual(_auto_warn([{"action": "split"}]), "wanted_split")

    def test_report_is_silent(self):
        self.assertIsNone(_auto_warn([{"action": "report"}]))

    def test_last_decision_wins(self):
        self.assertIsNone(_auto_warn([{"action": "split"}, {"action": "report"}]))

    def test_guess_year_picks_most_common(self):
        self.assertEqual(_guess_year("2023年涨，2024年降，2024年又涨"), "2024")

    def test_guess_year_none(self):
        self.assertIsNone(_guess_year("没有年份的一段话"))


if __name__ == "__main__":
    unittest.main()
