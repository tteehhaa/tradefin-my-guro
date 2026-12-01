"""2일차 뉴스 점수 검사. 규칙은 workbench/day2/prompts/news_score_v1.md.
읽기만 하고 고치지 않는다. 위반이 있으면 행을 출력하고 종료 코드 1로 끝난다.
실행: uv run python scripts/validate_scores.py [검사할 jsonl]   (저장소 맨 위 폴더에서)
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/checkpoints/d2_news.csv"
SCORED = ROOT / "workbench/day2/outputs/news_scored.jsonl"
N_ROWS = 100


def label_of(score):
    if score <= 2:
        return "severe"
    if score <= 4:
        return "high"
    return "watch" if score == 5 else "low"


def check_row(row, src):
    """점수 한 행의 위반 목록. src는 같은 news_id의 원문 행(없으면 None)."""
    bad = []
    score = row.get("news_sent_0_10")
    if type(score) is not int or not 0 <= score <= 10:  # bool · 7.0 · "7"도 위반
        bad.append(f"점수: 0–10 정수가 아님({score!r})")
    elif row.get("label") != label_of(score):
        bad.append(f"라벨: {score}점은 {label_of(score)}인데 {row.get('label')!r}")
    ev = row.get("evidence")
    if not isinstance(ev, str) or not ev.strip():  # 빈 글자는 어느 원문에나 '포함'되므로 따로 막는다
        bad.append("evidence: 비어 있음")
    elif src and ev not in src["headline"] and ev not in src["body_short"]:
        bad.append(f"evidence: 원문에 없음({ev!r})")
    return bad


def validate(lines, source):
    """(행 번호, news_id, 위반)의 목록. 행 번호 0은 파일 전체의 위반."""
    bad, seen = [], set()
    if len(lines) != N_ROWS:
        bad.append((0, "-", f"줄 수: {N_ROWS}줄이 아니라 {len(lines)}줄"))
    for i, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            row = None
        if not isinstance(row, dict):
            bad.append((i, "-", "JSON 한 줄이 아님"))
            continue
        nid = row.get("news_id")
        if nid not in source:
            bad.append((i, nid, "news_id: 원문에 없음"))
        if nid in seen:
            bad.append((i, nid, "news_id: 중복"))
        seen.add(nid)
        bad += [(i, nid, b) for b in check_row(row, source.get(nid))]
    return bad


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else SCORED
    with open(SRC, encoding="utf-8-sig", newline="") as f:
        source = {r["news_id"]: r for r in csv.DictReader(f)}
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[-1] == "":  # 파일 끝 줄바꿈
        lines.pop()
    bad = validate(lines, source)
    for i, nid, why in bad:
        print(f"{i}행 {nid} {why}")
    print(f"{path.name}: {len(lines)}줄, 위반 {len(bad)}건")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
