# 뉴스 점수 평가 (news_score v1)

- 대상: `news_scored.jsonl` 100건 중 정답이 있는 20건
- 정답: `data/checkpoints/d2_news_answer.csv`
- 계산: `uv run python scripts/eval_scores.py`

## 1. 결과

| 지표 | 계산식 | 값 |
|---|---|---:|
| MAE | 절대 차이의 합 ÷ 건수 = 8 ÷ 20 | 0.40 |
| ±2 이내 비율 | 절대 차이 2 이하 건수 ÷ 건수 = 20 ÷ 20 | 100% |
| 라벨 일치율 | 라벨이 같은 건수 ÷ 건수 = 20 ÷ 20 | 100% |

차이 = 내 점수 − 정답 점수

정답 라벨 구성: severe 3건, high 2건, watch 3건, low 12건

## 2. 차이가 가장 큰 2건

최대 차이는 1점이고 8건이 같다. 이 중 정답 점수가 낮은(위험이 큰) 순으로 2건을 골랐다.

### N01371 (B066): 내 점수 4, 정답 3, 차이 +1

- headline: Marano Home & Lab Stores FZE to cut 6% of workforce in restructuring
- body_short: The layoffs follow two quarters of losses.
- 이유: 감원 비율 6%를 규칙의 '대규모 감원'보다 약하다고 보아 3–4점 중 4점을 주었으나, 정답은 3점이다.
- 정답 비고 원문: 뚜렷한 부정(감원·대금 지연·신용등급 하향·주요 고객 이탈) → 앵커 3–4 · 위험 표현: layoffs

### N01314 (B088): 내 점수 4, 정답 3, 차이 +1

- headline: Tareon Contracting LLC loses its largest customer contract
- body_short: The contract accounted for about 5% of revenue.
- 이유: 잃은 계약의 매출 비중이 약 5%로 작아 3–4점 중 4점을 주었으나, 정답은 3점이다.
- 정답 비고 원문: 뚜렷한 부정(감원·대금 지연·신용등급 하향·주요 고객 이탈) → 앵커 3–4 · 위험 표현: loss of major customer

## 3. 차이가 있는 8건

| news_id | 내 점수 | 정답 | 차이 | 내 라벨 | 정답 라벨 | headline |
|---|---:|---:|---:|---|---|---|
| N01371 | 4 | 3 | +1 | high | high | Marano Home & Lab Stores FZE to cut 6% of workforce in restructuring |
| N01314 | 4 | 3 | +1 | high | high | Tareon Contracting LLC loses its largest customer contract |
| N01327 | 8 | 7 | +1 | low | low | 독일 정부, 인프라 투자 확대 발표 |
| N01312 | 8 | 7 | +1 | low | low | 일본 정부, 인프라 투자 확대 발표 |
| N01361 | 7 | 8 | -1 | low | low | Hefei Belum Machinery Co., Ltd. partners with local university on sensor research |
| N01356 | 7 | 8 | -1 | low | low | Indavara Rural Water Programme PIU, 한국 센서 공급사와 판매 대리점 계약 |
| N01321 | 7 | 8 | -1 | low | low | Kalora Machinery LLC to exhibit at international water technology fair |
| N01381 | 10 | 9 | +1 | low | low | Briera Messtechnik GmbH secures new credit facility from local banks |

## 4. 한계

- 정답이 20건뿐이라 한 건이 라벨 일치율을 5%포인트 움직인다.
- 정답이 없는 80건의 정확도는 확인하지 못했다.
- 합성 뉴스로 잰 값이다. 실제 뉴스에서의 정확도는 확인 필요.
