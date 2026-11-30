"""1일차 바이어 목록 진단(읽기 전용). 값을 고치거나 파일을 쓰지 않고 화면에만 출력한다.
실행: uv run python scripts/d1_quality_check.py   (저장소 맨 위 폴더에서)
"""
import re
from collections import Counter, defaultdict
from datetime import date, datetime

import openpyxl

SRC = "data/day1/d1_buyers_raw.xlsx"
REF = date(2026, 9, 30)  # 원본 readme 시트의 기준일
AMB = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
FMTS = [
    ("YYYY-MM-DD", re.compile(r"^\d{4}-\d{2}-\d{2}$"), "%Y-%m-%d"),
    ("YYYY.M.D", re.compile(r"^\d{4}\.\d{1,2}\.\d{1,2}$"), "%Y.%m.%d"),
    ("Mon D YYYY", re.compile(r"^[A-Z][a-z]{2} \d{1,2} \d{4}$"), "%b %d %Y"),
    ("NN/NN/YYYY", AMB, "%d/%m/%Y"),
]


def load(path, sheet):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)[sheet]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    return head, [dict(zip(head, r), _row=i) for i, r in enumerate(it, 2)]


head, rows = load(SRC, "buyers")
print("행", len(rows), "열", len(head), "고유 buyer_id", len({r["buyer_id"] for r in rows}))

print("\n[열별] 값 유형 / 결측(빈칸)")
for c in head:
    v = [r[c] for r in rows]
    print(f"  {c}: {dict(Counter(type(x).__name__ for x in v if x is not None))} / {sum(x is None for x in v)}")

print("\n[앞뒤 공백]", {c: n for c in head if (n := sum(isinstance(r[c], str) and r[c] != r[c].strip() for r in rows))})

print("\n[중복 buyer_id]")
by = defaultdict(list)
for r in rows:
    by[r["buyer_id"]].append(r)
for k, g in by.items():
    if len(g) > 1:
        diff = {c: [x[c] for x in g] for c in head if len({repr(x[c]) for x in g}) > 1}
        print(" ", k, "행", [x["_row"] for x in g], "다른 열", diff)
names = defaultdict(list)
for r in rows:
    names[re.sub(r"[^a-z0-9]", "", r["buyer_name"].lower())].append((r["buyer_id"], r["_row"], r["buyer_name"]))
print("  이름(소문자·영숫자만) 같은 묶음", [v for v in names.values() if len(v) > 1])

print("\n[숫자 열에 들어 있는 글자]")
for c in ("ar_balance", "max_dpd_days", "overdue_amount", "pay_score", "oecd_crc"):
    for r in rows:
        if isinstance(r[c], str) and not (c == "oecd_crc" and r[c] == "-"):
            print(f"  {c} 행{r['_row']} {r['buyer_id']} {r[c]!r} 통화={r['ar_currency']!r} ar={r['ar_balance']!r} dpd={r['max_dpd_days']!r} od={r['overdue_amount']!r}")
print("  oecd_crc '-'", Counter(r["country_code"] for r in rows if r["oecd_crc"] == "-"))

print("\n[날짜]")
cnt, parsed = Counter(), {}
for r in rows:
    for n, p, f in FMTS:
        if p.match(r["since_date"]):
            cnt[n] += 1
            parsed[r["_row"]] = datetime.strptime(r["since_date"], f).date()
            break
    else:
        print("  해석 불가", r["_row"], r["since_date"])
slash = [(r["_row"], r["buyer_id"], r["since_date"]) for r in rows if AMB.match(r["since_date"])]
first = [(int(s[2][:2]), int(s[2][3:5])) for s in slash]
print(" ", dict(cnt))
print("  NN/NN/YYYY: 앞>12", sum(a > 12 for a, b in first), "뒤>12", sum(b > 12 for a, b in first),
      "둘 다<=12", sum(a <= 12 and b <= 12 for a, b in first), "그중 앞=뒤", sum(a == b for a, b in first))
print("  둘 다<=12 목록", [s for s, (a, b) in zip(slash, first) if a <= 12 and b <= 12])
print("  범위(슬래시는 일/월로 가정)", min(parsed.values()), max(parsed.values()), "기준일 이후", sum(d > REF for d in parsed.values()))
print("  2026년", [(r["_row"], r["buyer_id"], r["since_date"]) for r in rows if parsed[r["_row"]].year == 2026])

print("\n[국가명]")
main = {k: Counter(r["country"] for r in rows if r["country_code"] == k).most_common(1)[0][0] for k in {r["country_code"] for r in rows}}
for r in rows:
    if r["country"] != main[r["country_code"]]:
        print(" ", r["_row"], r["buyer_id"], r["country"], "->코드", r["country_code"], main[r["country_code"]])
