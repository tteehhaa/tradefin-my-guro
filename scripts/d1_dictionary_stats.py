"""변수 정의서에 쓴 수치(읽기 전용). 중복 buyer_id는 첫 행만 남긴 150곳 값도 함께 센다.
실행: uv run python scripts/d1_dictionary_stats.py
"""
from collections import Counter

import openpyxl

ws = openpyxl.load_workbook("data/day1/d1_buyers_raw.xlsx", read_only=True)["buyers"]
it = ws.iter_rows(values_only=True)
head = next(it)
rows = [dict(zip(head, r)) for r in it]
seen, uniq = set(), []
for r in rows:
    if r["buyer_id"] not in seen:
        seen.add(r["buyer_id"])
        uniq.append(r)
for c in head:
    v = [r[c] for r in rows]
    n = [x for x in v if isinstance(x, (int, float))]
    t = [x for x in v if isinstance(x, str)]
    line = f"{c}: 빈칸 {v.count(None)}(150곳 {sum(r[c] is None for r in uniq)}) 숫자 {len(n)} 글자 {len(t)}"
    if n:
        line += f" 범위 {min(n)}~{max(n)} 음수 {sum(x < 0 for x in n)}"
    if t and len(set(t)) <= 10:
        line += f" 값 {dict(Counter(t))}"
    print(line)
for c in ("ar_balance", "overdue_amount"):
    for k in ("USD", "EUR", "JPY", "CNY"):
        m = {"usd": "USD", "US$": "USD", "¥": "JPY", "€": "EUR"}
        n = [r[c] for r in rows if m.get(r["ar_currency"], r["ar_currency"]) == k and isinstance(r[c], (int, float))]
        print(" ", c, k, "n", len(n), min(n), "~", max(n), "상위", sorted(n)[-3:])
fin = [c for c in head if c.endswith("fy2025")]
nr = [r for r in rows if "not received" in r["fin_summary_text"]]
for c in fin:
    b = [r for r in rows if r[c] is None]
    print(" ", c, "미수령", sum(r in nr for r in b), "미공개", sum(r not in nr for r in b))
print("  pay_score 빈칸 중 L/C·선수금 여부 확인용", Counter(r["payment_terms_raw"].strip().upper() for r in rows if r["pay_score"] is None).most_common(12))
print("  유동비율<1", sum((r["current_ratio_fy2025"] or 9) < 1 for r in rows), "영업이익률<0", sum((r["op_margin_fy2025"] or 0) < 0 for r in rows))
