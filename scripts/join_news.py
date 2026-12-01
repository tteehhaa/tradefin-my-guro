"""2일차 뉴스 창 집계와 바이어 표 결합. 검사를 통과해야 d2_end_features.csv를 쓴다.
열 정의: data/data_dictionary.xlsx columns 시트(d3_start_features). 기사가 없으면 평균 5, 최솟값 빈칸.
실행: uv run python scripts/join_news.py   (저장소 맨 위 폴더에서)
"""
from pathlib import Path

import pandas as pd

from clean_buyers import ASOF, SRC, load_fx

ROOT = Path(__file__).resolve().parents[1]
NEWS = ROOT / "data/checkpoints/d2_news.csv"
SCORED = ROOT / "workbench/day2/outputs/news_scored.jsonl"
CLEAN = ROOT / "workbench/day2/outputs/d2_buyers_clean.csv"
OUT = ROOT / "workbench/day2/outputs/d2_end_features.csv"
START = pd.Timestamp("2026-08-01")  # 창 (START, ASOF]: 8월 1일은 빼고 8월 31일은 넣는다
NO_NEWS_MEAN = 5
NEW = ["overdue_usd", "cum_dpd_days", "news_cnt_30d", "news_sent_0_10_30d", "news_sent_min_30d",
       "news_risk_30d", "no_news_flag"]


def check(name, ok, value):
    print(f"[{'통과' if ok else '실패'}] {name}: {value}")
    if not ok:
        raise SystemExit(f"검사 실패: {name}")


def in_window(d):
    return d[(d["date"] > START) & (d["date"] <= ASOF)]


def load_scored():
    s = pd.read_json(SCORED, lines=True, convert_dates=False)
    s["date"] = pd.to_datetime(s["date"], format="%Y-%m-%d")
    return s


def overdue():
    """기준일 행만 골라 미납액을 USD로 환산한다. USD = 금액 × 통화의 원화 환율 ÷ 달러의 원화 환율."""
    r = pd.read_excel(SRC, sheet_name="buyer_features_raw")
    r = r[r["ref_date"] == ASOF].copy()
    krw = load_fx()["krw"]  # 엔화는 100엔 환율을 100으로 나눈 값
    rate = r["overdue_ccy"].map(krw)
    check("환율이 없는 미납 통화", rate.notna().all(), f"{rate.isna().sum()}행")
    r["overdue_usd"] = (r["overdue_amount"] * rate / krw["USD"]).round(2)
    return r[["buyer_id", "overdue_usd", "cum_dpd_days"]]


def main():
    base = pd.read_csv(CLEAN, dtype=str, keep_default_na=False)  # 글자로 읽어 실습 A의 값을 그대로 옮긴다
    scored = load_scored()
    win = in_window(scored)
    news = pd.read_csv(NEWS, encoding="utf-8-sig", parse_dates=["date"])
    check("창 안의 9월 기사", (win["date"] >= "2026-09-01").sum() == 0,
          f"{(win['date'] >= '2026-09-01').sum()}건 (창 {win['date'].min():%m-%d}~{win['date'].max():%m-%d}, {len(win)}건)")
    src_win = in_window(news)
    check("창 안 원문 기사와 채점 기사가 같음", set(src_win["news_id"]) == set(win["news_id"]) and win["news_id"].is_unique,
          f"원문 {len(src_win)}건, 채점 {len(win)}건")
    check("바이어 표에 없는 뉴스 바이어", win["buyer_id"].isin(base["buyer_id"]).all(),
          f"{(~win['buyer_id'].isin(base['buyer_id'])).sum()}건")

    agg = win.groupby("buyer_id")["news_sent_0_10"].agg(
        news_cnt_30d="count", news_sent_0_10_30d="mean", news_sent_min_30d="min").reset_index()
    out = (base.merge(overdue(), on="buyer_id", how="left", validate="1:1")
           .merge(agg, on="buyer_id", how="left", validate="1:1"))
    out["no_news_flag"] = out["news_cnt_30d"].isna().astype(int)
    out["news_cnt_30d"] = out["news_cnt_30d"].fillna(0).astype(int)
    out["news_sent_0_10_30d"] = out["news_sent_0_10_30d"].fillna(NO_NEWS_MEAN).round(6)
    out["news_sent_min_30d"] = out["news_sent_min_30d"].astype("Int64")  # 기사가 없으면 빈칸
    out["news_risk_30d"] = (10 - out["news_sent_0_10_30d"]).round(6)
    out = out[[c for c in base.columns if c != "late_30d"] + NEW + ["late_30d"]]

    check("행 수 150", len(out) == 150, f"{len(out)}행")
    check("buyer_id 중복 0", not out["buyer_id"].duplicated().any(), f"{out['buyer_id'].duplicated().sum()}건")
    check("첫 열 buyer_id, 끝 열 late_30d", out.columns[0] == "buyer_id" and out.columns[-1] == "late_30d",
          f"{len(out.columns)}열")
    check("바이어별 기사 수의 합 = 창 안 기사 수", out["news_cnt_30d"].sum() == len(win), f"{out['news_cnt_30d'].sum()}건")
    check("미납·누적연체 빈칸 0", out[["overdue_usd", "cum_dpd_days"]].notna().all().all(),
          f"{out[['overdue_usd', 'cum_dpd_days']].isna().sum().sum()}칸")
    out.to_csv(OUT, index=False, encoding="utf-8", lineterminator="\n")
    print("저장", OUT.relative_to(ROOT), out.shape,
          f"· 뉴스 있음 {(out['no_news_flag'] == 0).sum()}행 · 없음 {out['no_news_flag'].sum()}행")


if __name__ == "__main__":
    main()