print("  코드별 권역", {k: sorted({r["region"] for r in rows if r["country_code"] == k}) for k in main})
print("  코드별 CRC", {k: sorted({str(r["oecd_crc"]) for r in rows if r["country_code"] == k}) for k in main})

print("\n[업종 빈칸]", [(r["_row"], r["buyer_id"], r["buyer_name"], r["segment"]) for r in rows if r["industry"] is None])
print("[고객 구분×유형]", Counter((r["segment"], r["buyer_type"], r["industry"] if r["segment"] == "public" else "") for r in rows))

print("\n[결제조건]")
pt = [r["payment_terms_raw"] for r in rows]
print("  원표기", len(set(pt)), "공백 정리+대문자", len({re.sub(r"\s+", " ", x.strip()).upper() for x in pt}))
print("  앞뒤 공백", sum(x != x.strip() for x in pt), "대문자만", sum(x.strip() == x.strip().upper() and re.search("[A-Z]", x) is not None for x in pt), "소문자만", sum(x == x.lower() for x in pt))
print("  일수 없는 TT", [(r["_row"], r["buyer_id"], r["payment_terms_raw"]) for r in rows if r["payment_terms_raw"].strip().upper() == "TT"])
_, mp = None, list(openpyxl.load_workbook("data/data_dictionary.xlsx", read_only=True)["payment_terms_map"].iter_rows(values_only=True))
for m in mp:
    print("    사전", m)

print("\n[통화]", Counter(r["ar_currency"] for r in rows))
for r in rows:
    if r["ar_currency"] in ("¥", "€"):
        print(" ", r["_row"], r["buyer_id"], r["ar_currency"], r["country_code"], r["ar_balance"], r["overdue_amount"])
print("  국가×통화", Counter((r["country_code"], r["ar_currency"]) for r in rows if r["country_code"] in ("JPN", "CHN")))

print("\n[빈칸 위치] ar_balance", [(r["_row"], r["buyer_id"], r["ar_currency"], r["max_dpd_days"], r["overdue_amount"]) for r in rows if r["ar_balance"] is None])


def num(x):
    return float(x) if isinstance(x, (int, float)) else None


print("\n[논리 점검: 숫자인 값끼리]")
for r in rows:
    a, o, d = num(r["ar_balance"]), num(r["overdue_amount"]), num(r["max_dpd_days"])
    if a is not None and o is not None and o > a:
        print("  미납>잔액", r["_row"], r["buyer_id"], a, o)
    if o is not None and d is not None and (o > 0) != (d > 0):
        print("  미납/연체일 불일치", r["_row"], r["buyer_id"], o, d)
