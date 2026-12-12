"""day304：year 形状的边界。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from checkdoc.shapes import check_items


def _one(**kw):
    base = {"quantity": "x", "value": "1", "year": "2024"}
    base.update(kw)
    return [base]


def test_year_plain():
    assert check_items(_one(year="2024")) == []


def test_year_cn():
    assert check_items(_one(year="2024年")) == []


def test_year_month():
    assert check_items(_one(year="2024-12")) == []


def test_year_mo_is_flagged():
    # 材料里出现过，但这一天仍按"只认见过的写法"判坏
    assert check_items(_one(year="2024年末"))


def test_year_quarter_is_flagged():
    assert check_items(_one(year="2024Q4"))
