"""3일차 실습 C — 한빛식당 밥 예보 페이지.

실행: uv run python scripts/lunch_page.py
입력: workbench/day3/outputs/lunch_clean.csv · labs/day3/lab-c/nutritionist_memo.md (읽기만 함)
출력: workbench/day3/outputs/hanbit_lunch.html (손으로 고치지 않는다. 같은 입력이면 같은 페이지)

지금 있는 구역: 머리 · 구역 1 '영양사님 감 검증'
"""

import html
import json
import re
from pathlib import Path

import pandas as pd

CLEAN = Path("workbench/day3/outputs/lunch_clean.csv")
MEMO = Path("labs/day3/lab-c/nutritionist_memo.md")
OUT = Path("workbench/day3/outputs/hanbit_lunch.html")

GAP = 2.0  # 100명당 2명 이상 차이 = '차이 있음' (사람이 정한 선)
ACCENT = "#1c6fd1"
WARN = "#d6452b"
GRAY = "#8a9099"

df = pd.read_csv(CLEAN, encoding="utf-8-sig", keep_default_na=False)
df["per100"] = df["식수"] / df["출근예정"] * 100
df["temp"] = pd.to_numeric(df["최고기온"], errors="coerce")
normal = df[(df["행사"] == "") & (df["월급날"] == 0)]  # 행사 없고 월급날 아닌 날


def memo_beliefs() -> dict[int, str]:
    text = MEMO.read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^(\d)\. \*\*(.+?)\*\*\s*(.*)$", text, flags=re.M):
        out[int(m[1])] = (m[2] + " " + m[3]).strip()
    return out


def group(rows: pd.DataFrame, label: str) -> dict:
    return {"label": label, "value": round(float(rows["per100"].mean()), 1),
            "_raw": float(rows["per100"].mean()), "days": int(len(rows))}


def verdict(d: float) -> str:
    """d = 믿음 방향으로 잰 차이(믿음대로면 +)."""
    if d >= GAP:
        return "맞음"
    if d <= -GAP:
        return "틀림"
    return "반만"


beliefs = memo_beliefs()
cards = []

# 믿음 1 비 vs 맑음 — 비 오면 더 온다
a, b = group(normal[normal["날씨"] == "비"], "비 오는 날"), group(normal[normal["날씨"] == "맑음"], "맑은 날")
cards.append({"no": 1, "groups": [a, b], "diff": a["_raw"] - b["_raw"], "verdict": verdict(a["_raw"] - b["_raw"])})

# 믿음 2 금 vs 월–목 — 금요일은 덜 온다
a, b = group(normal[normal["요일"] == "금"], "금요일"), group(normal[normal["요일"].isin(["월", "화", "수", "목"])], "월–목")
cards.append({"no": 2, "groups": [a, b], "diff": a["_raw"] - b["_raw"], "verdict": verdict(b["_raw"] - a["_raw"])})

# 믿음 3 메뉴별(높은 순) — 돈가스가 1등
menu = normal.groupby("메인메뉴")["per100"].agg(["mean", "size"]).sort_values("mean", ascending=False)
menu_groups = [{"label": k, "value": round(float(r["mean"]), 1), "_raw": float(r["mean"]), "days": int(r["size"])}
               for k, r in menu.iterrows()]
don = float(menu.loc["돈가스", "mean"])
best_other = float(menu.drop("돈가스")["mean"].max())
lead = don - best_other  # + 면 돈가스가 1등, 2등과의 차이
cards.append({"no": 3, "groups": menu_groups, "diff": lead, "verdict": verdict(lead), "highlight": "돈가스"})

# 믿음 4 31도 이상 vs 25–31도 미만 — 더우면 덜 온다
hot = normal[normal["temp"] >= 31]
warm = normal[(normal["temp"] >= 25) & (normal["temp"] < 31)]
a, b = group(hot, "31도 이상"), group(warm, "25–31도")
cards.append({"no": 4, "groups": [a, b], "diff": a["_raw"] - b["_raw"], "verdict": verdict(b["_raw"] - a["_raw"]),
              "note": f"31도 이상인 날 {len(hot)}일 · 25–31도는 25도 이상 31도 미만"})

# 믿음 5 월 vs 화–목 — 월요일은 덜 온다
a, b = group(normal[normal["요일"] == "월"], "월요일"), group(normal[normal["요일"].isin(["화", "수", "목"])], "화–목")
cards.append({"no": 5, "groups": [a, b], "diff": a["_raw"] - b["_raw"], "verdict": verdict(b["_raw"] - a["_raw"])})

# 메모에 없던 규칙 — 월급날(월급날인 날 모두) vs 보통 날
a, b = group(df[df["월급날"] == 1], "월급날"), group(normal, "보통 날")
pay_diff = a["_raw"] - b["_raw"]
cards.append({"no": 0, "groups": [a, b], "diff": pay_diff,
              "verdict": "메모에 없음", "text": "월급날에는 다르게 올까?"})

for c in cards:
    if c["no"]:
        c["text"] = beliefs.get(c["no"], "확인 필요")
    for g in c["groups"]:
        g.pop("_raw")
    c["diff"] = round(c["diff"], 1)


def sentence(c: dict) -> str:
    g = c["groups"]
    if c["no"] == 3:
        second = g[1] if g[0]["label"] == "돈가스" else g[0]
        rank = [x["label"] for x in g].index("돈가스") + 1
        don_v = next(x["value"] for x in g if x["label"] == "돈가스")
        gap = abs(don_v - second["value"])
        return f"돈가스 {don_v}명, {len(g)}개 메뉴 중 {rank}등. " \
               f"{'2등' if rank == 1 else '1등'}은 {second['label']} {second['value']}명, 차이 {gap:.1f}명."
    x, y = g
    gap = abs(x["value"] - y["value"])
    more = "많음" if x["value"] > y["value"] else "적음"
    return f"{x['label']} {x['value']}명 · {y['label']} {y['value']}명. {x['label']} 쪽이 {gap:.1f}명 {more}."


