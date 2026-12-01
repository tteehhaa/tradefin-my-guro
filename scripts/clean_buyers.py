"""2일차 바이어 표 정제. 규칙은 workbench/day2/rules/정제규칙.md 1~7칸(주석의 [n]은 칸 번호).
원본은 읽기만 하고, 다시 실행하면 아래 결과 파일 두 개를 새로 쓴다.
실행: uv run python scripts/clean_buyers.py   (저장소 맨 위 폴더에서)
"""
import hashlib
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/checkpoints/d2_start.xlsx"
FX_DAILY = ROOT / "data/checkpoints/fx_krw_daily.csv"
OUT = ROOT / "workbench/day2/outputs/d2_buyers_clean.csv"
REPORT = ROOT / "workbench/day2/outputs/dq_report.md"
ASOF = pd.Timestamp("2026-08-31")

CCY = {"USD": "USD", "usd": "USD", "US$": "USD", "EUR": "EUR", "euro": "EUR",
       "JPY": "JPY", "yen": "JPY", "CNY": "CNY", "RMB": "CNY"}
AR = ["ar_balance", "ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
FIN5 = ["current_assets", "current_liabilities", "total_liabilities", "equity", "revenue"]
RATIOS = ["current_ratio", "debt_to_equity", "dso_buyer", "op_margin"]
UNIT_LIMIT, UNIT_DIV = 10, 1000
COLS = ["buyer_id", "payment_method", "ccy_clean", "amt_num", "ar_balance_usd", "pct_current", "pct_ar_31p",
        "pct_91plus", "max_dpd", "avg_days_late", "late_ratio", "dpd_trend", "dispute_ratio", *RATIOS,
        "fin_missing", "neg_equity", "country_risk", "crc_unclassified", "unit_flag", "fx_chg_30d",
        "fx_chg_30d_lag30", "late_30d"]
NUM = re.compile(r"(?:[A-Z]{3}\s*)?(\d[\d,]*(?:\.\d+)?)(k?)(?:\s*[A-Z]{3})?")


def to_num(x):
    """[2] 공백·쉼표·통화 글자를 떼고 k는 1,000배. 바꾸지 못하면 멈춘다."""
    if not isinstance(x, str):
        return x
    m = NUM.fullmatch(x.strip())
    if not m:
        raise ValueError(f"숫자로 바꾸지 못한 글자: {x!r}")
    return float(m[1].replace(",", "")) * (1000 if m[2] else 1)


def load_fx():
    """[7] 기준일 환율표(index = 통화 4종): krw(1단위당 원), chg_30d, lag30."""
    t = pd.read_excel(SRC, sheet_name="fx_at_ref")
    t = t[t["ref_date"] == ASOF].set_index("ccy")
    d = pd.read_csv(FX_DAILY, encoding="utf-8-sig", parse_dates=["date"]).set_index("date").sort_index()
    at = lambda n: d.loc[:ASOF - pd.Timedelta(days=n)].iloc[-1]  # 달력일, 휴일이면 직전 관측일
    fx = {}
    for key, ccy, col, unit in (("USD", "USD", "usd_krw", 1), ("EUR", "EUR", "eur_krw", 1),
                                ("CNY", "CNY", "cny_krw", 1), ("JPY100", "JPY", "jpy100_krw", 100)):
        fx[ccy] = {"krw": t.loc[key, "krw_close"] / unit, "chg": t.loc[key, "chg_30d"],
                   "lag": at(30)[col] / at(60)[col] - 1}
    return pd.DataFrame(fx).T


def clean(raw, fx):
    """원본 표와 환율표를 받아 (결과 표, 대체값 중위수, 대체 전 빈칸 수)를 돌려준다."""
    d = raw.copy()
    d["ccy_clean"] = d["currency"].map(CCY)  # [1]
    if (bad := d.loc[d["ccy_clean"].isna(), "currency"].unique()).size:
        raise ValueError(f"매핑에 없는 통화 표기: {list(bad)}")
    for c in AR:  # [2]
        d[c] = pd.to_numeric(d[c].map(to_num))
    krw, usd = d["ccy_clean"].map(fx["krw"]), fx.loc["USD", "krw"]
    d["amt_num"] = d["ar_balance"].astype(float)
    d["unit_flag"] = (d["amt_num"] * krw / usd > d["credit_limit_usd"] * UNIT_LIMIT).astype(int)  # [4]
    d.loc[d["unit_flag"] == 1, "amt_num"] /= UNIT_DIV
    d["ar_balance_usd"] = d["amt_num"] * krw / usd  # [7]

    total = d[AR[1:]].sum(axis=1)  # 비중의 분모 = 구간 합. 0이면 빈칸
    total = total.where(total > 0)
    d["pct_current"] = d["ar_current"] / total
    d["pct_ar_31p"] = d[["ar_31_60", "ar_61_90", "ar_91p"]].sum(axis=1) / total
    d["pct_91plus"] = d["ar_91p"] / total
    n = d["invoices_12m"].where(d["invoices_12m"] > 0)
    d["avg_days_late"] = d["avg_days_late_12m"]
    d["late_ratio"] = d["late_invoices_12m"] / n
    d["dispute_ratio"] = d["dispute_cnt_12m"] / n
    d["dpd_trend"] = d["avg_dpd_last3m"] - d["avg_dpd_prev3m"]

    d["fin_missing"] = d[FIN5].isna().any(axis=1).astype(int)  # [3]
    d["neg_equity"] = (d["equity"] <= 0).astype(int)  # [5] 빈칸은 0
    d["current_ratio"] = d["current_assets"] / d["current_liabilities"]
    d["debt_to_equity"] = (d["total_liabilities"] / d["equity"]).where(d["equity"] > 0)
    d["dso_buyer"] = d["accounts_receivable"] / d["revenue"] * 365
    d["op_margin"] = d["operating_income"] / d["revenue"]
    med, blank = d[RATIOS].median(), d[RATIOS].isna().sum()
    for c in RATIOS:
        fill = d[c].isna() if c != "debt_to_equity" else d[c].isna() & (d["neg_equity"] == 0)
        d.loc[fill, c] = med[c]

    crc = d["oecd_crc"].astype(str).str.strip()  # [6]
    d["crc_unclassified"] = (crc == "-").astype(int)
    d["country_risk"] = pd.to_numeric(crc.where(crc != "-", "0")).astype(int)
    d["fx_chg_30d"] = d["ccy_clean"].map(fx["chg"])
    d["fx_chg_30d_lag30"] = d["ccy_clean"].map(fx["lag"])
    out = d[COLS].copy()
    out["ar_balance_usd"] = out["ar_balance_usd"].round(2)
    f = ["pct_current", "pct_ar_31p", "pct_91plus", "late_ratio", "dispute_ratio", "dpd_trend", *RATIOS, "fx_chg_30d", "fx_chg_30d_lag30"]
    out[f] = out[f].round(6)
    return out, med, blank


def report(raw, out, med, blank, fx, digest):
    text = {c: int(raw[c].map(lambda x: isinstance(x, str)).sum()) for c in AR}
    b = out.set_index("buyer_id")
    r72 = raw.set_index("buyer_id").loc["B072"]
    z = out.isna().sum()
    neg = out.loc[out["neg_equity"] == 1, "buyer_id"].tolist()
    unit = out.loc[out["unit_flag"] == 1, "buyer_id"].tolist()
    ccy = out["ccy_clean"].value_counts()
    L = ["# 2일차 바이어 정제 전·후 비교", "",
         "`scripts/clean_buyers.py`가 만든 파일이다. 규칙은 `workbench/day2/rules/정제규칙.md` 1~7칸.", "",
         "| 항목 | 내용 |", "|---|---|",
         f"| 원본 | `data/checkpoints/d2_start.xlsx` · 시트 `buyers` · {raw.shape[0]}행 × {raw.shape[1]}열 |",
         f"| 결과 | `d2_buyers_clean.csv` · {out.shape[0]}행 × {out.shape[1]}열 |",
         f"| 원본 확인 | SHA-256 `{digest[:8]}…{digest[-6:]}`, 실행 전후 같음 |", "",
         "## 1. 전·후 건수", "", "| 칸 | 항목 | 전 | 후 |", "|---:|---|---|---|",
         f"| 1 | 통화 표기 | {raw['currency'].nunique()}종 | {out['ccy_clean'].nunique()}종(" + " · ".join(f"{k} {ccy[k]}" for k in ("USD", "EUR", "JPY", "CNY")) + ") |",
         f"| 2 | 글자 섞인 칸 | {sum(text.values())}칸(" + " · ".join(f"{k} {v}" for k, v in text.items() if v) + ") | 0칸 |",
         f"| 3 | `fin_missing` = 1 | – | {out['fin_missing'].sum()}행 |"]
    for c in RATIOS:
        L.append(f"| 3 | `{c}` 빈칸 | {blank[c]}행 | {z[c]}행 |")
    L += [f"| 4 | 단위 의심 | – | {len(unit)}행({', '.join(unit)}) |",
          f"| 5 | `neg_equity` = 1 | – | {len(neg)}행({', '.join(neg)}), `debt_to_equity` 빈칸 |",
          f"| 6 | `oecd_crc` `-` | {(raw['oecd_crc'].astype(str) == '-').sum()}행 | `crc_unclassified` = 1 {out['crc_unclassified'].sum()}행 |", "",
          "## 2. 대체값(대체 전 150행의 중위수)", "", "| 열 | 중위수 | 채운 행 |", "|---|---:|---:|"]
    L += [f"| `{c}` | {med[c]:.4f} | {blank[c] - z[c]} |" for c in RATIOS]
    L += ["", "## 3. 바뀐 금액", "", "| `buyer_id` | 원본 | 통화 | `amt_num` | `ar_balance_usd` |", "|---|---:|---|---:|---:|",
          f"| B072(단위) | {r72['ar_balance']:,} | {r72['currency']} | {b.loc['B072', 'amt_num']:,.0f} | {b.loc['B072', 'ar_balance_usd']:,.2f} |",
          f"| B141(`k`) | {raw.set_index('buyer_id').loc['B141', 'ar_balance']} | EUR | {b.loc['B141', 'amt_num']:,.0f} | {b.loc['B141', 'ar_balance_usd']:,.2f} |", "",
          "## 4. 환율(기준일 2026-08-31)", "", "| 통화 | 1단위당 원 | `fx_chg_30d` | `fx_chg_30d_lag30` |", "|---|---:|---:|---:|"]
    L += [f"| {k} | {v['krw']:,.4f} | {v['chg']:.4f} | {v['lag']:.4f} |" for k, v in fx.iterrows()]
    L += ["", "## 5. 규칙 문서에 없는 파생 열의 계산식", "", "| 열 | 계산식 | 빈칸 | 근거 |", "|---|---|---:|---|",
          f"| `pct_current` · `pct_ar_31p` · `pct_91plus` | 해당 구간 ÷ 다섯 구간의 합. 합이 0이면 빈칸 | {z['pct_current']} | 사전 `d3_start_features` |",
          f"| `avg_days_late` | `avg_days_late_12m` 그대로 | {z['avg_days_late']} | 사전 `d2_start`. 빈칸은 모두 12개월 인보이스 0건 |",
          f"| `late_ratio` | `late_invoices_12m` ÷ `invoices_12m`. 0건이면 빈칸 | {z['late_ratio']} | 같은 이름의 정의 없음. 사전 `late_share_180d`를 참고함(확인 필요) |",
          f"| `dpd_trend` | `avg_dpd_last3m` − `avg_dpd_prev3m`. 한쪽이 빈칸이면 빈칸 | {z['dpd_trend']} | 사전 `d3_start_features` |",
          f"| `dispute_ratio` | `dispute_cnt_12m` ÷ `invoices_12m`. 0건이면 빈칸 | {z['dispute_ratio']} | 같은 이름의 정의 없음. 사전 `dispute_share_365d`를 참고함(확인 필요) |", "",
          "- 비중의 분모는 구간 합이다. B141은 잔액(47,000)과 구간 합(47,030)이 달라 잔액을 쓰면 비중이 1을 넘을 수 있다.",
          "- 거래 이력의 빈칸은 채우지 않았다.", "- `late_30d`는 정답 열이라 계산에 쓰지 않고 그대로 옮겼다.", ""]
    return "\n".join(L)


def main():
    sha = lambda: hashlib.sha256(SRC.read_bytes()).hexdigest()
    before = sha()
    raw = pd.read_excel(SRC, sheet_name="buyers", keep_default_na=False, na_values=[""])
    fx = load_fx()
    out, med, blank = clean(raw, fx)
    if len(out) != len(raw) or out["buyer_id"].duplicated().any():
        raise ValueError("행 수가 다르거나 buyer_id가 겹친다")
    if sha() != before:
        raise RuntimeError("원본이 바뀌었다")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False, encoding="utf-8", lineterminator="\n")
    REPORT.write_text(report(raw, out, med, blank, fx, before), encoding="utf-8")
    print("저장", OUT.relative_to(ROOT), out.shape, "·", REPORT.relative_to(ROOT))


if __name__ == "__main__":
    main()
