"""2일차 정제 결과 검증. 규칙은 workbench/day2/rules/정제규칙.md.
실행: uv run pytest -q   (저장소 맨 위 폴더에서)
"""
from pathlib import Path

import pandas as pd
import pytest

CSV = Path(__file__).resolve().parents[1] / "outputs/d2_buyers_clean.csv"


@pytest.fixture(scope="module")
def df():
    return pd.read_csv(CSV)


def test_row_count(df):
    assert len(df) == 150


def test_buyer_id_unique(df):
    assert df["buyer_id"].notna().all()
    assert df["buyer_id"].is_unique


def test_four_currencies(df):
    assert df["ccy_clean"].notna().all()
    assert set(df["ccy_clean"]) == {"USD", "EUR", "JPY", "CNY"}


@pytest.mark.parametrize("col", ["amt_num", "ar_balance_usd"])
def test_amount_not_negative(df, col):
    assert pd.api.types.is_numeric_dtype(df[col])
    assert df[col].notna().all()
    assert (df[col] >= 0).all()


def test_b072_unit_flag(df):
    assert df.loc[df["unit_flag"] == 1, "buyer_id"].tolist() == ["B072"]
    assert df.set_index("buyer_id").loc["B072", "amt_num"] == 8320
