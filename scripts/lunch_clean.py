"""3일차 실습 C — 점심 기록 정제 (규칙 표: workbench/day3/outputs/lunch_rules.md).

실행: uv run python scripts/lunch_clean.py
입력: labs/day3/lab-c/hanbit_lunch_log.csv (UTF-8 BOM, 읽기만 함)
출력: workbench/day3/outputs/lunch_clean.csv · lunch_clean_log.md
적용 순서: R1 → R2 → R3 → R4 → R5 → R10 → R6 → R7 → R8 → R9
"""

import math
import re
from datetime import date
from pathlib import Path

import pandas as pd

SRC = Path("labs/day3/lab-c/hanbit_lunch_log.csv")
OUT_DIR = Path("workbench/day3/outputs")
OUT_CSV = OUT_DIR / "lunch_clean.csv"
OUT_LOG = OUT_DIR / "lunch_clean_log.md"

# R6 '수기 집계' 줄: 수강생 결정 = 뺀다
HANDWRITTEN_DECISION = "뺀다"

WD_NAMES = ["월", "화", "수", "목", "금", "토", "일"]
WD_WRITTEN = {"월": 0, "화": 1, "수": 2, "목": 3, "금": 4,
              "월요일": 0, "화요일": 1, "수요일": 2, "목요일": 3, "금요일": 4,
              "Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4}
WEATHER = {"맑음": "맑음", "맑": "맑음", "sunny": "맑음",
           "흐림": "흐림", "구름많음": "흐림", "cloudy": "흐림",
           "비": "비", "rain": "비", "우천": "비", "소나기": "비", "흐리고 비": "비",
           "눈": "눈", "snow": "눈", "": "모름"}
MENU = {"돈까스": "돈가스", "카레라이스": "카레", "제육": "제육볶음",
        "치킨마요덮밥": "치킨마요", "김치 찌개": "김치찌개"}
EVENT = {"외부손님": "외부 손님 방문", "전사교육": "전사 교육"}


def parse_date(s: str) -> date:
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mo, d = int(m[1]), int(m[2])
        return date(2025 if mo >= 10 else 2026, mo, d)
    raise ValueError(f"날짜를 읽지 못함: {s!r}")


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


raw = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
COLS = list(raw.columns)
df = raw.copy()
df["_order"] = range(len(df))  # 원본 줄 순서(R4 '나중 줄' 판단용)
log = []  # (규칙, 할 일, 줄 수, 남은 줄 수)
start = len(df)

# R1 날짜
new = df["날짜"].map(lambda s: parse_date(s).isoformat())
n = int((new != df["날짜"]).sum())
df["날짜"] = new
log.append(("R1", "날짜를 YYYY-MM-DD로 고침", n, len(df)))

# R2 요일 — 적힌 요일이 실제와 '달랐던' 줄만 센다
actual = df["날짜"].map(lambda s: date.fromisoformat(s).weekday())
n = int((df["요일"].map(WD_WRITTEN) != actual).sum())
df["요일"] = actual.map(lambda i: WD_NAMES[i])
log.append(("R2", "요일을 날짜에서 다시 계산(실제 요일과 달랐던 줄)", n, len(df)))

# R3 휴무
m = df["비고"].str.strip() == "휴무"
df = df[~m]
log.append(("R3", "휴무 줄 뺌", int(m.sum()), len(df)))

# R4 같은 날짜 두 줄
before = len(df)
df = df.assign(_re=df["비고"].str.contains("재집계").astype(int))
df = df.sort_values(["날짜", "_re", "_order"]).drop_duplicates("날짜", keep="last").drop(columns="_re")
log.append(("R4", "같은 날짜 두 줄 중 하나 뺌(재집계 줄, 없으면 나중 줄을 남김)", before - len(df), len(df)))

# R5 식수 빈칸
m = df["식수"].str.strip() == ""
df = df[~m]
log.append(("R5", "식수 빈칸 줄 뺌", int(m.sum()), len(df)))

# R10 출근예정 빈칸 — 같은 요일 바로 앞 기록 4개(출근예정 있는 줄)의 median, 반올림
df = df.sort_values("날짜").reset_index(drop=True)
has = df["출근예정"].str.strip() != ""
filled = []
for i in df.index[~has]:
    prev = df[(df.index < i) & has & (df["요일"] == df.at[i, "요일"])].tail(4)
    val = round_half_up(prev["출근예정"].astype(float).median())
    filled.append((df.at[i, "날짜"], df.at[i, "요일"], ", ".join(prev["출근예정"]), val))
    df.at[i, "출근예정"] = str(val)
log.append(("R10", "출근예정 빈칸 채움(같은 요일 앞 4개 median)", len(filled), len(df)))

# R6 불가능한 식수 + '수기 집계'
att = df["출근예정"].astype(float)
eat = df["식수"].astype(float)
hand = df["비고"].str.strip() == "수기 집계"
if HANDWRITTEN_DECISION == "×10 보정":
    df.loc[hand, "식수"] = (eat[hand] * 10).astype(int).astype(str)
    eat = df["식수"].astype(float)
    bad = ((eat > att) | (eat < att * 0.2)) & ~hand
else:  # 뺀다
    bad = (eat > att) | (eat < att * 0.2) | hand
removed_r6 = df.loc[bad, ["날짜", "출근예정", "식수", "비고"]]
df = df[~bad]
log.append(("R6", f"불가능한 식수 줄 뺌('수기 집계' 줄: {HANDWRITTEN_DECISION})", int(bad.sum()), len(df)))

# R7 날씨
src = df["날씨"].str.strip()
unknown = sorted(set(src) - set(WEATHER))
if unknown:
    raise ValueError(f"규칙에 없는 날씨 표기: {unknown}")
new = src.map(WEATHER)
n = int((new != df["날씨"]).sum())
df["날씨"] = new
log.append(("R7", "날씨를 맑음 · 흐림 · 비 · 눈(빈칸 → 모름)으로", n, len(df)))

# R8 최고기온
new = df["최고기온"].str.replace("℃", "", regex=False).str.replace("°C", "", regex=False).str.replace(" ", "", regex=False)
n = int((new != df["최고기온"]).sum())
df["최고기온"] = new
log.append(("R8", "최고기온 단위 · 공백 뗌", n, len(df)))

# R9 이름 통일 — 메뉴와 행사를 따로 세어 더한다
new_menu = df["메인메뉴"].replace(MENU)
new_event = df["행사"].replace(EVENT)
n_menu = int((new_menu != df["메인메뉴"]).sum())
n_event = int((new_event != df["행사"]).sum())
df["메인메뉴"], df["행사"] = new_menu, new_event
log.append(("R9", f"이름 통일(메뉴 {n_menu} + 행사 {n_event})", n_menu + n_event, len(df)))

# 마무리
df["월급날"] = (df["월급날"].str.strip() == "Y").astype(int)
df["출근예정"] = df["출근예정"].astype(float).astype(int)
df["식수"] = df["식수"].astype(float).astype(int)
df = df.sort_values("날짜")[COLS]
OUT_DIR.mkdir(parents=True, exist_ok=True)
df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

# 로그
L = ["# 한빛식당 점심 기록 정제 로그", "",
     f"규칙 표 `workbench/day3/outputs/lunch_rules.md` · 코드 `scripts/lunch_clean.py` · 결과 `{OUT_CSV}`", "",
     f"- 처음 줄 수: {start}줄 → 남은 줄 수: {len(df)}줄",
     f"- 날짜 범위: {df['날짜'].min()} – {df['날짜'].max()}",
     f"- '수기 집계' 줄: {HANDWRITTEN_DECISION}", "",
     "세는 법: 그 규칙을 적용할 때 남아 있는 줄에서 센다.", "",
     "| 순서 | 규칙 | 할 일 | 고친(뺀) 줄 수 | 남은 줄 수 |", "|---:|---|---|---:|---:|"]
L += [f"| {i} | {r} | {t} | {n} | {left} |" for i, (r, t, n, left) in enumerate(log, 1)]
L += ["", "## R10으로 채운 출근예정", "", "| 날짜 | 요일 | 앞 4개 | 채운 값 |", "|---|---|---|---:|"]
L += [f"| {d} | {w} | {p} | {v} |" for d, w, p, v in filled]
L += ["", "## R6으로 뺀 줄", "", "| 날짜 | 출근예정 | 식수 | 비고 |", "|---|---:|---:|---|"]
L += [f"| {r['날짜']} | {r['출근예정']} | {r['식수']} | {r['비고']} |" for _, r in removed_r6.iterrows()]
OUT_LOG.write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
