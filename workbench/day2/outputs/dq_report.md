# 2일차 바이어 정제 전·후 비교

`scripts/clean_buyers.py`가 만든 파일이다. 규칙은 `workbench/day2/rules/정제규칙.md` 1~7칸.

| 항목 | 내용 |
|---|---|
| 원본 | `data/checkpoints/d2_start.xlsx` · 시트 `buyers` · 150행 × 28열 |
| 결과 | `d2_buyers_clean.csv` · 150행 × 25열 |
| 원본 확인 | SHA-256 `724ad02f…691b6e`, 실행 전후 같음 |

## 1. 전·후 건수

| 칸 | 항목 | 전 | 후 |
|---:|---|---|---|
| 1 | 통화 표기 | 9종 | 4종(USD 110 · EUR 23 · JPY 10 · CNY 7) |
| 2 | 글자 섞인 칸 | 13칸(ar_balance 9 · ar_current 2 · ar_1_30 2) | 0칸 |
| 3 | `fin_missing` = 1 | – | 47행 |
| 3 | `current_ratio` 빈칸 | 39행 | 0행 |
| 3 | `debt_to_equity` 빈칸 | 36행 | 2행 |
| 3 | `dso_buyer` 빈칸 | 39행 | 0행 |
| 3 | `op_margin` 빈칸 | 37행 | 0행 |
| 4 | 단위 의심 | – | 1행(B072) |
| 5 | `neg_equity` = 1 | – | 2행(B013, B048), `debt_to_equity` 빈칸 |
| 6 | `oecd_crc` `-` | 57행 | `crc_unclassified` = 1 57행 |

## 2. 대체값(대체 전 150행의 중위수)

| 열 | 중위수 | 채운 행 |
|---|---:|---:|
| `current_ratio` | 1.4218 | 39 |
| `debt_to_equity` | 1.4579 | 34 |
| `dso_buyer` | 66.4395 | 39 |
| `op_margin` | 0.0654 | 37 |

## 3. 바뀐 금액

| `buyer_id` | 원본 | 통화 | `amt_num` | `ar_balance_usd` |
|---|---:|---|---:|---:|
| B072(단위) | 8,320,000 | euro | 8,320 | 9,665.37 |
| B141(`k`) | 47.0k | EUR | 47,000 | 54,600.04 |

## 4. 환율(기준일 2026-08-31)

| 통화 | 1단위당 원 | `fx_chg_30d` | `fx_chg_30d_lag30` |
|---|---:|---:|---:|
| USD | 1,368.2500 | -0.0477 | -0.0658 |
| EUR | 1,589.5000 | -0.0396 | -0.0600 |
| CNY | 203.6200 | -0.0433 | -0.0606 |
| JPY | 8.5655 | -0.0512 | -0.0556 |

## 5. 규칙 문서에 없는 파생 열의 계산식

| 열 | 계산식 | 빈칸 | 근거 |
|---|---|---:|---|
| `pct_current` · `pct_ar_31p` · `pct_91plus` | 해당 구간 ÷ 다섯 구간의 합. 합이 0이면 빈칸 | 51 | 사전 `d3_start_features` |
| `avg_days_late` | `avg_days_late_12m` 그대로 | 11 | 사전 `d2_start`. 빈칸은 모두 12개월 인보이스 0건 |
| `late_ratio` | `late_invoices_12m` ÷ `invoices_12m`. 0건이면 빈칸 | 11 | 같은 이름의 정의 없음. 사전 `late_share_180d`를 참고함(확인 필요) |
| `dpd_trend` | `avg_dpd_last3m` − `avg_dpd_prev3m`. 한쪽이 빈칸이면 빈칸 | 55 | 사전 `d3_start_features` |
| `dispute_ratio` | `dispute_cnt_12m` ÷ `invoices_12m`. 0건이면 빈칸 | 11 | 같은 이름의 정의 없음. 사전 `dispute_share_365d`를 참고함(확인 필요) |

- 비중의 분모는 구간 합이다. B141은 잔액(47,000)과 구간 합(47,030)이 달라 잔액을 쓰면 비중이 1을 넘을 수 있다.
- 거래 이력의 빈칸은 채우지 않았다.
- `late_30d`는 정답 열이라 계산에 쓰지 않고 그대로 옮겼다.
