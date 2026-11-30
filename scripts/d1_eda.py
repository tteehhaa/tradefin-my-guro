"""1일차 EDA: 분석용 표(메모리)와 연체 바이어 집계. 원본은 읽기만 하고 파일을 쓰지 않는다.
노트북 workbench/day1/notebooks/d1_eda.ipynb 가 불러 쓴다.
화면 확인: uv run python scripts/d1_eda.py   (저장소 맨 위 폴더에서)

정리 규칙(근거: d1_quality_report.md, d1_code_table.csv)
 R1 중복     buyer_id 가 같으면 앞 행만 남긴다(63·107·123행 제외). 사람 확인함.
 R2 연체일   '일'·'days' 단위는 떼고 숫자로 바꾼다. '-'(B058)·'확인중'(B066)은 빈값. 0으로 바꾸지 않는다.
 R3 결제방식 payment_terms_raw 를 코드표와 글자 그대로 맞춘다. 없는 표기가 있으면 멈춘다.
 R4 국가     집계는 country_code. 국가명은 코드별로 가장 많이 쓴 표기로 맞춘다.
 R5 통화     usd·US$ = USD, € = EUR, ¥ = JPY(두 행 모두 인보이스 통화가 JPY).
 R6 금액     통화 글자·쉼표만 뗀다. 'k'·'약' 어림값과 빈칸은 빈값. B135 는 원래 값을 두고 표시만 한다.
 R7 구분값   industry 빈칸 = '미상', oecd_crc '-' = '비분류'.
 그대로 둔 열: since_date, 재무 열, pay_score(차트에 쓰지 않음. 빈칸은 빈칸으로 둔다).

연체 바이어 = max_dpd_days > 0. 비율의 분모는 판정 가능(연체일이 숫자인) 바이어 수.
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/day1/d1_buyers_raw.xlsx"
CODES = ROOT / "workbench/day1/outputs/d1_code_table.csv"
CODE_ORDER = ["TT_ADV", "TT_SPLIT_30_70", "LC_SIGHT", "LC_USANCE", "DP", "DA", "OA"]
CURRENCY = {"usd": "USD", "US$": "USD", "€": "EUR", "¥": "JPY"}
MIN_N = 5  # 바이어가 이보다 적은 집단은 '표본 작음'


def dpd(x):
    m = re.fullmatch(r"(\d+)\s*(일|days)?", str(x).strip())
    return int(m[1]) if m else None


def amount(x):
    if isinstance(x, (int, float)):
        return x
    m = re.fullmatch(r"(?:USD\s*)?(\d[\d,]*(?:\.\d+)?)", str(x).strip())
    return float(m[1].replace(",", "")) if m else None


def load():
    """원본과 코드표를 읽어 (원본 표, 분석용 표)를 돌려준다."""
    raw = pd.read_excel(SRC, sheet_name="buyers", keep_default_na=False, na_values=[""])
    codes = pd.read_csv(CODES, encoding="utf-8-sig", keep_default_na=False)
    codes = dict(zip(codes["원래 표기"], codes["표준 코드"]))

    df = raw.copy()
    df.insert(0, "excel_row", df.index + 2)
    df["pay_code"] = df["payment_terms_raw"].map(codes)  # R3
    if (miss := df.loc[df["pay_code"].isna(), "payment_terms_raw"].unique()).size:
        raise ValueError(f"코드표에 없는 결제조건: {list(miss)}")
    main = df.groupby("country_code")["country"].agg(lambda s: s.value_counts().index[0])
    df["country"] = df["country_code"].map(main)  # R4
    df["ar_currency"] = df["ar_currency"].replace(CURRENCY)  # R5
    for c in ("ar_balance", "overdue_amount"):  # R6
        df[c] = pd.to_numeric(df[c].map(amount), errors="coerce")
    df["ar_check"] = df["buyer_id"].eq("B135")
    df["industry"] = df["industry"].fillna("미상")  # R7
    df["oecd_crc"] = df["oecd_crc"].replace("-", "비분류")
    df["max_dpd_days"] = pd.array([dpd(x) for x in df["max_dpd_days"]], dtype="Int64")  # R2
    df = df.drop_duplicates("buyer_id", keep="first").reset_index(drop=True)  # R1
    df["late"] = (df["max_dpd_days"] > 0).astype("boolean")  # 연체일이 빈값이면 빈값
    return raw, df


def late_table(df, by):
    """집단별 바이어 수 · 확인 필요 · 판정 가능 · 연체 · 비율(%)."""
    g = df.groupby(by)["late"]
    t = pd.DataFrame({"바이어": g.size(), "판정 가능": g.count(), "연체": g.sum().astype(int)})
    t.insert(1, "확인 필요", t["바이어"] - t["판정 가능"])
    t["비율"] = t["연체"] / t["판정 가능"] * 100
    t["표본 작음"] = t["바이어"] < MIN_N
    return t


def pay_table(df):
    return late_table(df, "pay_code").reindex(CODE_ORDER)


def pay_markdown(df):
    """d1_eda_notes.md 에 싣는 결제방식별 표의 줄 목록."""
    t = pay_table(df)
    out = ["| 결제방식(표준 코드) | 바이어 수 | 확인 필요 | 판정 가능 | 연체 바이어 수 | 연체 바이어 비율 | 비고 |", "|---|---:|---:|---:|---:|---:|---|"]
    for code, r in t.iterrows():
        out.append(f"| {code} | {r['바이어']} | {r['확인 필요']} | {r['판정 가능']} | {r['연체']} | {r['비율']:.1f}% | {'표본 작음' if r['표본 작음'] else ''} |")
    s = t[["바이어", "확인 필요", "판정 가능", "연체"]].sum()
    out.append(f"| 합계 | {s['바이어']} | {s['확인 필요']} | {s['판정 가능']} | {s['연체']} | {s['연체'] / s['판정 가능'] * 100:.1f}% |  |")
    return out


if __name__ == "__main__":
    raw, df = load()
    print("원본", raw.shape, "→ 분석용", df.shape)
    print("연체일 확인 필요", df.loc[df["late"].isna(), "buyer_id"].tolist())
    print("\n".join(pay_markdown(df)))
    print(late_table(df, "country_code").sort_values("비율", ascending=False).round(1))
