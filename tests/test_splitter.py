"""day274：切段的判据。"""
import unittest

from checkdoc.splitter import split_by_paragraph


class TestSplitter(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(split_by_paragraph("   "), [])

    def test_single_block_fits(self):
        r = split_by_paragraph("毛利率 29.7%，营收 1240 万。")
        self.assertEqual(len(r), 1)
        self.assertFalse(r[0]["hard"])

    def test_splits_on_paragraphs(self):
        text = "\n\n".join(["甲" * 60, "乙" * 60, "丙" * 60])
        r = split_by_paragraph(text, target_chars=100)
        self.assertEqual(len(r), 3)
        self.assertTrue(all(not x["hard"] for x in r))

    def test_merges_short_blocks(self):
        text = "\n\n".join(["甲" * 10, "乙" * 10, "丙" * 10])
        r = split_by_paragraph(text, target_chars=1000)
        self.assertEqual(len(r), 1)

    def test_long_single_block_is_hard_split_and_marked(self):
        r = split_by_paragraph("甲" * 900, target_chars=200, hard_limit=400)
        self.assertEqual(len(r), 3)
        self.assertTrue(all(x["hard"] for x in r))

    def test_bad_args(self):
        with self.assertRaises(ValueError):
            split_by_paragraph("x", target_chars=0)
        with self.assertRaises(ValueError):
            split_by_paragraph("x", target_chars=100, hard_limit=50)


if __name__ == "__main__":
    unittest.main()