for c in cards:
    c["sentence"] = sentence(c)

period = f"{df['날짜'].min()} – {df['날짜'].max()}"
data = {"period": period, "days": int(len(df)), "normal_days": int(len(normal)), "cards": cards,
        "colors": {"accent": ACCENT, "warn": WARN, "gray": GRAY}}

BADGE = {"맞음": "ok", "반만": "half", "틀림": "no", "메모에 없음": "new"}


def card_html(c: dict, i: int) -> str:
    head = f"믿음 {c['no']}" if c["no"] else "메모에 없던 규칙"
    note = f'<p class="note">{html.escape(c["note"])}</p>' if c.get("note") else ""
    h = 40 + 26 * len(c["groups"])
    return f"""
    <article class="card">
      <div class="card-top"><span class="num">{head}</span><span class="badge {BADGE[c['verdict']]}">{c['verdict']}</span></div>
      <p class="belief">{html.escape(c['text'])}</p>
      <p class="nums">{html.escape(c['sentence'])}</p>
      <div class="chart" style="height:{h}px"><canvas id="c{i}"></canvas></div>
      {note}
    </article>"""


section1 = f"""
  <section id="belief">
    <h2>영양사님 감 검증</h2>
    <p class="lead">출근 인원이 다른 날도 견줄 수 있게 <b>출근 100명당 식수</b>로 비교했습니다.
    행사가 없고 월급날이 아닌 날 {len(normal)}일만 썼습니다. 100명당 2명 이상 차이 나면 '차이 있음'으로 봅니다.</p>
    <div class="cards">{''.join(card_html(c, i) for i, c in enumerate(cards))}</div>
  </section>"""

header = f"""
  <header>
    <h1>한빛식당 밥 예보</h1>
    <p>(가상) 한빛정밀(주) 본사 구내식당 · 기록 기간 {period} · 만든 사람 총무팀 최 대리(가상)</p>
  </header>"""

page = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한빛식당 밥 예보</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  :root {{ --bg:#f5f6f8; --card:#ffffff; --ink:#1d2129; --sub:#5b6270; --line:#e3e6ea;
          --accent:{ACCENT}; --warn:{WARN}; --gray:{GRAY}; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font-family:'Noto Sans KR',sans-serif;
         font-size:16px; line-height:1.6; word-break:keep-all; overflow-wrap:break-word; }}
  main {{ max-width:1080px; margin:0 auto; padding:24px 16px 48px; }}
  header h1 {{ margin:0 0 4px; font-size:28px; }}
  header p {{ margin:0; color:var(--sub); font-size:15px; }}
  section {{ margin-top:32px; }}
  h2 {{ font-size:21px; margin:0 0 6px; }}
  .lead {{ margin:0 0 16px; color:var(--sub); font-size:15px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:14px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; min-width:0; }}
  .card-top {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }}
  .num {{ font-size:14px; color:var(--sub); font-weight:500; }}
  .badge {{ font-size:14px; font-weight:700; padding:2px 10px; border-radius:999px; color:#fff; }}
  .badge.ok {{ background:var(--accent); }}
  .badge.half {{ background:var(--gray); }}
  .badge.no {{ background:var(--warn); }}
  .badge.new {{ background:#fff; color:var(--ink); border:1px solid var(--ink); }}
  .belief {{ margin:0 0 8px; font-weight:500; }}
  .nums {{ margin:0 0 8px; font-size:15px; color:var(--sub); }}
  .note {{ margin:6px 0 0; font-size:14px; color:var(--sub); }}
  .chart {{ position:relative; width:100%; }}
  @media (max-width:420px) {{ .cards {{ grid-template-columns:1fr; }} header h1 {{ font-size:24px; }} }}
</style>
</head>
<body>
<main>{header}{section1}
</main>
<script id="data" type="application/json">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
Chart.defaults.font.family = "'Noto Sans KR', sans-serif";
Chart.defaults.font.size = 14;
D.cards.forEach((c, i) => {{
  const color = l => c.highlight ? (l === c.highlight ? D.colors.accent : '#c9cdd3')
                                 : (c.groups[0].label === l ? D.colors.accent : '#c9cdd3');
  new Chart(document.getElementById('c' + i), {{
    type: 'bar',
    data: {{ labels: c.groups.map(g => g.label),
            datasets: [{{ data: c.groups.map(g => g.value), backgroundColor: c.groups.map(g => color(g.label)),
                         borderRadius: 4, barThickness: 16 }}] }},
    options: {{ indexAxis: 'y', responsive: true, maintainAspectRatio: false, animation: false,
               plugins: {{ legend: {{ display: false }},
                          tooltip: {{ callbacks: {{ label: t => `100명당 ${{t.raw}}명 · ${{c.groups[t.dataIndex].days}}일` }} }} }},
               scales: {{ x: {{ beginAtZero: false, suggestedMin: Math.floor(Math.min(...c.groups.map(g => g.value)) - 5),
                               ticks: {{ font: {{ size: 14 }} }} }},
                         y: {{ ticks: {{ font: {{ size: 14 }} }} }} }} }}
  }});
}});
</script>
</body>
</html>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding="utf-8")

for c in cards:
    head = f"믿음 {c['no']}" if c["no"] else "월급날"
    print(f"{head}: {c['sentence']} → {c['verdict']}")
print(f"페이지: {OUT}")
