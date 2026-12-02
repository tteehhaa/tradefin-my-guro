"""3일차 실습 C — 점심 기록 진단 (원본은 읽기만 한다).

실행: uv run python scripts/lunch_quality.py
입력: labs/day3/lab-c/hanbit_lunch_log.csv (UTF-8 BOM)
출력: workbench/day3/outputs/lunch_quality.md
"""

import re
from datetime import date
from pathlib import Path

import pandas as pd

SRC = Path("labs/day3/lab-c/hanbit_lunch_log.csv")
OUT = Path("workbench/day3/outputs/lunch_quality.md")

WEEKDAY = {"월": 0, "화": 1, "수": 2, "목": 3, "금": 4,
           "월요일": 0, "화요일": 1, "수요일": 2, "목요일": 3, "금요일": 4,
           "Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4}
WEATHER_OK = {"맑음", "흐림", "비", "눈"}
MENU_ALIAS = {"돈까스", "카레라이스", "제육", "치킨마요덮밥", "김치 찌개"}
EVENT_ALIAS = {"외부손님", "전사교육"}


def parse_date(s: str):
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mo, d = int(m[1]), int(m[2])
        return date(2025 if mo >= 10 else 2026, mo, d)
    return None


def to_int(s: str):
    s = s.strip()
    return int(float(s)) if s else None


def examples(values, n=2):
    """원본 글자 그대로, 서로 다른 값 n개."""
    seen = []
    for v in values:
        if v not in seen:
            seen.append(v)
        if len(seen) == n:
            break
    return " · ".join(f"`{v}`" if v != "" else "(빈칸)" for v in seen)


def row_text(r):
    return f"`{r['날짜']}` 출근 {r['출근예정'] or '(빈칸)'} / 식수 {r['식수'] or '(빈칸)'}"


df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
df["_date"] = df["날짜"].map(parse_date)
df["_att"] = df["출근예정"].map(to_int)
df["_eat"] = df["식수"].map(to_int)
closed = df["비고"].str.strip() == "휴무"
open_ = df[~closed]

unparsed = df[df["_date"].isna()]
dmin, dmax = df["_date"].dropna().min(), df["_date"].dropna().max()

# --- 종류별 ---
issues = []

m = ~df["날짜"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")
issues.append(("날짜 형식 섞임(YYYY-MM-DD 아님)", m.sum(), examples(df.loc[m, "날짜"])))

m = ~df["요일"].isin(["월", "화", "수", "목", "금"])
issues.append(("요일 표기 섞임(한 글자 요일 아님)", m.sum(), examples(df.loc[m, "요일"])))

dup = df[df["_date"].duplicated(keep=False) & df["_date"].notna()]
issues.append(("같은 날짜가 두 줄", len(dup),
               " · ".join(row_text(r) for _, r in dup.head(2).iterrows())))

issues.append(("휴무 줄(비고 `휴무`)", closed.sum(),
               " · ".join(row_text(r) for _, r in df[closed].head(2).iterrows())))

m = df["식수"].str.strip() == ""
issues.append(("식수 빈칸", m.sum(), " · ".join(row_text(r) for _, r in df[m].head(2).iterrows())))

o = open_.dropna(subset=["_att", "_eat"])
o = o[o["_att"] > 0]
imp = o[(o["_eat"] > o["_att"]) | (o["_eat"] < o["_att"] * 0.2)]
issues.append(("불가능해 보이는 식수(출근예정보다 많음 · 20% 미만)", len(imp),
               " · ".join(row_text(r) for _, r in imp.head(2).iterrows())))

m = ~open_["날씨"].isin(WEATHER_OK) & (open_["날씨"] != "")
issues.append(("날씨 표기 섞임(맑음 · 흐림 · 비 · 눈 아님, 휴무 제외)", m.sum(), examples(open_.loc[m, "날씨"])))
m = open_["날씨"] == ""
issues.append(("날씨 빈칸(휴무 제외)", m.sum(), " · ".join(f"`{d}`" for d in open_.loc[m, "날짜"].head(2))))

m = df["최고기온"].str.contains("℃|°C")
issues.append(("최고기온 단위 붙음(℃ · °C)", m.sum(), examples(df.loc[m, "최고기온"])))
m = open_["최고기온"].str.strip() == ""
issues.append(("최고기온 빈칸(휴무 제외)", m.sum(), " · ".join(f"`{d}`" for d in open_.loc[m, "날짜"].head(2))))

m = df["메인메뉴"].isin(MENU_ALIAS)
issues.append(("메뉴 이름 섞임", m.sum(), examples(df.loc[m, "메인메뉴"])))
m = df["행사"].isin(EVENT_ALIAS)
issues.append(("행사 이름 섞임", m.sum(), examples(df.loc[m, "행사"])))

m = df["출근예정"].str.strip() == ""
issues.append(("출근예정 빈칸", m.sum(), " · ".join(row_text(r) for _, r in df[m].head(2).iterrows())))

# 참고: 적힌 요일 ≠ 실제 요일
wd = df.dropna(subset=["_date"])
wrong_wd = wd[wd["요일"].map(WEEKDAY) != wd["_date"].map(lambda d: d.weekday())]

# --- 비고 ---
memo = df.loc[df["비고"] != "", "비고"].value_counts()

# --- 사람이 정할 줄 ---
decide = []
for _, r in imp.iterrows():
    why = "식수 > 출근예정" if r["_eat"] > r["_att"] else "식수 < 출근예정의 20%"
    decide.append((r["날짜"], r["출근예정"], r["식수"], r["비고"], why))
COLS = [c for c in df.columns if not c.startswith("_") and c != "날짜"]
same_pairs = []
for d, g in dup.groupby("_date"):
    if g["비고"].str.contains("재집계").any():
        continue
    if len(g[COLS].drop_duplicates()) == 1:
        same_pairs.append(str(d))  # 모든 열이 같음 — 하나만 남기면 되므로 사람이 정할 일 아님
        continue
    for _, r in g.iterrows():
        decide.append((r["날짜"], r["출근예정"], r["식수"], r["비고"], "같은 날 두 줄, 재집계 표시 없음"))
recount = dup.groupby("_date").filter(lambda g: g["비고"].str.contains("재집계").any())["_date"].nunique()

# --- 쓰기 ---
L = ["# 한빛식당 점심 기록 진단", "",
     f"원본 `{SRC}`(읽기만 함) · 만든 코드 `scripts/lunch_quality.py`", "",
     "## 1. 줄 수 · 열 · 날짜 범위", "",
     f"- 줄 수: {len(df)}줄(머리줄 제외)",
     f"- 열({len(df.columns) - 3}개): " + " · ".join(c for c in df.columns if not c.startswith("_")),
     f"- 날짜 범위: {dmin} – {dmax} (연도 없는 `M월 D일`은 10–12월 2025년, 1–9월 2026년으로 읽음)",
     f"- 날짜로 못 읽은 줄: {len(unparsed)}줄", "",
     "## 2. 엉망인 곳", "",
     "| 종류 | 줄 수 | 예시(원본 그대로) |", "|---|---:|---|"]
L += [f"| {k} | {n} | {e} |" for k, n, e in issues]
L += ["", f"참고: 적힌 요일이 날짜로 계산한 실제 요일과 **다른** 줄 {len(wrong_wd)}줄"
      + (" — " + " · ".join(f"`{r['날짜']}` `{r['요일']}`" for _, r in wrong_wd.head(5).iterrows()) if len(wrong_wd) else ""),
      "", "## 3. 비고 열", "", "| 비고 | 줄 수 |", "|---|---:|"]
L += [f"| {k} | {v} |" for k, v in memo.items()]
L += ["", "## 4. 사람이 정할 줄", "",
      "| 날짜 | 출근예정 | 식수 | 비고 | 까닭 |", "|---|---:|---:|---|---|"]
L += [f"| {a} | {b or '(빈칸)'} | {c or '(빈칸)'} | {d or ''} | {e} |" for a, b, c, d, e in decide]
L += ["", f"같은 날짜 두 줄 {len(dup)}줄({dup['_date'].nunique()}개 날짜): "
      f"`재집계` 표시가 있는 날 {recount}개, 날짜 말고 모든 열이 같은 날 {len(same_pairs)}개"
      + (f"({' · '.join(same_pairs)})" if same_pairs else "") + ". 둘 다 정제 R4로 처리되어 위 표에 넣지 않았다."]
L += ["", "`수기 집계` 줄은 정제 R6에서 '뺀다' 또는 '×10 보정' 중 하나를 사람이 정한다."]

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
