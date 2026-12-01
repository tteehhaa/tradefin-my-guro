"""2일차 뉴스 점수 평가. 정답 20건과 비교해 workbench/day2/outputs/eval.md를 새로 쓴다.
실행: uv run python scripts/eval_scores.py   (저장소 맨 위 폴더에서)
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NEWS = ROOT / "data/checkpoints/d2_news.csv"
ANSWER = ROOT / "data/checkpoints/d2_news_answer.csv"
SCORED = ROOT / "workbench/day2/outputs/news_scored.jsonl"
OUT = ROOT / "workbench/day2/outputs/eval.md"
N_ANSWER, N_TOP = 20, 2

# 사람이 읽고 쓴 이유. 상위 2건이 바뀌면 KeyError로 멈추므로 다시 쓴다.
WHY = {
    "N01371": "감원 비율 6%를 규칙의 '대규모 감원'보다 약하다고 보아 3–4점 중 4점을 주었으나, 정답은 3점이다.",
    "N01314": "잃은 계약의 매출 비중이 약 5%로 작아 3–4점 중 4점을 주었으나, 정답은 3점이다.",
}


def load():
    scored = pd.read_json(SCORED, lines=True)
    d = (pd.read_csv(ANSWER, encoding="utf-8-sig")
         .merge(scored, on="news_id", how="left", validate="1:1")
         .merge(pd.read_csv(NEWS, encoding="utf-8-sig")[["news_id", "headline", "body_short"]],
                on="news_id", how="left", validate="1:1"))
    if len(d) != N_ANSWER or d[["news_sent_0_10", "headline"]].isna().any().any():
        raise ValueError("정답 20건과 짝이 맞지 않는 행이 있다")
    d["pred"] = d["news_sent_0_10"].astype(int)
    d["true"] = d["news_sent_0_10_true"]
    d["diff"] = d["pred"] - d["true"]
    d["abs"] = d["diff"].abs()
    return d


def report(d):
    n = len(d)
    total, within, same = int(d["abs"].sum()), int((d["abs"] <= 2).sum()), int((d["label"] == d["label_true"]).sum())
    # 차이가 큰 순, 같으면 정답 점수가 낮은(위험이 큰) 순, 그다음 파일 순
    order = d.sort_values(["abs", "true"], ascending=[False, True], kind="stable")
    miss = order[order["abs"] > 0]
    ties = int((d["abs"] == d["abs"].max()).sum())
    L = ["# 뉴스 점수 평가 (news_score v1)", "",
         f"- 대상: `news_scored.jsonl` 100건 중 정답이 있는 {n}건",
         "- 정답: `data/checkpoints/d2_news_answer.csv`",
         "- 계산: `uv run python scripts/eval_scores.py`", "",
         "## 1. 결과", "",
         "| 지표 | 계산식 | 값 |", "|---|---|---:|",
         f"| MAE | 절대 차이의 합 ÷ 건수 = {total} ÷ {n} | {total / n:.2f} |",
         f"| ±2 이내 비율 | 절대 차이 2 이하 건수 ÷ 건수 = {within} ÷ {n} | {within / n:.0%} |",
         f"| 라벨 일치율 | 라벨이 같은 건수 ÷ 건수 = {same} ÷ {n} | {same / n:.0%} |", "",
         "차이 = 내 점수 − 정답 점수", "",
         f"정답 라벨 구성: " + ", ".join(f"{k} {int((d['label_true'] == k).sum())}건"
                                   for k in ("severe", "high", "watch", "low")), "",
         f"## 2. 차이가 가장 큰 {N_TOP}건", "",
         f"최대 차이는 {int(d['abs'].max())}점이고 {ties}건이 같다. "
         f"이 중 정답 점수가 낮은(위험이 큰) 순으로 {N_TOP}건을 골랐다."]
    for r in order.head(N_TOP).itertuples():
        L += ["", f"### {r.news_id} ({r.buyer_id}): 내 점수 {r.pred}, 정답 {r.true}, 차이 {r.diff:+d}", "",
              f"- headline: {r.headline}", f"- body_short: {r.body_short}",
              f"- 이유: {WHY[r.news_id]}", f"- 정답 비고 원문: {r.note_ko}"]
    L += ["", f"## 3. 차이가 있는 {len(miss)}건", "",
          "| news_id | 내 점수 | 정답 | 차이 | 내 라벨 | 정답 라벨 | headline |", "|---|---:|---:|---:|---|---|---|"]
    L += [f"| {r.news_id} | {r.pred} | {r.true} | {r.diff:+d} | {r.label} | {r.label_true} | {r.headline} |"
          for r in miss.itertuples()]
    L += ["", "## 4. 한계", "",
          f"- 정답이 {n}건뿐이라 한 건이 라벨 일치율을 {1 / n:.0%}포인트 움직인다.",
          f"- 정답이 없는 {100 - n}건의 정확도는 확인하지 못했다.",
          "- 합성 뉴스로 잰 값이다. 실제 뉴스에서의 정확도는 확인 필요.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    text = report(load())
    OUT.write_text(text, encoding="utf-8")
    print(text)
