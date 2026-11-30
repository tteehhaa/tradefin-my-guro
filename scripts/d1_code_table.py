"""결제조건 원래 표기 → 표준 코드 매핑표. 원본은 읽기만 한다.
실행: uv run python scripts/d1_code_table.py   (저장소 맨 위 폴더에서)
표기 전체가 규칙에 맞을 때만 코드를 준다. 맞는 규칙이 없으면 '검토 필요'.
"""
import csv
import re
from collections import Counter

import openpyxl

SRC = "data/day1/d1_buyers_raw.xlsx"
OUT = "workbench/day1/outputs/d1_code_table.csv"
REVIEW = "검토 필요"
# (정리한 표기 전체와 비교할 패턴, 코드, 근거, 확신)
RULES = [
    (r"TT", REVIEW, "'TT'만 있음. 선적 전·후와 일수를 알 수 없음", "낮음"),
    (r"10% T/T ADVANCE \+ 90% O/A 90 DAYS", REVIEW, "'10% T/T advance'와 '90% O/A 90 days'가 함께 있음. 선수 10%·잔금 90%로 30/70이 아님", "낮음"),
    (r"T/T IN ADVANCE", "TT_ADV", "'in advance' = 선지급", "높음"),
    (r"100% T/T BEFORE SHIPMENT", "TT_ADV", "'100%'와 'before shipment' = 선적 전 전액 송금", "높음"),
    (r"T/T 30[/:]70", "TT_SPLIT_30_70", "'30/70' 또는 '30:70' = 선수 30%·잔금 70%", "높음"),
    (r"30% T/T ADVANCE, 70% WITHIN 30 DAYS AFTER B/L", "TT_SPLIT_30_70", "'30% advance'와 '70% … after B/L' = 선수 30%·선적 후 잔금 70%", "높음"),
    (r"(IRREVOCABLE |CONFIRMED )?L/?C AT SIGHT", "LC_SIGHT", "'L/C(LC)'와 'at sight' = 일람불 신용장", "높음"),
    (r"신용장 일람불", "LC_SIGHT", "'신용장'과 '일람불' = L/C at sight", "높음"),
    (r"USANCE L/C \d+ DAYS", "LC_USANCE", "'Usance'와 'L/C' = 기한부 신용장", "높음"),
    (r"L/C \d+ DAYS", "LC_USANCE", "'L/C'와 'days'(일수) = 기한부 신용장", "높음"),
    (r"D/P|D/P AT SIGHT|DP SIGHT", "DP", "'D/P(DP)' = 지급인도조건", "높음"),
    (r"D/?A ?\d+( DAYS)?( AFTER B/L)?", "DA", "'D/A(DA)' = 인수인도조건", "높음"),
    (r"DOCUMENTS AGAINST ACCEPTANCE \d+ DAYS", "DA", "'Documents against acceptance' = D/A", "높음"),
    (r"O/?A ?\d+( DAYS)?|\d+ DAYS O/A", "OA", "'O/A(OA)' = 외상거래(Open Account)", "높음"),
    (r"OPEN ACCOUNT \d+ DAYS|\d+ DAYS OPEN ACCOUNT", "OA", "'Open account' = 외상거래", "높음"),
    (r"OPEN ACCT \d+D", "OA", "'open acct' = Open Account의 줄임", "높음"),
    (r"T/T \d+ DAYS AFTER B/L", "OA", "'after B/L'과 일수 = 선적 후 송금", "높음"),
    (r"NET \d+ DAYS AFTER RECEIPT OF INVOICE", "OA", "'Net'과 'after receipt of invoice' = 송장 수령 후 지급", "높음"),
    (r"T/T \d+DAYS", "OA", "'T/T'와 'days'(일수) = 후불 송금으로 봄. 기산일이 없음", "낮음"),
    (r"NET \d+", "OA", "'Net'과 일수 = 기한부 후불로 봄. 기산일이 없음", "낮음"),
]


def classify(raw):
    key = re.sub(r"\s+", " ", raw.strip()).upper()
    for pat, code, why, conf in RULES:
        if re.fullmatch(pat, key):
            return code, why, conf
    return REVIEW, "맞는 규칙 없음", "낮음"


ws = openpyxl.load_workbook(SRC, read_only=True)["buyers"]
it = ws.iter_rows(values_only=True)
col = next(it).index("payment_terms_raw")
cnt = Counter(r[col] for r in it)
order = ["TT_ADV", "TT_SPLIT_30_70", "LC_SIGHT", "LC_USANCE", "DP", "DA", "OA", REVIEW]
table = sorted(((raw, *classify(raw)) for raw in cnt), key=lambda t: (order.index(t[1]), t[0].strip().upper(), t[0]))
with open(OUT, "x", encoding="utf-8-sig", newline="") as f:  # 같은 파일이 있으면 덮어쓰지 않고 멈춘다
    w = csv.writer(f)
    w.writerow(["원래 표기", "표준 코드", "판단 근거", "확신"])
    w.writerows(table)
print("표기", len(table), "행", sum(cnt.values()))
for c in order:
    print(c, "표기", sum(t[1] == c for t in table), "행", sum(cnt[t[0]] for t in table if t[1] == c), "낮음", sum(t[1] == c and t[3] == "낮음" for t in table))
for t in table:
    print([t[0]], cnt[t[0]], *t[1:], sep=" | ")