print("  음수", [(c, r["_row"], r["buyer_id"], r[c]) for c in ("ar_balance", "overdue_amount", "max_dpd_days", "debt_to_equity_fy2025") for r in rows if num(r[c]) is not None and num(r[c]) < 0])
print("  float 금액", [(c, r["_row"], r["buyer_id"], r[c]) for c in ("ar_balance", "overdue_amount") for r in rows if isinstance(r[c], float)])
for c in ("ar_balance", "overdue_amount", "max_dpd_days", "pay_score", "revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"):
    v = sorted((num(r[c]), r["buyer_id"], r["ar_currency"]) for r in rows if num(r[c]) is not None)
    print(" ", c, "n", len(v), "최소", v[0], "중앙", v[len(v) // 2][0], "최대3", v[-3:])
big = [(r["_row"], r["buyer_id"], r["ar_currency"], r["ar_balance"]) for r in rows if (num(r["ar_balance"]) or 0) >= 1_000_000]
print("  잔액 100만 이상", big)
print("  연체 90일 이상", [(r["_row"], r["buyer_id"], r["max_dpd_days"], r["pay_score"]) for r in rows if (num(r["max_dpd_days"]) or 0) >= 90])

print("\n[재무]")
fin = ["revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"]
nr = [r for r in rows if "not received" in r["fin_summary_text"]]
print("  미수령", len(nr), "그중 다섯 열 모두 빈칸", sum(all(r[c] is None for c in fin) for r in nr))
for c in fin:
    print("  미수령 아닌데 빈칸", c, sum(r[c] is None for r in rows if r not in nr))
nd = [r for r in rows if "not disclosed" in r["fin_summary_text"]]
print("  일부 미공개 문구", len(nd), "그중 빈칸 있음", sum(any(r[c] is None for c in fin) for r in nd),
      "/ 문구 없는데 빈칸", [(r["_row"], r["buyer_id"], [c for c in fin if r[c] is None]) for r in rows if r not in nr and r not in nd and any(r[c] is None for c in fin)])
for r in rows:
    t = r["fin_summary_text"]
    m = re.search(r"USD ([\d.]+)M", t)
    if m and r["revenue_usd_fy2025"] and abs(float(m[1]) - r["revenue_usd_fy2025"] / 1e6) > 0.051:
        print("  매출 불일치", r["_row"], t, r["revenue_usd_fy2025"])
    m = re.search(r"margin (?:turned negative )?\(?(-?[\d.]+)%|\((-[\d.]+)% margin", t)
    if m and (r["op_margin_fy2025"] is None or abs(float(m[1] or m[2]) - r["op_margin_fy2025"] * 100) > 0.051):
        print("  이익률 불일치", r["_row"], t, r["op_margin_fy2025"])
    if ("negative. " in t or "equity is negative" in t) and not (r["debt_to_equity_fy2025"] is not None and r["debt_to_equity_fy2025"] < 0):
        print("  자본잠식 불일치", r["_row"], t, r["debt_to_equity_fy2025"])
print("  변동 0%", sum(" 0% YoY" in r["fin_summary_text"] for r in rows))

print("\n[부보 Y × 선수금·L/C 추정 표기]", Counter(r["payment_terms_raw"].strip() for r in rows if r["ksure_insured"] == "Y" and re.search(r"advance$|before shipment|L/?C|신용장", r["payment_terms_raw"], re.I)))
print("\n[인보이스 파일 대조용 머리글]")
ih, inv = load("data/day1/d1_invoices.xlsx", openpyxl.load_workbook("data/day1/d1_invoices.xlsx", read_only=True).sheetnames[0])
print(" ", ih, len(inv), inv[0])

print("\n[인보이스 대조] 잔액=미결 amount_ccy 합, 연체일=기준일-결제기일 최대, 미납=기일 지난 미결 합")
print("  status", Counter(r["status"] for r in inv), "/ 정산일 빈칸", sum(r["settled_date"] is None for r in inv))
g = defaultdict(list)
for r in inv:
    g[r["buyer_id"]].append(r)
d = lambda x: x.date() if isinstance(x, datetime) else x
CUR = {"usd": "USD", "US$": "USD", "¥": "JPY?", "€": "EUR"}
hit = Counter()
show = {"B007", "B008", "B037", "B058", "B066", "B048", "B147", "B068", "B040", "B091", "B135", "B087", "B073", "B104", "B028"}
for r in rows:
    op = [i for i in g[r["buyer_id"]] if i["settled_date"] is None or d(i["settled_date"]) > REF]
    op = [i for i in op if d(i["invoice_date"]) <= REF]
    bal = round(sum(i["amount_ccy"] for i in op), 2)
    late = [i for i in op if d(i["due_date"]) < REF]
    od = round(sum(i["amount_ccy"] for i in late), 2)
    dpd = max([(REF - d(i["due_date"])).days for i in late], default=0)
    for c, v in (("ar_balance", bal), ("overdue_amount", od), ("max_dpd_days", dpd)):
        x = num(r[c])
        hit[c, "글자·빈칸" if x is None else ("일치" if abs(x - v) < 0.01 else "불일치")] += 1
        if x is not None and abs(x - v) >= 0.01:
            print("  불일치", r["_row"], r["buyer_id"], c, "원본", x, "인보이스", v, r["ar_currency"])
    if r["buyer_id"] in show or isinstance(r["ar_balance"], str) or isinstance(r["overdue_amount"], str):
        print("  참고", r["_row"], r["buyer_id"], "원본", r["ar_balance"], r["overdue_amount"], r["max_dpd_days"], "| 인보이스", bal, od, dpd, {i["currency"] for i in op}, sorted((i["amount_ccy"] for i in op))[-3:])
    cs = {i["currency"] for i in g[r["buyer_id"]]}
    if cs and cs != {CUR.get(r["ar_currency"], r["ar_currency"])}:
        print("  통화 다름", r["_row"], r["buyer_id"], r["ar_currency"], cs)
    first = min((d(i["invoice_date"]) for i in g[r["buyer_id"]]), default=None)
    s = parsed[r["_row"]]
    if first and first < s:
        print("  첫 인보이스가 거래 시작일보다 빠름", r["_row"], r["buyer_id"], r["since_date"], "첫 인보이스", first)
    m = AMB.match(r["since_date"])
    if first and m and int(m[1]) <= 12 and first < date(int(m[3]), int(m[1]), int(m[2])):
        print("  월/일로 읽으면 첫 인보이스보다 늦음", r["buyer_id"], r["since_date"], first)
print(" ", dict(hit), "/ 인보이스 없는 바이어", [r["buyer_id"] for r in rows if not g[r["buyer_id"]]])
print("  TT만 적힌 바이어의 결제방식", {r["buyer_id"]: {i["payment_method"] for i in g[r["buyer_id"]]} for r in rows if r["payment_terms_raw"].strip().upper() == "TT"})
keys = {m[1] for m in mp[3:]}
print("  사전 표기에 없는 결제조건", [(r["_row"], r["buyer_id"], r["payment_terms_raw"], {i["payment_method"] for i in g[r["buyer_id"]]}) for r in rows if re.sub(r"\s+", " ", r["payment_terms_raw"].strip()).upper() not in keys])

print("\n[불일치 원인 후보] 대손 처리(written_off) 제외, 선수금 비율 차감을 차례로 적용한 잔액")
res = Counter()
for r in rows:
    x = num(r["ar_balance"])
    if x is None:
        continue
    op = [i for i in g[r["buyer_id"]] if i["status"] not in ("paid",)]
    a = sum(i["amount_ccy"] for i in op)
    b = sum(i["amount_ccy"] for i in op if i["status"] != "written_off")
    c = sum(i["amount_ccy"] * (1 - (i["advance_pct"] or 0)) for i in op if i["status"] != "written_off")
    k = "그대로 일치" if abs(x - a) < 1 else "대손 제외하면 일치" if abs(x - b) < 1 else "선수금까지 빼면 일치" if abs(x - c) < 1 else "설명 안 됨"
    res[k] += 1
    if k == "설명 안 됨":
        print(" ", r["_row"], r["buyer_id"], "원본", x, "인보이스", a, round(b, 2), round(c, 2), "차이", round(b - x, 2), [(i["invoice_id"], i["status"], i["amount_ccy"], i["advance_pct"], i["dispute_flag"], i["payment_method"]) for i in op])
print(" ", dict(res))
print("  TT 바이어 2026년 인보이스", {k: Counter(i["payment_method"] for i in g[k] if d(i["invoice_date"]).year == 2026) for k in ("B010", "B036", "B038", "B060")})

print("\n[중복 뺀 150곳 기준 결측]")
seen, uniq = set(), []
for r in rows:
    if r["buyer_id"] not in seen:
        seen.add(r["buyer_id"])
        uniq.append(r)
print(" ", len(uniq), {c: n for c in head if (n := sum(r[c] is None for r in uniq))})
print("  비표준 통화(150곳)", sum(r["ar_currency"] not in ("USD", "EUR", "JPY", "CNY") for r in uniq))
print("  보이지 않는 글자·줄바꿈·전각", [(c, r["_row"]) for r in rows for c in head if isinstance(r[c], str) and re.search(r"[ ​﻿　\n\t]|[！-～]", r[c])])
print("  O/A·OA 90일로 보이는 표기", sorted({p for p in pt if re.sub(r"[^a-z0-9]", "", p.lower()).replace("days", "") in ("oa90", "openacct90d")}))
print("  B135", [r for r in rows if r["buyer_id"] == "B135"][0])
print("  미수령 문구 있는 행 예", [(r["_row"], r["buyer_id"]) for r in nr][:5], "미공개로 유동비율 빈칸 예", [(r["_row"], r["buyer_id"]) for r in nd if r["current_ratio_fy2025"] is None][:3],
      "0% 예", [(r["_row"], r["buyer_id"], r["fin_summary_text"][:25]) for r in rows if " 0% YoY" in r["fin_summary_text"]])
print("  부채비율 10 이상", [(r["_row"], r["buyer_id"], r["debt_to_equity_fy2025"]) for r in rows if (r["debt_to_equity_fy2025"] or 0) >= 10], "영업이익률 -20% 미만", [(r["_row"], r["buyer_id"], r["op_margin_fy2025"]) for r in rows if (r["op_margin_fy2025"] or 0) < -0.2])
print("  잔액 빈칸 아닌 pay_score 빈칸 예", [(r["_row"], r["buyer_id"]) for r in rows if r["pay_score"] is None][:3], "연체>0인데 pay_score 빈칸", sum(r["pay_score"] is None and (num(r["max_dpd_days"]) or 0) > 0 for r in rows))
print("  op_margin 빈칸 예", [(r["_row"], r["buyer_id"]) for r in nd if r["op_margin_fy2025"] is None][:3], "dso", [(r["_row"], r["buyer_id"]) for r in nd if r["dso_fy2025"] is None][:3], "d/e", [(r["_row"], r["buyer_id"]) for r in nd if r["debt_to_equity_fy2025"] is None][:3])
