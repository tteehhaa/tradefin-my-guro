"""Halden(가상) 연차보고서 위험 신호: 인용 대조 + 계산 + MD·HTML 생성.

실행: uv run python scripts/signals_halden.py
원본(data/)은 읽기만 한다. 인용이 원문과 한 글자라도 다르면 멈춘다.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/day1/reports/halden_fictional_annual_report.md"
OUT = ROOT / "workbench/day1/outputs"
TEMPLATE = ROOT / "scripts/signals_halden_template.html"
text = SRC.read_text(encoding="utf-8")

TYPES = ["계속기업 불확실성", "유동성 부족", "차입 약정 위반", "차입 만기",
         "매출 감소·영업손실", "자본잠식", "결제조건 변경", "구조조정"]
NOT_FOUND = {
    "자본잠식": "순자산 £21.1m, 자본금 £2.0m. 순자산이 자본금보다 크다 [H7].",
    "구조조정": "사업·인력·채무 구조조정 문구가 없다. [H1]의 비용 조치는 내용이 적혀 있지 않아 구조조정으로 보지 않았다.",
}

# (유형, 신호, 원문 인용, 위치, 심각도, 판단 근거)
SIGNALS = [
 (0, "감사인이 계속기업 중요한 불확실성을 기재", "indicate that a material uncertainty exists that may cast significant doubt on the Company's ability to continue as a going concern.", "[H5] p. 14", "상", "한도 갱신 미합의와 EBITDA 약정이 근거다. 감사의견은 변형되지 않았다."),
 (0, "자금 전망이 세 가지 가정에 의존", "The forecasts assume that the revolving credit facility, which expires on 31 March 2027, is renewed on similar terms, that the Company meets the minimum EBITDA covenant at 31 December 2026 and that current supplier payment terms are maintained.", "[H8] 주석 2, p. 21", "상", "세 번째 가정(공급사 결제조건 유지)은 주석 16의 한도 축소로 흔들릴 수 있다."),
 (1, "기본 시나리오에서도 최저 여유 한도 £0.9m", "In the base case the Company operates within its facilities, with minimum headroom of £0.9 million in November 2026.", "[H8] 주석 2, p. 21", "상", "축소된 한도 £11.0m의 8.2%다."),
 (1, "공급망금융 한도 £10.0m에서 £3.0m으로 축소", "the bank reduced the programme limit from £10.0 million to £3.0 million with effect from 1 August 2026.", "[H8] 주석 16, p. 31", "상", "6월 말 이용 잔액 £7.6m이 새 한도를 £4.6m 넘는다. 경영진 검토 [H3]와 주요 위험 [H4]에는 이 축소가 없다."),
 (1, "영업현금흐름이 운전자본 조치에 의존", "Net cash generated from operating activities was £1.9 million (2025: £4.6 million), of which working capital initiatives contributed £4.4 million.", "[H3] p. 5", "중", "조치분을 빼면 -£2.5m이다."),
 (1, "현금 감소", "Cash and cash equivalents | 1,140 | 2,860", "[H7] p. 19", "중", "전년보다 60.1% 줄었다. 단위 £'000."),
 (1, "매출채권 증가, 회수기간 79일", "Trade receivables increased to £18.7 million (2025: £14.9 million), mainly reflecting the move of our largest customer to 90-day payment terms from January 2026 and the timing of shipments in June. Debtor days were 79 (2025: 59).", "[H3] p. 5", "중", "매출은 7.0% 줄었는데 매출채권은 25.2% 늘었다."),
 (1, "60일 초과 연체 채권 증가", "Trade receivables more than 60 days past due were £2.6 million (2025: £0.9 million).", "[H8] 주석 13, p. 28", "중", "전년의 2.9배다. 대손충당금은 £0.3m에서 £0.4m으로 늘었다."),
 (2, "2026년 3월 차입 약정 위반(면제받음)", "The Company did not meet the leverage covenant (net debt to EBITDA of not more than 3.0 times) at the 31 March 2026 test date.", "[H8] 주석 15, p. 30", "중", "3월·6월 점검분은 면제받았다. 위반 이력이 있고 면제 조건이 붙었다."),
 (2, "2026년 12월 최소 EBITDA 약정, 추가 위반 가능성", "In a reasonably possible downside scenario, in which revenue is 5% below the base case, the Company would not meet the minimum EBITDA covenant at 31 December 2026 and would require a further waiver from the bank.", "[H8] 주석 2, p. 21", "상", "기준 £2.5m, FY2026 실적 £1.1m. 점검 기간은 달력 2026년으로 실적 기간과 6개월만 겹친다."),
 (2, "면제 조건으로 한도 축소", "(i) the facility limit was reduced from £15.0 million to £11.0 million; (ii) the margin increased from 2.25% to 3.75% over SONIA;", "[H8] 주석 15, p. 30", "중", "한도 £4.0m 감소, 가산금리 1.50%p 상승."),
 (3, "은행 한도 2027-03-31 만기, 갱신 조건 미합의", "The facility expires on 31 March 2027. Discussions on a renewal have commenced, but no terms had been agreed at the date of approval of these financial statements.", "[H8] 주석 15, p. 30", "상", "은행 차입 £8.4m 전액이 유동부채다."),
 (3, "전 자산이 은행 담보", "is secured by a fixed and floating charge over all of the Company's assets.", "[H8] 주석 15, p. 30", "중", "부도 시 무담보 채권 회수에 불리하다. 당사 담보·소유권 유보 여부는 확인 필요."),
 (4, "매출 7.0% 감소, 영업손실 전환", "As a result, we reported an operating loss of £0.9 million (2025: operating profit of £3.5 million).", "[H1] p. 3", "상", "매출 £86.4m(전년 £93.0m), EBITDA £1.1m(전년 £5.5m)."),
 (4, "매출총이익률 하락", "Gross margin was 20.4% (2025: 23.0%), reflecting price competition and the higher cost of US dollar-denominated purchases.", "[H1] p. 3", "중", "2.6%p 하락. 원인은 가격 경쟁과 달러 매입원가다."),
 (4, "최대 고객 의존도 상승", "Our largest customer accounted for 31% of revenue (2025: 24%) and our three largest customers for 52% (2025: 44%).", "[H4] p. 7", "중", "최대 고객을 뺀 매출은 약 16% 감소로 추산된다."),
 (6, "공급사 결제조건 60일에서 90일로 연장, L/C를 O/A로 전환", "extending standard payment terms from 60 to 90 days from the bill of lading date and replacing documentary letters of credit with open account terms for suppliers representing approximately 35% of our purchases.", "[H3] p. 5", "상", "한국 공급사도 대상이다. 매입채무 회전일수는 62일에서 88일로 늘었다."),
 (6, "공급사의 연장 동의가 조기지급을 전제로 함", "Certain suppliers agreed to extended payment terms on the basis that early payment would be available under the programme.", "[H8] 주석 16, p. 31", "상", "한도 축소로 전제가 약해졌다. 공급사가 조건을 되돌리면 자금 부담이 커진다."),
 (6, "공급사 신용 변화가 유동성에 영향", "Changes to the payment terms or to the availability of credit offered by our suppliers could affect our liquidity.", "[H4] p. 7", "하", "회사가 적은 일반적 위험 문구다."),
]
# (요소, 원문 인용, 위치, 한계)
REASSURE = [
 ("모회사 유상증자 £4.0m 납입 완료", "On 5 September 2026, Altmoor Holdings Ltd, the Company's parent company, subscribed £4.0 million in cash for 4,000,000 new ordinary shares of £1 each. The proceeds were received on that date and will be used for working capital.", "[H8] 주석 24, p. 34", "자금 전망에 이미 고려됐다. 추가 지원 약속은 명시되지 않음."),
 ("순자산 플러스, 자본잠식 아님", "Net assets | 21,110 | 22,880", "[H7] p. 19", "단위 £'000. 당기순손실만큼 £1.8m 줄었다."),
 ("감사의견은 변형되지 않음", "Our opinion is not modified in respect of this matter.", "[H5] p. 14", "재무제표 표시에 대한 의견이다. 지급능력을 보증하지 않는다."),
 ("3월·6월 약정 위반 면제", "On 12 May 2026 the bank waived the breach in respect of the 31 March and 30 June 2026 test dates.", "[H8] 주석 15, p. 30", "12월 최소 EBITDA 약정으로 대체됐다."),
 ("매출채권 91% 신용보험 가입", "91% of gross trade receivables (2025: 89%) were covered by trade credit insurance with Arcbridge Credit Insurance Ltd.", "[H8] 주석 13, p. 28", "Halden이 고객에게 받을 돈에 대한 보험이다. 당사 채권을 보장하지 않는다."),
 ("보험금 청구 없음, 손상차손 £0.1m", "No claims were made under the policy during the year, and impairment losses recognised on trade receivables were £0.1 million (2025: £0.1 million).", "[H8] 주석 13, p. 28", "60일 초과 연체는 £2.6m으로 늘었다."),
 ("영업현금흐름 플러스", "Net cash generated from operating activities was £1.9 million", "[H3] p. 5", "운전자본 조치분 £4.4m이 포함됐다."),
 ("이사회는 갱신을 예상", "The directors nevertheless have a reasonable expectation that the facility will be renewed", "[H8] 주석 2, p. 21", "경영진 판단이다. 은행 확약은 명시되지 않음."),
 ("재융자 전 배당 금지", "no dividends may be paid until the facility is refinanced.", "[H8] 주석 15, p. 30", "은행이 부과한 면제 조건이다."),
]
SUMMARY = [
 "은행 한도(인출액 £8.4m)가 2027년 3월 31일 만료되며 갱신 조건은 합의되지 않았다. 감사인은 계속기업에 중요한 불확실성이 있다고 기재했다.",
 "공급망금융 한도는 £3.0m으로 줄었고 6월 말 이용 잔액은 £7.6m이다. 한국 등 공급사의 90일 결제 조건이 유지될지 확인해야 한다.",
 "£4.0m 증자와 플러스 순자산은 완충 요인이다. 다만 12월 말 최소 EBITDA £2.5m 충족과 3월 한도 갱신이 남아 있어, 선적 지속 여부는 담당자가 결정해야 한다.",
]
CHECKS = [
 "2026-12-31 최소 EBITDA 약정: 최근 월별 실적과 은행의 추가 면제 협의 여부",
 "2027-03-31 은행 한도: 갱신 조건 합의 시점과 은행 확약 여부",
 "공급망금융: 8월 이후 잔액, 당사 송장의 참여 여부, 조기지급 중단 여부",
 "당사 결제조건: 60일 기산일(B/L일·송장일)과 90일 변경 요청 여부",
 "증자 £4.0m이 11월 최저 여유 £0.9m 산정에 포함됐는지 여부",
 "당사 회수 수단: 수출보험 한도, 보증, 소유권 유보 조항",
]

def norm(s):  # 굵은 글씨 표시(**)만 제거. 나머지는 원문 그대로
    return s.replace("**", "")
missing = [q for q in [s[2] for s in SIGNALS] + [r[1] for r in REASSURE] if norm(text).count(q) == 0]
assert not missing, f"원문에 없는 인용: {missing}"

def cell(label, n=0, sec=None):
    """표에서 label 행의 (2026, 2025) 값. n은 같은 이름이 여러 번일 때 순번."""
    rows = re.findall(rf"^\| \**{re.escape(label)}\** \| ([^|]+) \| ([^|]+) \|$", text, re.M)
    def f(x):
        x = x.strip().replace(",", "").replace("%", "")
        if x == "—":
            return 0.0
        return -float(x[1:-1]) if x.startswith("(") else float(x)
    return tuple(f(v) for v in rows[n])

rev, cogs, gp, op, fin = cell("Revenue"), cell("Cost of sales"), cell("Gross profit"), cell("Operating (loss)/profit"), cell("Finance costs")
ca, cl, inv, cash = cell("Total current assets"), cell("Total current liabilities"), cell("Inventories"), cell("Cash and cash equivalents")
ar, ap, eq, ta = cell("Trade receivables"), cell("Trade payables"), cell("Total equity"), cell("Total assets")
ebitda, nd = cell("EBITDA (£m)"), cell("Net debt excluding lease liabilities (£m)")
share = (.31, .24)
CALC = [
 ("매출 증감률", "(86,420 − 92,950) ÷ 92,950", f"{(rev[0]/rev[1]-1)*100:.1f}%", "[H6]"),
 ("현금 증감률", "(1,140 − 2,860) ÷ 2,860", f"{(cash[0]/cash[1]-1)*100:.1f}%", "[H7]"),
 ("매출채권 증감률", "(18,700 − 14,940) ÷ 14,940", f"{(ar[0]/ar[1]-1)*100:.1f}%", "[H7]"),
 ("매출채권 회전일수", "18,700 ÷ 86,420 × 365", f"{ar[0]/rev[0]*365:.0f}일 (전년 {ar[1]/rev[1]*365:.0f}일)", "[H6][H7]"),
 ("매입채무 회전일수", "16,580 ÷ 68,790 × 365", f"{ap[0]/-cogs[0]*365:.0f}일 (전년 {ap[1]/-cogs[1]*365:.0f}일)", "[H6][H7]"),
 ("유동비율", "40,500 ÷ 28,920", f"{ca[0]/cl[0]*100:.0f}% (전년 {ca[1]/cl[1]*100:.0f}%)", "[H7]"),
 ("순차입금 ÷ EBITDA (리스 제외)", "7.2 ÷ 1.1", f"{nd[0]/ebitda[0]:.1f}배 (전년 {nd[1]/ebitda[1]:.1f}배). 약정 정의와 다를 수 있음", "[H2]"),
 ("EBITDA ÷ 금융비용", "1.1 ÷ 1.24", f"{ebitda[0]*1000/-fin[0]:.2f}배 (전년 {ebitda[1]*1000/-fin[1]:.1f}배)", "[H2][H6]"),
 ("조치분 제외 영업현금흐름", "1.9 − 4.4", f"{1.9-4.4:.1f} (£m)", "[H3]"),
 ("공급망금융 새 한도 초과액", "7.6 − 3.0", f"{7.6-3.0:.1f} (£m). 6월 말 잔액 기준", "[H8] 주석 16"),
 ("은행 한도 미사용액", "11.0 − 8.4", f"{11.0-8.4:.1f} (£m). 6월 말 기준", "[H8] 주석 2·15"),
 ("최저 여유 ÷ 은행 한도", "0.9 ÷ 11.0", f"{.9/11*100:.1f}%", "[H8] 주석 2·15"),
 ("60일 초과 연체 배수", "2.6 ÷ 0.9", f"{2.6/.9:.1f}배", "[H8] 주석 13"),
 ("최대 고객 제외 매출 증감률", "86.4 × 69% ÷ (93.0 × 76%) − 1", f"{(86.4*(1-share[0])/(93.0*(1-share[1]))-1)*100:.1f}% (반올림 비중으로 추산)", "[H2][H4]"),
 ("자기자본비율", "21,110 ÷ 55,180", f"{eq[0]/ta[0]*100:.1f}% (전년 {eq[1]/ta[1]*100:.1f}%)", "[H7]"),
]

esc = lambda s: s.replace("|", "\\|")
md = ["# Halden Industrial Supplies Ltd. 대금 지급 위험 신호", "",
 "> 가상 기업(교육용). 원문: `data/day1/reports/halden_fictional_annual_report.md`, FY2026(2025-07-01 ~ 2026-06-30). 거래 조건: O/A 60일. 최종 결정은 담당자가 한다.", "",
 "## 세 줄 요약", ""] + [f"{i}. {s}" for i, s in enumerate(SUMMARY, 1)] + ["",
 "## 1. 체크리스트 점검 결과", "", "| 유형 | 결과 | 상 | 중 | 하 |", "|---|---|---:|---:|---:|"]
for i, t in enumerate(TYPES):
    n = [sum(1 for s in SIGNALS if s[0] == i and s[4] == v) for v in "상중하"]
    md.append(f"| {t} | {'발견' if sum(n) else '명시되지 않음'} | {n[0]} | {n[1]} | {n[2]} |")
md += ["", "심각도 기준: **상** 12개월 안에 지급 재원을 끊을 수 있거나 당사 결제조건에 직접 닿음 · **중** 지급능력을 약하게 함 · **하** 일반적 위험 문구", "",
 "## 2. 위험 신호", "", "| 유형 | 신호 | 원문 인용 | 위치 | 심각도 | 판단 근거 |", "|---|---|---|---|---|---|"]
for i, t in enumerate(TYPES):
    rows = [s for s in SIGNALS if s[0] == i]
    md += [f"| {t} | {s[1]} | \"{esc(s[2])}\" | {s[3]} | {s[4]} | {s[5]} |" for s in rows]
    if not rows:
        md.append(f"| {t} | 명시되지 않음 | 해당 없음 | 해당 없음 | 해당 없음 | {NOT_FOUND[t]} |")
md += ["", "## 3. 안심 요소", "", "| 안심 요소 | 원문 인용 | 위치 | 한계 |", "|---|---|---|---|"]
md += [f"| {r[0]} | \"{esc(r[1])}\" | {r[2]} | {r[3]} |" for r in REASSURE]
md += ["", "## 4. 결정 전 확인 필요", ""] + [f"- {c}" for c in CHECKS]
md += ["", "## 5. 계산 근거", "", "계산 코드: `scripts/signals_halden.py`", "", "| 항목 | 계산식 | 결과 | 원자료 |", "|---|---|---|---|"]
md += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in CALC]
md += ["", "표 인용의 `\\|`는 Markdown 표시용이며 원문은 `|`다. 원문의 굵은 글씨 표시(`**`)는 뺐다.", ""]
(OUT / "d1_signals_halden.md").write_text("\n".join(md), encoding="utf-8")

data = dict(types=TYPES, notFound=NOT_FOUND, signals=SIGNALS, reassure=REASSURE, summary=SUMMARY, checks=CHECKS, calc=CALC)
if TEMPLATE.exists():
    html = TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    head = '<!doctype html>\n<html lang="ko">\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<style>body{margin:0}</style>\n'
    (OUT / "d1_dashboard_halden.html").write_text(head + html, encoding="utf-8")
print(f"인용 {len(SIGNALS)+len(REASSURE)}건 원문 일치 · 신호 {len(SIGNALS)}건 " + " ".join(f"{v}{sum(s[4]==v for s in SIGNALS)}" for v in "상중하"))
for c in CALC: print(c[0], "=", c[2])
