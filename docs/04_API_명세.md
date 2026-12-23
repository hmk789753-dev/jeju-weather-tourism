# API 명세

> 기능이 정해지면 아래 양식으로 추가해 주세요. 서버 코드와 실행 방법은 [backend/README.md](../backend/README.md)에 있습니다.
> 공통: 기간 파라미터 `start`·`end`(`YYYY-MM`, 둘 다 포함)를 안 주면 분석 기간 `2021-01 ~ 2025-12`가 기본값입니다.

## 공통

### 서버·DB 연결 확인
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /health` |
| 설명 | 서버와 DB가 연결되는지 확인. DB 서버가 꺼져 있으면 `503` |

```json
{ "status": "ok", "db": "jeju_db", "server_time": "2026-12-15T10:00:00+09:00" }
```

### 공통 오류 응답과 로그
| 상황 | 코드 |
|---|---|
| 파라미터 형식 오류 (예: `year_month`가 `YYYY-MM`이 아님), 기간 순서가 거꾸로 | `422` |
| DB 서버(choi PC)가 꺼져 있음 | `503` `{"detail": "DB에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요."}` |
| SQL 오류 등 DB 오류 | `500` `{"detail": "DB 조회 중 오류가 발생했습니다. 로그를 확인해 주세요."}` |
| 그 밖에 처리하지 못한 오류 | `500` `{"detail": "서버 내부 오류입니다. 로그를 확인해 주세요."}` |

- **DB 오류는 `app/logging_setup.py` 한 곳에서 처리합니다 (2026-12-22 강사 피드백).** psycopg · SQLAlchemy 오류 모두 같은 문구로 바꾸고, DB 주소 · 포트 · SQL 원문은 응답에 넣지 않고 로그에만 남깁니다. 라우터에서 `try / except`로 DB 오류를 잡지 않습니다.
- 대시보드는 `503` · `500` · 연결 실패 때 저장해 둔 응답(`frontend/jeju-dashboard/assets/js/api_example.js`)으로 화면을 그립니다. `404`(자료 없음)는 그대로 '자료 없음'.
- 모든 요청을 `backend/logs/app.log`에 한 줄씩 남깁니다: 시각, 메서드, 주소, 상태 코드, 걸린 시간. 400 이상은 WARNING, 500은 traceback 포함 (`app/logging_setup.py`)
- 로그 파일은 1MB씩 5개까지 돌려 쓰고, GitHub에는 올리지 않습니다 (`.gitignore`)

## 소비 (김경철)

### 읍면동별 월간 카드 매출 합계
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/region/monthly` |
| 설명 | 연월·읍면동별 카드 매출 합계. 원본에 같은 조합이 여러 행 있어서 SUM으로 합침 |
| 요청 파라미터 | `start`, `end`, `region_name`(선택), `consumer_type`(선택: `내국인 관광객`, `도민`, 비우면 합계), `industry_name`(선택) |
| 사용 테이블 | `card_region_industry_sales` |

```json
[
  { "year_month": "2025-08", "region_name": "노형동", "sales_krw": 30112855210 }
]
```

### 업종별 매출 순위 (한 달·한 읍면동)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/region/industry` |
| 설명 | 지정한 연월·읍면동의 업종별 매출과 비중(%), 큰 순서 |
| 요청 파라미터 | `year_month`(필수), `region_name`(필수), `consumer_type`(선택), `limit`(기본 10) |
| 사용 테이블 | `card_region_industry_sales` |

```json
[
  { "industry_name": "소매업", "sales_krw": 13436922767, "share_pct": 44.62 },
  { "industry_name": "음식점업", "sales_krw": 11979257475, "share_pct": 39.78 }
]
```

### 업종별 월간 소비 (BC카드)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/industry/monthly` |
| 설명 | 5개 업종(기타서비스업, 소매업, 숙박업, 예술스포츠여가업, 음식점업)의 월간 소비 |
| 요청 파라미터 | `start`, `end`, `consumer_type`(선택: `내국인 관광객`, `도민`, `외국인 관광객`), `industry_name`(선택) |
| 사용 테이블 | `bccard_industry_spending_monthly` |

```json
[
  { "year_month": "2025-08", "consumer_type": "외국인 관광객", "industry_name": "소매업", "spending_krw": 12698114031 }
]
```

### 월간 관광 총소비 (데이터랩)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/tour/monthly` |
| 요청 파라미터 | `start`, `end`, `visitor_type`(선택: `내국인`, `외국인`, `외지인`, `현지인`) |
| 사용 테이블 | `datalab_tour_spending_monthly` |

```json
[
  { "year_month": "2025-08", "visitor_type": "내국인", "spending_krw": 278081682000 }
]
```

### 월간 관광 업종별 소비 (데이터랩, 대·중분류)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/tour/industry/monthly` |
| 설명 | 7개 대분류·중분류별 소비. 합계 행(`industry_large=전체`, 관광총소비)은 `industry_large=전체`로 요청할 때만 나옴 |
| 요청 파라미터 | `start`, `end`, `visitor_type`(선택: `내국인`, `외국인`), `industry_large`(선택), `industry_mid`(선택) |
| 사용 테이블 | `datalab_tour_spending_industry_monthly` (2018-01부터) |

```json
[
  { "year_month": "2025-08", "visitor_type": "내국인", "industry_large": "쇼핑업", "industry_mid": "기타관광쇼핑", "spending_krw": 50817097000 }
]
```

### 월간 야간 방문자 수·야간 소비 비율
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/night/monthly` |
| 설명 | 두 테이블을 연월·구분으로 합침. 방문자 수는 내국인·외국인만 있어 외지인·현지인은 `null` |
| 요청 파라미터 | `start`, `end`, `visitor_type`(선택: 4개 구분) |
| 사용 테이블 | `datalab_night_visitor_monthly`, `datalab_night_spending_ratio_monthly` |

```json
[
  { "year_month": "2025-08", "visitor_type": "내국인", "night_visitor_cnt": 2979746, "night_spending_ratio": 32.49 }
]
```

### 읍면동별 야간 비율 순위 (연 단위)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/night/region` |
| 설명 | `metric=spending`: 야간 소비 비율(4개 구분), `metric=visitor`: 야간 방문자 비율(내국인·외국인) |
| 요청 파라미터 | `year`(필수, 2020~2026), `metric`(기본 `spending`), `visitor_type`, `region_name`, `limit`(기본 43) (모두 선택) |
| 사용 테이블 | `datalab_night_spending_region`, `datalab_night_visitor_region` |

```json
[
  { "year_month_start": "2025-01", "year_month_end": "2025-12", "rank": 1, "sigungu_name": "제주시", "region_name": "건입동", "visitor_type": "외국인", "ratio_pct": 58.65 }
]
```

### 야간 인기 관광지 순위 (연 단위, 내비게이션 검색 기반)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/night/poi` |
| 설명 | `category_mid`를 주면 카테고리별 순위 표, 안 주면 전체 순위 표. 순위는 원본 그대로라 중간 번호가 비어 있을 수 있음 |
| 요청 파라미터 | `year`(필수), `sigungu_name`(`제주시`, `서귀포시`), `category_mid`(9개), `limit`(기본 20) (모두 선택) |
| 사용 테이블 | `datalab_night_poi_rank`, `datalab_night_poi_category_rank` |

```json
[
  { "year_month_start": "2025-01", "year_month_end": "2025-12", "rank": 1, "sigungu_name": "서귀포시", "poi_name": "서귀포매일올레시장", "road_address": "제주 서귀포시 중앙로62번길 18-0", "category_mid": "쇼핑", "category_sub": "시장" }
]
```

### 관광 소비 비중 (연 단위)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/tour/industry/share`, `GET /api/spending/tour/sigungu/share` |
| 설명 | 업종: `large_share_pct`(전체 중 대분류 비중), `mid_share_pct`(대분류 안 중분류 비중) / 시군구: 제주시·서귀포시 비중 |
| 요청 파라미터 | `year`(필수, 2018~2026), `visitor_type`(선택: `내국인`, `외국인`) |
| 사용 테이블 | `datalab_tour_spending_industry_share`, `datalab_tour_spending_sigungu_share` |

```json
[
  { "year_month_start": "2025-01", "year_month_end": "2025-12", "visitor_type": "내국인", "sigungu_name": "제주시", "share_pct": 63.3 }
]
```

> 응답 예시는 2026-12-15 실제 DB 조회 결과입니다. 월별 API는 `start`·`end`(기본 2021-01 ~ 2025-12), 연 단위 API는 `year`로 조회하며 2026은 1~10월 집계입니다.

> 날씨 숫자 단위: 기온 ℃, 강수 mm, 바람 m/s, 습도 %, 일조 시간, 일수는 일.

## 계절: 누가 오나 · 무엇에 쓰나 (김경철)

> **계절 규칙:** 봄 3~5월 / 여름 6~8월 / 가을 9~11월 / 겨울 12~2월 (`dim_month.season`). 겨울은 12월과 다음 해 1·2월을 한 덩어리로 묶고, 연도(`season_year`)는 기상청처럼 **12월이 속한 해**로 붙입니다 (2024.12~2025.02 = 2024 겨울). 응답의 `start_month`·`end_month`로 실제 기간을 확인할 수 있습니다. 겨울 연도 이름은 팀 확정 전입니다.
>
> **계절 지수:** 계절 1일 평균 ÷ 기간 평균 × 100 (100 = 평소). 계절마다 날수(89~92일)가 달라 1일 평균으로 비교합니다. **쏠림 지수(`spread`)** = 가장 강한 계절 − 가장 약한 계절.
>
> **기간:** 지수 API는 2020-01 ~ 2026-10 안에서 아무 달이나 받습니다(범위 밖·`start`>`end`면 422 "자료 없음", 2026-12-21). 기본 2023-03 ~ 2026-02 (최근 3년). 추이·분해 API도 2020-01 ~ 2026-10 자료만 씁니다(2019 비교 없음, 코로나 = 2020-01 ~ 2023-12). 추이 API는 `is_complete=false`(석 달이 안 찬 계절)를 함께 돌려주니 비교에서 빼세요.
>
> **관광 소비 총액은 항공운송(항공권 결제)을 뺀 값입니다 (2026-12-23).** 해마다 잡히는 금액이 크게 달라 추세를 흐리기 때문입니다. `per-visitor`, `trend`(업종을 비웠을 때), `decompose`, `cruise`의 1인당 소비, 계절 AI 인사이트에 적용되고, 업종별 비중을 보는 `GET /api/spending/season`에는 항공운송이 들어 있습니다. 그래서 데이터랩의 관광 총소비보다 작습니다.

### 집단별 계절 지수 (입도객)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/visitors/season/segments` |
| 설명 | 국가·방문 목적·여행 형태·연령·성별·내외국인·내국인 출발 권역별 계절 지수와 그 계절 안의 몫(`share_pct`). 쏠림 지수 큰 순. `origin`은 시도 이름 변경(전북특별자치도 2024, 전남광주통합특별시 2026-07)에 흔들리지 않게 6개 권역(수도권·충청권·호남권·대구·경북·부산·울산·경남·강원)으로 묶음. 통신 기반 방문 건수라 사람 수가 아니므로 `share_pct`·`index`로만 쓸 것 |
| 요청 파라미터 | `dim`(`country`·`purpose`·`travel_type`·`age`·`gender`·`visitor_type`·`origin`, 기본 `country`), `start`, `end` |
| 사용 테이블 | `ijto_foreign_visitor_country_monthly`, `ijto_domestic_visitor_purpose_monthly`, `ijto_domestic_visitor_type_monthly`, `ijto_visitor_gender_age_monthly`(2019~), `visitor_island_monthly`, `ijto_visitor_origin_sigungu_monthly`(2019~) |

```json
{ "dim": "country", "start": "2023-03", "end": "2026-02", "months_per_season": { "봄": 9, "여름": 9, "가을": 9, "겨울": 9 },
  "items": [ { "name": "일본", "index": { "봄": 103.5, "여름": 120.7, "가을": 144.1, "겨울": 31.6 },
               "share_pct": { "봄": 4.7, "여름": 4.2, "가을": 5.9, "겨울": 1.6 }, "daily_avg": { "봄": 205, "여름": 239, "가을": 286, "겨울": 63 },
               "spread": 112.5, "peak_season": "가을", "low_season": "겨울" } ] }
```

### 계절연도별 입도객 추이
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/visitors/season/trend` |
| 설명 | 계절연도 × 계절별 내·외국인 1일 평균, 외국인 비율, 전년 같은 계절 대비(`total_yoy_pct`, `foreign_ratio_yoy_pp`), 그 계절연도 안의 계절 몫(`share_pct`·`domestic_share_pct`·`foreign_share_pct`, 네 계절이 다 찬 해만) |
| 요청 파라미터 | `start`, `end` (선택, 그 연월이 걸친 계절까지. 대비 값은 전체 데이터로 계산) |
| 사용 테이블 | `visitor_island_monthly` |

### 전국과 비교한 제주 (관광수요 지수)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/visitors/season/national` |
| 설명 | 계절마다 제주 지수(`jeju`), 전국평균(`national`), 차이(`diff` = 제주 − 전국평균)와 계절연도별 값(`trend`). 항목은 관광 이동거리·관광 다양성·관광자원수요 3개. 한국관광 데이터랩이 여러 자료를 합쳐 만든 점수라 사람 수·금액·km가 아님. '관광 수요 강도'는 숙박 자료가 2023-07~2024-03에 끊겨 넣지 않음 |
| 요청 파라미터 | `start`, `end` (기본 2023-03 ~ 2026-02) |
| 오류 | 기간에 자료가 없으면 404 |
| 사용 테이블 | `datalab_demand_index_monthly` |

```json
{ "items": [ { "name": "관광 이동거리", "jeju": { "봄": 83.6, "여름": 85.5, "가을": 83.0, "겨울": 80.8 },
               "national": { "봄": 77.1, "여름": 77.5, "가을": 77.7, "겨울": 75.8 }, "diff": { "봄": 6.5, "여름": 8.0, "가을": 5.3, "겨울": 5.0 },
               "trend": [ { "season_year": 2023, "season": "봄", "is_complete": true, "jeju": 86.6, "national": 77.8, "diff": 8.7 } ] } ] }
```

### 업종별 관광 소비 계절 지수
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season` |
| 설명 | 업종 계절 지수·계절별 1일 평균 소비·쏠림 지수. `total`은 관광총소비. `reliable=false`는 1일 평균 1천만 원 미만 업종 |
| 요청 파라미터 | `visitor_type`(`내국인`·`외국인`, 기본 내국인), `by`(`large` 대분류 / `mid` 중분류), `industry_large`(by=mid일 때 대분류 하나만), `start`, `end` |
| 사용 테이블 | `datalab_tour_spending_industry_monthly` |

```json
{ "visitor_type": "외국인", "by": "large",
  "total": { "industry_large": "전체", "industry_mid": "관광총소비", "index": { "봄": 91.7, "여름": 116.7, "가을": 111.9, "겨울": 79.7 }, "spread": 37.0, "reliable": true },
  "items": [ { "industry_large": "숙박업", "industry_mid": null, "index": { "봄": 101.4, "여름": 138.7, "가을": 106.8, "겨울": 53.1 },
               "avg_daily_krw": 117699965, "spread": 85.6, "peak_season": "여름", "low_season": "겨울", "reliable": true } ] }
```

### 관광객 vs 도민 소비 계절 지수 (BC카드)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/consumer` |
| 설명 | 내국인 관광객·외국인 관광객·도민의 계절 지수 (2023.3~2026.2: 도민 쏠림 2.0, 내국인 관광객 19.4, 외국인 관광객 50.5) |
| 요청 파라미터 | `industry_name`(선택: 음식점업·소매업·숙박업·예술스포츠여가업·기타서비스업), `start`, `end` |
| 사용 테이블 | `bccard_industry_spending_monthly` |

### 외국인 카드 소비: 카드 발급 국가별 (계절별)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/country` |
| 설명 | 계절마다 외국인 카드 소비 중 나라별 비중(`share_pct`), 결제 1건 평균 금액(`per_use_krw`), 그 나라 소비의 업종 구성(`industry_share_pct`, 5개 업종). '기타'는 '그 외 나라'. 국가는 국적이 아니라 **카드 발급 국가**이고 간편결제(알리페이 등)가 빠져 있어 입도객으로 나눈 1인당 소비로 쓰지 않음. 데이터랩과 달리 2026.3 외국인 소비 급등이 없음(2026.2→3월 +10%). 2020년부터 |
| 요청 파라미터 | `start`, `end` (2020-01 ~ 2026-10, 아무 달이나) |
| 사용 테이블 | `ijto_foreign_spending_country_monthly` |

### 연령별 관광 소비 비중
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/age` |
| 설명 | 계절마다 관광 소비 중 연령대(20대 이하·30대·40대·50대·60대 이상) 몫(`share_pct`)과 자료 있는 계절 평균(`avg_pct`)과의 차이(`diff_pp`, %p). 읍면동별 비율을 그 달 내국인 관광객 카드 매출로 가중해 합침. 내국인 카드 결제 기준(외국인은 연령 정보 없음)이고 현지인 소비가 약 5% 섞여 있음. 금액이 아닌 비율 |
| 요청 파라미터 | `start`, `end` (기본 2023-03 ~ 2026-02), `sigungu`(`제주시`·`서귀포시`, 비우면 제주 전체) |
| 오류 | 기간에 자료가 없으면 404 |
| 사용 테이블 | `datalab_region_gender_age_spending_share`, `card_region_industry_sales` |

```json
// GET /api/spending/season/age?sigungu=제주시
{ "items": [ { "age_group": "20대 이하", "share_pct": { "봄": 13.8, "여름": 17.1, "가을": 14.1, "겨울": 15.3 }, "avg_pct": 15.1,
               "diff_pp": { "봄": -1.2, "여름": 2.0, "가을": -1.0, "겨울": 0.2 } } ] }
```

### 업종마다 누가 쓰나 (시별 업종 × 연령대)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/industry-age` |
| 설명 | 제주시·서귀포시마다 업종 8개의 소비 중 연령대 몫(`share_pct`)과 그 시 관광소비 전체의 같은 연령대 몫(`total_pct`)과의 차이(`diff_pp`, %p). 고른 기간 월별 비율의 평균이며 계절로 나누지 않음. 내국인·외국인 구분이 없고 금액이 아닌 비율이라, 한 연령대가 어느 업종에 돈을 가장 많이 쓰는지는 알 수 없음 |
| 요청 파라미터 | `start`, `end` (기본 2023-03 ~ 2026-02) |
| 오류 | 기간에 자료가 없으면 404 |
| 사용 테이블 | `datalab_industry_gender_age_spending_share` |

```json
{ "months": 36, "regions": [ { "sigungu_name": "제주시",
    "total_pct": { "20대 이하": 14.9, "30대": 25.0, "40대": 25.1, "50대": 21.9, "60대 이상": 13.0 },
    "items": [ { "industry_mid": "제과음료업", "share_pct": { "20대 이하": 23.2, "30대": 30.6, "40대": 22.4, "50대": 16.6, "60대 이상": 7.2 },
                 "diff_pp": { "20대 이하": 8.3, "30대": 5.6, "40대": -2.7, "50대": -5.3, "60대 이상": -5.9 } } ] } ] }
```

### 연령대 소비가 늘고 있나, 줄고 있나
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/flow` |
| 설명 | 계절마다 20~70대 소비와 전체 소비 중 외지인 소비 비중이 고른 기간에 늘고 있는지 줄고 있는지 한 마디(`flow.text`, `direction` 1·0·-1)와 해마다 값(`trend`). 관광수요 지수 세부지표라 금액·%가 아니고, 제주 전체 값만 있으며(시별 없음), 물가가 오른 몫이 들어 있음. 석 달이 다 찬 계절끼리 비교 |
| 요청 파라미터 | `start`, `end` (기본 2023-03 ~ 2026-02) |
| 오류 | 기간에 자료가 없으면 404 |
| 사용 테이블 | `datalab_demand_indicator_monthly` |

```json
{ "items": [ { "name": "20대 소비", "avg": { "봄": 66.6, "여름": 67.2, "가을": 66.6, "겨울": 66.5 },
               "flow": { "봄": { "text": "줄고 있어요", "direction": -1, "base_year": 2023, "target_year": 2025 } },
               "trend": [ { "season_year": 2023, "season": "봄", "is_complete": true, "value": 66.95 } ] } ] }
```

### 1인당 관광 소비
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/per-visitor` |
| 설명 | 관광 소비(카드, 항공운송 제외) ÷ 입도객, 내·외국인. `seasons`(기간 합산 4계절), `trend`(계절연도별). 카드 소비 기준이라 실제 지출보다 작음 |
| 요청 파라미터 | `start`, `end` |
| 사용 테이블 | `datalab_tour_spending_industry_monthly`, `visitor_island_monthly` |

```json
{ "seasons": [ { "season": "여름", "domestic_krw": 244899, "foreign_krw": 158572 }, { "season": "가을", "domestic_krw": 228254, "foreign_krw": 178634 } ] }
```

### 계절연도별 관광 소비·계절 비중
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/trend` |
| 설명 | 계절연도 × 계절별 소비 합계·1일 평균·그해 안 계절 비중(`share_pct`, 네 계절이 다 찬 해만)·전년 대비 |
| 요청 파라미터 | `visitor_type`(`내국인`·`외국인`·`전체`, 기본 전체), `industry_large` 또는 `industry_mid`(비우면 항공운송을 뺀 전체), `start`, `end` |
| 사용 테이블 | `datalab_tour_spending_industry_monthly` |

### 관광 소비 변화 분해 (사람 수 × 1인당 × 물가)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/spending/season/decompose` |
| 설명 | 기준·비교 계절연도의 같은 계절끼리 관광 소비(항공운송 제외) 변화를 입도객 수 변화와 1인당 소비 변화로 나눔 ((1+소비) = (1+사람) × (1+1인당)). 물가(제주 외식 메뉴 8개 평균 가격)로 나눈 실질 1인당·실질 소비도 함께 |
| 요청 파라미터 | `base_year`(기본 2023, 2020~), `target_year`(기본 2025 = 2025.03~2026.02) |
| 사용 테이블 | `visitor_island_monthly`, `datalab_tour_spending_industry_monthly`, `ijto_dining_price_monthly` |

```json
{ "base_year": 2023, "target_year": 2025, "items": [
  { "season": "여름", "visitor_type": "외국인", "spending_change_pct": 52.6, "visitors_change_pct": 208.9, "per_capita_change_pct": -50.6,
    "price_change_pct": 6.3, "real_per_capita_change_pct": -53.5, "real_spending_change_pct": 43.5 } ] }
```

> 데이터랩 외국인 소비는 2026-03부터 전월의 약 1.8배로 뛰어(같은 기간 입도객 1.2배) 집계 변화가 의심되므로, 비교 기준 해는 2025 계절연도까지 쓰는 것을 권합니다.

### 외국인 중 크루즈 몫과 외국인 1인당 소비
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/visitors/season/cruise` |
| 설명 | 계절연도 × 계절별 외국인 입도객, 크루즈 외국인 승객, 크루즈 몫(%), 외국인 1인당 카드 관광 소비(항공운송 제외). 크루즈 국가별 승객은 2024-01부터 값이 있음 (그 전은 0으로 적재돼 있어 제외) |
| 요청 파라미터 | 없음 |
| 사용 테이블 | `ijto_cruise_foreign_country_monthly`, `visitor_island_monthly`, `datalab_tour_spending_industry_monthly` |

### 크루즈 자세히 (누게 오맨 크루즈 줄)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/visitors/season/cruise/detail` |
| 설명 | 고른 기간 중 크루즈 자료(2024-01~)와 입도객 자료가 둘 다 있는 달만 씀. `months` = 월별 외국인 입도객·크루즈 외국인 승객, `all_months` = 기간과 상관없이 2024-01~ 전체의 같은 값(화면 그래프는 이것으로 2024~ 전체를 그리고 고른 계절만 띠로 강조), `countries` = 나라별 입도객 중 크루즈 비중('기타' → '그 외 나라'), `top_ships` = 승객 상위 5척과 크루즈 승객 중 비중, `ship_count`·`ship_passengers` = 입항한 배 수·전체 승객. 선박 이름은 대문자·공백을 없앤 이름으로 묶고, 이름이 바뀐 배(MEDITERRANEA → Adora Mediterranea, Millennium → Celebrity Millennium)는 합침 |
| 요청 파라미터 | `start`, `end` (YYYY-MM, 계절 단위·최소 1년, 기본 2023-03 ~ 2026-02) |
| 응답 예시 | `{"data_start": "2024-12", "data_end": "2025-11", "months": [{"year_month": "2024-12", "foreign_visitors": 108954, "cruise_passengers": 23336}, ...], "all_months": [{"year_month": "2024-01", ...}, ...], "countries": [{"country": "중국", "cruise_passengers": 593302, "foreign_visitors": 1589696, "cruise_share_pct": 37.3}, ...], "ship_count": 38, "top_ships": [{"ship_name": "Adora Magic City", "passengers": 298770, "months": 11, "share_pct": ...}, ...]}` |
| 오류 | 기간에 크루즈 자료가 없으면 404 (2024년 전) |
| 주의 | 크루즈 승객이 외국인 입도객에 포함된 것으로 보고 비중을 냄 (나라·달 368칸 중 366칸에서 크루즈 ≤ 입도객, 원천 정의 문서로는 미확인). 둘 다 연인원(들어온 횟수), 크루즈는 입항 월 기준 |
| 사용 테이블 | `ijto_cruise_foreign_country_monthly`, `ijto_cruise_ship_monthly`, `ijto_foreign_visitor_country_monthly`, `visitor_island_monthly` |

### 계절 AI 인사이트
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/insights/season` |
| 설명 | 선택한 계절의 집계값을 숫자 요약(`facts`)으로 만들어 교육용 AI 서버에 해설을 요청. `who`는 누게 오맨 화면과 같은 기준·순서(① 국적 비교 기준 계절 vs 마지막 계절·출발 권역 비중 ② 비교 기준 대비(+연평균)·월별 추이 ③ 방문 목적·여행 형태·연령 비중), `what`은 뭐에 쓰젠 화면과 같은 기준·순서(① 마지막 계절 하루 평균 관광 소비·비교 기준 대비(+연평균)·월별 추이 ② 업종별 소비 비중·나라별 외국인 카드 소비 ③ 비교 기준→마지막 계절 소비 변화를 입도객·1인당·물가로 분해), 화면과 같은 고른 기간(`start`~`end`, 기본 최근 3년) 안에서 계산. **비교 기준 = 고른 기간 안 석 달이 다 찬 그 계절의 처음 → 끝**(기간 안에 하나뿐이면 기간 밖 전년, 기준이 코로나 기간이면 근거에 표시). 원본 행은 보내지 않음. 호출·응답 정리는 팀 공통 `ai_client`·`insights.answer` 재사용 |
| 요청 파라미터 | `tab`(who·what), `season`(봄·여름·가을·겨울), `question`(선택, 200자 이내), `preview`(true 면 AI 없이 근거 숫자와 프롬프트만), `start`·`end`(기간, 계절 단위 · 기본 2023-03~2026-02), `mode`(`summary` 요약·`trend` 추세 해설(`what`은 업종별 추세)·`anomaly` 평소와 다른 달·`compare` 두 해 비교, 기본 `summary`, `question`이 있으면 무시), `base`·`target`(`compare`에서 비교할 계절연도, 비우면 고른 기간의 처음·마지막 해) |
| 응답 | 공통 인사이트 형식(`topic`, `params`, `data`, `prompt`, `result{summary, risks, actions, parsed}`, `is_mock`) + `facts`(AI에게 보낸 근거 숫자 줄), `result.unverified`(근거에 없는 숫자, 화면에 '확인 필요'로 표시), `evidence`(근거 데이터 카드), `period` |
| 오류 | 고른 기간에 석 달이 다 찬 그 계절이 없으면 404 '해당 기간의 데이터는 없습니다', `compare`인데 비교할 해가 하나뿐이면 404, 토큰이 없거나 AI 서버가 꺼져 있으면 503, 토큰 오류·답 오류는 502 |

### 계절 데이터 분석 (AI 없음)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/insights/season/analysis` |
| 설명 | AI를 부르지 않고 계산만 함. `headlines` 자동 요약 문장, `trend` 해마다 하루 평균과 흐름 한 마디, `industries` 내국인·외국인마다 처음 해보다 하루 소비가 많이 늘어난 업종(`up`)과 줄어든 업종(`down`) 3개까지(`what`만, 전체 소비의 0.5%보다 작은 변화는 뺌, 해가 하나뿐이면 빈 목록), `unusual` 그해 수준과 계절 높낮이로 예상한 값과 10% 넘게 다른 달과 그 달에 함께 나타난 것(`together`: 명절·항공편·크루즈·비 온 날·국적·업종, **원인이 아님**), `compare` 같은 계절 두 해 비교. 같은 달이 기간 안에 3번 이상 있어야 '평소와 다른 달'을 판단. AI 서버가 꺼져도 화면에 이 값은 나옴 |
| 요청 파라미터 | `tab`(who·what), `season`(봄·여름·가을·겨울), `start`, `end`, `base`·`target`(비교할 계절연도, 비우면 고른 기간의 처음·마지막 해) |
| 오류 | 고른 기간에 그 계절 자료가 없거나, 고른 두 해에 석 달이 다 찬 자료가 없으면 404 |
| 사용 테이블 | `visitor_island_monthly`, `datalab_tour_spending_industry_monthly`, `ijto_dining_price_monthly`, `ijto_foreign_visitor_country_monthly`, `weather_station_monthly`, `ijto_air_monthly`, `ijto_cruise_ship_monthly` 등 |

```json
// GET /api/insights/season/analysis?tab=what&season=가을
{ "headlines": [ { "kind": "trend", "text": "2023→2025 가을 관광 소비: 내국인 줄다가 다시 늘고 있어요 (79.4억 원 → 78.0억 원) · 외국인 늘고 있어요 (6.3억 원 → 11.1억 원)" } ],
  "trend": [ { "name": "내국인", "text": "줄다가 다시 늘고 있어요", "direction": 1, "points": [ { "season_year": 2023, "text": "79.4억 원", "covid": true } ] } ],
  "industries": [ { "who": "내국인", "change_text": "-1.4억 원", "up": [ { "name": "제과음료업", "change_text": "+0.56억 원", "change_pct": 11.2, "pct_text": "+11%" } ],
                    "down": [ { "name": "면세점", "change_text": "-1.5억 원", "change_pct": -14.8, "pct_text": "-15%" } ] } ],
  "unusual": { "judged_months": 9, "items": [ { "year_month": "2025-11", "who": "내국인", "value": "2,352억 원", "expected": "1,958억 원", "diff_pct": 20.1,
                                               "together": [ "내국인 방문객도 예상보다 +11.7%" ] } ] },
  "compare": { "base": 2023, "target": 2025, "rows": [ { "name": "내국인 하루 소비", "base": "79.4억 원", "target": "78.0억 원", "change": -1.8 } ] } }
```

## 날씨 (최글라라)

### 관측소 목록
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/stations` |
| 설명 | 기상청 제주 관측소 4곳과 각 관측소에 연결된 읍면동 수 |
| 요청 파라미터 | 없음 |
| 사용 테이블 | `weather_station`, `region_weather_station` |

```json
[
  { "station_id": 184, "station_name": "제주시", "lat": 33.5141, "lon": 126.5296, "region_count": 22 }
]
```

### 읍면동과 연결된 관측소
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/regions` |
| 설명 | 43개 읍면동마다 가장 가까운 관측소. 읍면동 날씨는 이 관측소 값을 씀 |
| 요청 파라미터 | `sigungu`(선택: `제주시`, `서귀포시`) |
| 사용 테이블 | `region_weather_station`, `weather_station` |

```json
[
  { "adm_cd": "5011025000", "sigungu": "제주시", "region_name": "한림읍", "region_type": "읍면", "station_id": 185, "station_name": "고산" }
]
```

### 읍면동별 월 날씨
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/region/monthly` |
| 설명 | 연월·읍면동별 날씨. 다른 팀 데이터와 `year_month` + `region_name`으로 연결하는 기본 API. 없는 읍면동이면 `404` |
| 요청 파라미터 | `start`, `end`, `region_name`(선택), `sigungu`(선택) |
| 사용 테이블 | `weather_region_monthly` |

```json
[
  {
    "year_month": "2025-08", "region_name": "노형동", "sigungu": "제주시", "station_name": "제주시",
    "avg_temp_c": 29.6, "avg_max_temp_c": 32.9, "avg_min_temp_c": 26.9, "max_temp_c": 36.3, "min_temp_c": 22.5,
    "rain_mm": 72.1, "max_daily_rain_mm": 59.8, "rain_days": 11,
    "avg_wind_ms": 2.8, "max_gust_ms": 20.1, "avg_humidity_pct": 71, "sunshine_hr": 231.7,
    "heatwave_days": 15, "tropical_night_days": 29, "discomfort_index": 85.82, "apparent_temp_c": 29.09, "wbgt_c": 36.44
  }
]
```

| 응답 값 | 뜻 |
|---|---|
| `avg_temp_c` / `avg_max_temp_c` / `avg_min_temp_c` | 평균기온 / 평균 최고기온 / 평균 최저기온 |
| `max_temp_c` / `min_temp_c` | 그달 가장 높은·낮은 기온 |
| `rain_mm` / `max_daily_rain_mm` / `rain_days` | 월 강수량 / 하루 최다 강수량 / 강수일수(0.1mm 이상) |
| `avg_wind_ms` / `max_gust_ms` | 평균 풍속 / 최대 순간풍속 |
| `avg_humidity_pct` / `sunshine_hr` | 평균 습도 / 일조 시간 |
| `heatwave_days` / `tropical_night_days` | 폭염일수(최고 33℃ 이상) / 열대야일수(최저 25℃ 이상) |
| `discomfort_index` / `apparent_temp_c` / `wbgt_c` | 불쾌지수 / 체감온도 / 온열지수(WBGT) 월평균 |

### 관측소별 월 날씨
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/station/monthly` |
| 설명 | 관측소 4곳의 연월별 날씨 (응답 값은 읍면동별 월 날씨와 같음) |
| 요청 파라미터 | `start`, `end`, `station_id`(선택: `184`, `185`, `188`, `189`) |
| 사용 테이블 | `weather_station_monthly` |

```json
[
  { "year_month": "2025-08", "station_id": 189, "station_name": "서귀포", "avg_temp_c": 29.2, "rain_mm": 104.1, "rain_days": 17, "heatwave_days": 14 }
]
```

### 제주 전체 월 날씨 (관측소 4곳 평균)
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/jeju/monthly` |
| 설명 | 입도객·렌터카처럼 **제주 전체 단위** 데이터와 `year_month`로 비교할 때 씀. 값은 4곳 평균(소수 1자리), 최고·최저기온만 4곳 중 최댓값·최솟값. 그래서 일수도 소수가 나옴 |
| 요청 파라미터 | `start`, `end` |
| 사용 테이블 | `weather_station_monthly` |

```json
[
  { "year_month": "2025-08", "station_count": 4, "avg_temp_c": 28.8, "max_temp_c": 36.3, "rain_mm": 101.5, "rain_days": 13.8, "heatwave_days": 9.0, "tropical_night_days": 26.3 }
]
```

### 관측소별 일 날씨
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/station/daily` |
| 설명 | 관측소별 하루 날씨. 한 번에 최대 366일. 일별 입도객(`visitor_island_daily`)과는 `obs_date = visit_date`로 연결 |
| 요청 파라미터 | `start_date`(필수, `YYYY-MM-DD`), `end_date`(필수), `station_id`(선택, 비우면 4곳 모두) |
| 사용 테이블 | `weather_station_daily` |

```json
[
  { "obs_date": "2025-08-15", "year_month": "2025-08", "station_id": 184, "station_name": "제주시",
    "avg_temp_c": 29.0, "max_temp_c": 32.0, "min_temp_c": 26.2, "rain_mm": 0.0, "max_hourly_rain_mm": null,
    "avg_wind_ms": 2.2, "max_gust_ms": 6.0, "avg_humidity_pct": 72.3, "sunshine_hr": 9.8,
    "discomfort_index": 84.79, "apparent_temp_c": 28.77, "wbgt_c": 35.55 }
]
```

### 연도별 장마
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/weather/monsoon` |
| 설명 | 관측소별 장마 시작·종료일, 장마일수, 장마 기간 강수일수·강수량 |
| 요청 파라미터 | `start_year`(기본 2021), `end_year`(기본 2025), `station_id`(선택) |
| 사용 테이블 | `weather_monsoon` |

```json
[
  { "year": 2025, "station_id": 184, "station_name": "제주시", "start_date": "2025-06-12", "end_date": "2025-06-26",
    "monsoon_days": 15, "monsoon_rain_days": 6, "monsoon_rain_mm": 69.6 }
]
```

### 오류 응답
| 상황 | 코드 |
|---|---|
| 연월 형식이 `YYYY-MM`이 아님, `start`가 `end`보다 늦음, 일 조회 기간이 366일 초과 | `422` |
| 없는 읍면동 이름 | `404` |
| DB 서버(choi PC)가 꺼져 있음 | `503` |

## 분석: 날씨 × 관광 (최글라라)

> 다른 API 결과를 이어 붙이지 않고 DB에서 테이블끼리 바로 JOIN 합니다. 코드: `backend/app/routers/analysis.py`
> **비교 방법 "같은 월 평균 대비":** 관광객·매출은 계절 영향이 커서, 각 값을 조회 기간 안 같은 월(예: 모든 8월) 평균과 비교한 차이로 바꾼 뒤 날씨와 비교합니다. 일 단위는 같은 연월·같은 요일의 다른 날 평균과 비교합니다(주말 효과 제거).
> **주의:** 2021~2022년 코로나 회복세 같은 연도별 수준 차이와 공휴일 효과는 빠지지 않습니다.

### 월별 입도객과 제주 날씨
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/analysis/visitors/monthly` |
| 설명 | 입도객과 제주 전체 날씨(관측소 4곳 평균)를 `year_month`로 합침. `visitors_vs_month_avg_pct`: 일평균 입도객이 같은 월 평균보다 몇 % 많은지/적은지, `rain_vs_month_avg_mm`: 강수량이 같은 월 평균보다 몇 mm 많은지 |
| 요청 파라미터 | `start`, `end` |
| 사용 테이블 | `visitor_island_monthly`, `weather_station_monthly` |

```json
[
  { "year_month": "2025-08", "avg_temp_c": 28.8, "rain_mm": 101.5, "rain_days": 13.8, "heatwave_days": 9.0, "max_gust_ms": 17.2,
    "total_visitors": 1329111, "domestic_visitors": 1083603, "foreign_visitors": 245508, "daily_avg_visitors": 42874.5,
    "visitors_vs_month_avg_pct": 9.6, "rain_vs_month_avg_mm": -70.0 }
]
```

### 읍면동별 월 카드 매출과 날씨
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/analysis/region/spending/monthly` |
| 설명 | 카드 매출(업종 합계)과 읍면동 날씨를 `year_month` + `region_name`으로 합침. `sales_vs_month_avg_pct`: 같은 읍면동의 같은 월 평균 대비 % |
| 요청 파라미터 | `start`, `end`, `region_name`(선택), `consumer_type`(선택: `도민`, `내국인 관광객`) |
| 사용 테이블 | `card_region_industry_sales`, `weather_region_monthly` |

```json
[
  { "year_month": "2025-08", "region_name": "노형동", "sigungu": "제주시", "avg_temp_c": 29.6, "rain_mm": 72.1,
    "rain_days": 11, "heatwave_days": 15, "sales_krw": 30112855210, "sales_vs_month_avg_pct": -11.78 }
]
```

### 날씨와 관광 지표의 상관계수
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 (소비 지표 추가: 김경철) |
| Method / URL | `GET /api/analysis/correlation` |
| 설명 | `r_raw`: 그대로 비교한 상관계수(계절 효과 섞임), `r_seasonal_adjusted`: 같은 월 평균 대비 편차끼리의 상관계수(날씨 영향 판단에 사용), `interpretation`: 한 줄 해석. 기간 24개월 이상 필요 |
| 요청 파라미터 | `weather`(`rain_mm`, `rain_days`, `avg_temp_c`, `heatwave_days`, `tropical_night_days`, `max_gust_ms`, `discomfort_index`), `target`(아래 표), `start`, `end`, `region_name`(`card_sales`일 때만) |
| 사용 테이블 | `visitor_island_monthly`, `weather_station_monthly` / `card_region_industry_sales`, `weather_region_monthly` / `datalab_night_spending_ratio_monthly`, `bccard_industry_spending_monthly` |

| `target` | 지표 | 날씨 기준 |
|---|---|---|
| `visitors`, `domestic_visitors`, `foreign_visitors` | 입도객 (하루 평균) | 제주 전체 (관측소 4곳 평균) |
| `card_sales` | 카드 매출 (읍면동별) | 읍면동 날씨 |
| `night_spending_ratio` | 내국인 야간 소비 비율 (%) | 제주 전체 |
| `bccard_leisure` / `bccard_lodging` / `bccard_food` | 내국인 관광객 BC카드 예술스포츠여가업 / 숙박업 / 음식점업 소비 (하루 평균) | 제주 전체 |
| `bccard_resident` | 도민 BC카드 소비 (5개 업종 합계, 하루 평균) | 제주 전체 |
| `tour_spending_domestic` / `tour_spending_foreign` | 데이터랩 내국인 / 외국인 관광 총소비 (하루 평균, `datalab_tour_spending_monthly`) | 제주 전체 |

> 소비 지표 결과 예시 (2021-01 ~ 2025-12, 계절 효과 뺀 값): 강수일수 × 여가업 −0.39, × 숙박업 −0.32, × 음식점업 −0.28, × 도민 소비 0.04 / 폭염일수 × 야간 소비 비율 0.28

```json
{ "weather": "rain_mm", "target": "visitors", "region_name": null, "start": "2021-01", "end": "2025-12",
  "n": 60, "r_raw": 0.038, "r_seasonal_adjusted": -0.323,
  "interpretation": "계절 효과를 빼고 보면, 강수량이 평소보다 많을수록 입도객이 어느 정도 줄어드는 경향입니다 (r=-0.32). 함께 움직인다는 뜻이지 원인이라는 뜻은 아닙니다." }
```

### 날씨 조건별 일 입도객 비교
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/analysis/visitors/daily-condition` |
| 설명 | 그날 입도객을 같은 연월·같은 요일의 다른 날 평균(기대값)과 비교해, 조건에 해당하는 날과 아닌 날의 차이(%)를 보여 줌. 원본을 채운 날(`is_interpolated`)은 제외. 기간 28일 이상 |
| 요청 파라미터 | `condition`(`rain` 1mm 이상, `heavy_rain` 30mm 이상, `strong_wind` 순간풍속 20m/s 이상, `heat` 최고 33℃ 이상), `start_date`(기본 2021-01-01), `end_date`(기본 2025-12-31), `station_id`(기본 184 제주시) |
| 사용 테이블 | `visitor_island_daily`, `weather_station_daily` |

```json
{ "condition": "strong_wind", "description": "강풍 (최대 순간풍속 20m/s 이상)", "station_id": 184,
  "start_date": "2021-01-01", "end_date": "2025-12-31",
  "groups": [
    { "group": "해당", "day_count": 64, "avg_visitors": 28086, "vs_expected_pct": -16.51 },
    { "group": "해당 안 됨", "day_count": 1762, "avg_visitors": 36899, "vs_expected_pct": 1.18 }
  ],
  "difference_pct": -17.69 }
```

### 날씨 조건별 일 관광 소비 비교 (업종별)
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/analysis/spending/daily-condition` |
| 설명 | 위 입도객 비교와 같은 방법을 업종별 관광 소비에 적용. 그날 소비를 같은 연월·같은 요일의 다른 날 평균(기대값)과 비교해, 조건에 해당하는 날과 아닌 날의 차이(%p)를 냄. 금액이 작은 업종이 튀지 않게 `실제 합 ÷ 기대값 합 - 1`로 계산. 0원으로 채운 행(`is_filled`)은 제외. 기간 28일 이상 |
| 요청 파라미터 | `condition`(위와 같음), `visitor_type`(`내국인` 기본 / `외국인`), `industry_large`(업종 대분류로 좁히기, 선택), `start_date`(기본 2021-01-01, 데이터는 2018-01-01부터), `end_date`(기본 2025-12-31, 데이터는 2026-10-31까지), `station_id`(기본 184) |
| 응답 | `total`: 관광 총소비, `industries`: 업종(중분류)별, `difference_pct` 작은(많이 줄어든) 순. `reliable=false`: 해당 날 10일 미만 또는 하루 평균 1천만 원 미만 (외국인 업종에 많음) |
| 사용 테이블 | `datalab_tour_spending_industry_daily`, `weather_station_daily` |

```json
{ "condition": "rain", "description": "비 온 날 (강수 1mm 이상)", "visitor_type": "내국인", "station_id": 184,
  "start_date": "2021-01-01", "end_date": "2025-12-31",
  "total": { "industry_large": "전체", "industry_mid": "관광총소비", "hit_days": 453, "other_days": 1373,
             "avg_daily_krw": 8648568170, "hit_vs_expected_pct": -3.17, "other_vs_expected_pct": 1.03,
             "difference_pct": -4.2, "reliable": true },
  "industries": [
    { "industry_large": "운송업", "industry_mid": "수상운송", "hit_days": 452, "other_days": 1373, "avg_daily_krw": 27546227,
      "hit_vs_expected_pct": -37.42, "other_vs_expected_pct": 12.21, "difference_pct": -49.63, "reliable": true },
    "...",
    { "industry_large": "여가서비스업", "industry_mid": "문화서비스", "hit_days": 453, "other_days": 1373, "avg_daily_krw": 67673853,
      "hit_vs_expected_pct": 8.39, "other_vs_expected_pct": -2.73, "difference_pct": 11.12, "reliable": true }
  ] }
```

### 비의 양·연속 일수별 관광 소비 변화
| 항목 | 내용 |
|---|---|
| 담당 | 김경철 |
| Method / URL | `GET /api/analysis/spending/rain-profile` |
| 설명 | 비가 며칠째 이어지는 날인지(`by=streak`) 또는 그날 강수량 단계(`by=amount`)별로, 관광 소비가 기대값(같은 연월·같은 요일의 다른 날 평균)보다 몇 % 많은지/적은지. 값은 `실제 합 ÷ 기대값 합 - 1`. 연속 일수는 조회 시작 전 날씨까지 보고 셈. 기간 90일 이상 |
| 요청 파라미터 | `by`(`streak` 기본: 비 없음·1일째·2일째·3일째 이상 / `amount`: 비 없음·1~10·10~30·30~80·80mm 이상), `visitor_type`(`내국인` 기본 / `외국인`), `start_date`(기본 2021-01-01), `end_date`(기본 2025-12-31), `station_id`(기본 184) |
| 응답 | `levels`: 단계별 `total_pct`(관광 총소비), `outdoor_pct`·`indoor_pct`·`lodging_pct`(업종 묶음, 목록은 `groups`). 해당 날 30일 미만이면 `reliable=false` |
| 업종 묶음 | 야외: 수상운송·골프장·관광유원시설·레저용품쇼핑·캠핑장/펜션 / 실내: 문화서비스·대형쇼핑몰·면세점 / 숙박: 호텔·콘도·기타숙박 |
| 사용 테이블 | `datalab_tour_spending_industry_daily`, `weather_station_daily` |

```json
{ "by": "streak", "visitor_type": "내국인", "station_id": 184, "start_date": "2018-01-01", "end_date": "2026-10-31",
  "groups": { "야외": ["수상운송", "골프장", "관광유원시설", "레저용품쇼핑", "캠핑장/펜션"],
              "실내": ["문화서비스", "대형쇼핑몰", "면세점"], "숙박": ["호텔", "콘도", "기타숙박"] },
  "levels": [
    { "level": "0",  "label": "비 없음",       "day_count": 2432, "total_pct": 1.3,   "outdoor_pct": 5.79,   "indoor_pct": 0.34,  "lodging_pct": 1.0,   "reliable": true },
    { "level": "1",  "label": "비 1일째",      "day_count": 460,  "total_pct": -2.53, "outdoor_pct": -15.7,  "indoor_pct": 0.32,  "lodging_pct": -0.84, "reliable": true },
    { "level": "2",  "label": "비 2일째",      "day_count": 199,  "total_pct": -4.06, "outdoor_pct": -17.86, "indoor_pct": -0.31, "lodging_pct": -4.5,  "reliable": true },
    { "level": "3+", "label": "비 3일째 이상", "day_count": 135,  "total_pct": -8.73, "outdoor_pct": -23.96, "indoor_pct": -6.84, "lodging_pct": -8.3,  "reliable": true }
  ] }
```

### 분석 오류 응답
| 상황 | 코드 |
|---|---|
| 상관계수 기간이 24개월 미만, 일 비교 기간이 28일 미만, 일별 소비 조회가 366일 초과, `region_name`을 `card_sales` 외에 사용 | `422` |
| 없는 읍면동, 데이터가 없는 `visitor_type`·`category` 조합 | `404` |

### 일별 관광 소비와 날씨·입도객
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/analysis/spending/daily` |
| 설명 | 데이터랩 일별 관광 소비에 그날 날씨와 입도객을 날짜로 붙임. `spending_vs_expected_pct`: 같은 연월·같은 요일의 다른 날 평균 대비 몇 % 많은지/적은지 (주말·계절 효과 제거, 공휴일 효과는 남음). 한 번에 366일 이하 |
| 요청 파라미터 | `start_date`(기본 2025-01-01), `end_date`(기본 2025-12-31), `visitor_type`(`내국인`/`외국인`, 기본 외국인), `category`(기본 `관광총소비`, 또는 업종 중분류: `일반외식업`, `호텔`, `렌터카`, `면세점`, `골프장` 등), `station_id`(기본 184) |
| 사용 테이블 | `datalab_tour_spending_industry_daily`(2023-12-31까지만 읽음, `is_filled` 행 제외) + `datalab_tour_spending_daily_2024_2026`(2024-01 ~ 2026-10)를 읽을 때만 이어 붙임, `visitor_island_daily`, `weather_station_daily` |

```json
[{ "date": "2025-01-01", "weekday": "수", "spending_krw": 603019000, "spending_vs_expected_pct": 49.69, "total_visitors": 29373, "avg_temp_c": 7.3, "max_temp_c": 11.3, "rain_mm": 0.0, "max_gust_ms": 6.9 }]
```

### 날씨 조건별 일 관광 소비 비교 (소비 분류 하나)
| 항목 | 내용 |
|---|---|
| 담당 | 최글라라 |
| Method / URL | `GET /api/analysis/spending/category-condition` (업종 전체를 한 번에 보는 김경철 님 `/spending/daily-condition`과 다른 주소) |
| 설명 | 입도객 비교(`/visitors/daily-condition`)와 같은 방법을 일별 관광 소비에 적용. 조건에 해당하는 날과 아닌 날의 기대값 대비 차이(%) |
| 요청 파라미터 | `condition`(`rain`, `heavy_rain`, `strong_wind`, `heat`), `visitor_type`, `category`, `start_date`(기본 2021-01-01), `end_date`(기본 2025-12-31), `station_id` |
| 사용 테이블 | 위 일별 소비 테이블 2개, `weather_station_daily` |

> 결과 예시 (2018-01-01 ~ 2026-10-31, `difference_pct`): 내국인 관광총소비 비 −5.6 / 폭우 −10.3 / 강풍 −11.5 / 폭염 +4.3, 내국인 골프장 비 −29.6 / 강풍 −52.9, 외국인 렌터카 비 −17.2 / 폭우 −27.6, 외국인 면세점 강풍 +8.7. 외국인 골프장처럼 하루 금액이 작고 들쭉날쭉한 업종은 값이 크게 튀니 해석에 주의.

```json
{ "condition": "strong_wind", "description": "강풍 (최대 순간풍속 20m/s 이상)", "visitor_type": "내국인",
  "category": "관광총소비", "station_id": 184, "start_date": "2018-01-01", "end_date": "2026-10-31",
  "groups": [ { "group": "해당", "day_count": 105, "avg_spending_krw": 6831089352, "vs_expected_pct": -10.69 },
              { "group": "해당 안 됨", "day_count": 3121, "avg_spending_krw": 8169999592, "vs_expected_pct": 0.82 } ],
  "difference_pct": -11.51 }
```

## 입도객 (데이터: 홍미경, API: 최글라라)

> 코드: `backend/app/routers/visitors.py`

### 월별 입도객
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/visitors/monthly` |
| 설명 | 내국인·외국인·합계, 일평균, 외국인 비율(%), 전년 같은 달 대비(%) |
| 요청 파라미터 | `start`, `end` |
| 사용 테이블 | `visitor_island_monthly` (2016-01 ~ 2026-10) |

```json
[
  { "year_month": "2025-07", "season": "여름", "domestic_visitors": 1052976, "foreign_visitors": 259183,
    "total_visitors": 1312159, "daily_avg_visitors": 42327.7, "foreign_ratio_pct": 19.75, "yoy_change_pct": 7.82 }
]
```

### 일별 입도객
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/visitors/daily` |
| 설명 | 하루 단위 입도객. `is_interpolated=true`는 원본이 비어 앞뒤 값으로 채운 날. 한 번에 최대 366일 (넘으면 `422`) |
| 요청 파라미터 | `start_date`, `end_date` (`YYYY-MM-DD`, 기본 2025-01-01 ~ 2025-12-31) |
| 사용 테이블 | `visitor_island_daily` |

```json
[
  { "visit_date": "2025-08-01", "weekday": "금", "domestic_visitors": 40214, "foreign_visitors": 6582,
    "total_visitors": 46796, "is_interpolated": false }
]
```

### 달(1~12월)별 계절 패턴
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/visitors/by-month` |
| 설명 | 기간 안 같은 달끼리 평균한 일평균 입도객과 외국인 비율. 대시보드 계절 그래프용 |
| 요청 파라미터 | `start`, `end` |
| 사용 테이블 | `visitor_island_monthly` |

```json
[ { "month": 1, "years": 5, "avg_daily_visitors": 30392.2, "avg_foreign_ratio_pct": 4.85 } ]
```

## 지역: 읍면동·해수욕장·장소·연안 (데이터: 홍미경, API: 최글라라)

> 코드: `backend/app/routers/region.py`. 없는 읍면동·해수욕장 이름은 `404`

### 읍면동 43곳
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/region/list` |
| 설명 | 읍면동 기준표: 행정코드, 시군, 동/읍면, 연안 유형(연안 도시·연안 어촌·비연안), 날씨 관측소 |
| 요청 파라미터 | `sigungu`(선택: `제주시`, `서귀포시`) |
| 사용 테이블 | `region_weather_station`, `marine_region_coastal_type` |

```json
[ { "adm_cd": "5013025000", "sigungu": "서귀포시", "region_name": "대정읍", "region_type": "읍면", "coastal_type": "연안 어촌", "station_id": 185 } ]
```

### 해수욕장 시설 / 연간 이용객
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/region/beaches`, `GET /api/region/beaches/yearly` |
| 설명 | 해수욕장 12곳 시설(모래 면적, 화장실, 주차 등). 연간 이용객은 `is_missing`(자료 없음), `is_approx`(추정치) 표시 포함 |
| 요청 파라미터 | yearly: `start_year`, `end_year`(기본 2021~2025), `beach_name`(선택, 예: `협재`) |
| 사용 테이블 | `beach_info`, `beach_visitor_yearly` |

```json
[ { "year": 2021, "beach_name": "협재", "region_name": "한림읍", "visitors": 105252, "is_missing": false, "is_approx": false } ]
```

### 비짓제주 장소
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/region/places` |
| 설명 | 언급 많은 장소 순, 좌표 포함 (지도용). 공항·항구·여객터미널은 언급 수가 너무 커서 기본으로 뺌 |
| 요청 파라미터 | `region_name`(선택), `limit`(기본 20, 최대 500), `exclude_transport`(기본 `true`) |
| 사용 테이블 | `visitjeju_place` |

```json
[ { "place_name": "성산일출봉", "mention_count": 59, "sigungu": "서귀포시", "region_name": "성산읍", "lat": 33.4568699, "lon": 126.9399352, "road_address": null } ]
```

### 연안(해양관광) 방문자
| 항목 | 내용 |
|---|---|
| Method / URL | `GET /api/region/marine/monthly`, `GET /api/region/marine/yearly` |
| 설명 | monthly: 연안 유형별 월 방문자 (`visitor_group`: 제주 전체·연안 전체·연안 도시·연안 어촌·비연안·전국 연안). yearly: 읍면동별 연간 방문자, 기준연도는 **전년 12월 ~ 그해 11월** |
| 요청 파라미터 | monthly: `start`, `end`, `visitor_group`(선택) / yearly: `base_year`, `region_name`, `coastal_type` (모두 선택) |
| 사용 테이블 | `marine_visitor_monthly` (2018-12 ~ 2026-11), `marine_visitor_region_yearly` |

```json
[ { "year_month": "2025-08", "visitor_group": "제주 전체", "region_count": 43, "avg_visitors": 462635.0, "total_visitors": 19893305 } ]
```

## 렌터카 — 삭제됨 (2026-12-21)

> 렌터카 데이터는 화면에서 쓰지 않기로 해서 `GET /api/rentcar/monthly`와 DB 표 `rentcar_operation_monthly`를 함께 지웠습니다 (최글라라 동의).
> 표 삭제는 마이그레이션 `db/migrations/versions/0002_drop_rentcar.py`로 했고, 지우기 전 데이터 34줄(2023-01 ~ 2025-10)은 CSV로 백업해 두었습니다 (홍미경 PC `data/backup/`).

## AI 인사이트 (최글라라)

> 코드: `backend/app/routers/insights.py`, `backend/app/ai_client.py`
> **흐름:** DB 조회 → 분석 API가 계산한 **집계값만** 골라 프롬프트 작성 → 교육용 AI 서버(`POST /ai/generate`, 헤더 `X-Team-Token`) → JSON 정리 → 응답
> **프롬프트 규칙(팀 공통):** 첫 줄에 역할 / 원본 행 대신 집계값 / `{"summary", "risks", "actions"}` JSON 한 개로만 답하게 / JSON이 아니면 원문을 `summary`에 넣고 `parsed: false`
> **`preview=true`:** AI를 부르지 않고 집계값(`data`)과 프롬프트만 돌려줍니다. 프롬프트 점검, AI 서버가 꺼져 있을 때 사용
> **설정:** 레포 루트 `.env`에 `AI_TEAM_TOKEN=team?` (필수), `AI_BASE_URL`(필수, 주소는 디스코드에서 확인). 토큰은 브라우저 코드에 넣지 않습니다.

| API | 설명 | 요청 파라미터 |
|---|---|---|
| `GET /api/insights/weather-visitors` | 기간 전체: 비·폭우·강풍·폭염인 날 입도객 차이 + 날씨 지표 5개와 입도객의 상관계수(계절 효과 제거) 해설 | `start`, `end`, `preview` |
| `GET /api/insights/month` | 한 달: 그달 입도객·카드 매출·날씨가 같은 월 평균과 얼마나 달랐는지 해설 | `year_month`(필수), `preview` |
| `GET /api/insights/region` | 읍면동: 날씨에 따른 그 지역 카드 매출 변화, 매출이 가장 적었던·많았던 달 해설 | `region_name`(필수), `start`, `end`, `preview` |
| `GET /api/insights/ai-health` | AI 서버에 닿는지(`reachable`), 토큰이 설정됐는지(`token_set`) 확인. 서버 주소는 응답에 넣지 않음 | 없음 |

```json
{
  "topic": "month",
  "params": { "year_month": "2025-08" },
  "data": {
    "year_month": "2025-08", "compared_years": 5,
    "visitors": { "daily_avg": 42874.5, "vs_month_avg_pct": 9.6 },
    "weather": { "rain_mm": { "value": 101.5, "month_avg": 171.4 }, "heatwave_days": { "value": 9.0, "month_avg": 6.3 } },
    "card_sales_vs_month_avg_pct": -4.9
  },
  "prompt": "너는 제주 관광 데이터 분석가야. ...",
  "result": { "summary": "...", "risks": ["..."], "actions": ["..."], "parsed": true },
  "is_mock": false
}
```
(`data.weather`는 일부만 적음. `is_mock`: AI 서버가 아직 목업 응답(`[MOCK] ...`)을 주는지)

| 상황 | 코드 |
|---|---|
| 토큰이 없음, AI 서버가 꺼져 있음 (질문 전에 3초 안에 확인) | `503` |
| 답을 기다리다 끊김, 토큰 틀림(401), AI 서버 오류, 빈 답 | `502` |
| 위 오류의 `detail`은 모두 "지금은 AI 해설을 받을 수 없습니다. 잠시 후 다시 이용해 주세요." (이유는 서버 로그에만) | |
| 없는 연월·읍면동 | `404` |

## 계절별 관광 추이 (최글라라 · 대시보드 '언제 오나'·'어디 가나')

> 코드: `backend/app/routers/season_trend.py` (계산은 `services/season_*_service.py`, 조회는 `repositories/season_trend_repository.py`), 테스트 `backend/tests/test_season_trend.py` · `test_season_trend_service.py` (김경철 님 `season.py`의 `/api/visitors/season/*`·`/api/spending/season/*`와 다른 파일·주소)
> **공통 규칙:** 기간 2020-01 ~ 2026-10 (2026-12-21 팀 통일, 그 밖이면 `422`). 계절 = 3~5 / 6~8 / 9~11 / 12~2, **겨울은 12월이 속한 해**(`season_year`, 2024 겨울 = 2024.12~2025.02, 김경철 님 계절 API와 같은 기준). 계절 비교는 1일 평균(`per_day`). 최근 = 2023~2025, 코로나 = 2020-02 ~ 2022-12
> **`season` 파라미터:** `전체`(기본) | `봄` | `여름` | `가을` | `겨울`. 그 밖의 값은 `422`
> **흐름:** 대시보드 → FastAPI → 팀 DB 조회 → 계절 집계 → 화면. 백엔드가 꺼져 있으면 대시보드는 저장해 둔 응답(`api_example.js`)으로 그림

| API | 설명 | 요청 파라미터 | 사용 테이블 |
|---|---|---|---|
| `GET /api/season/summary` | 계절연도 × 계절 요약: `per_day`, `foreign_pct`, `share_pct`(그해 네 계절 중 비중, 진행 중인 해는 `null`), `vs_prev_pct`, `vs_2019_pct`, `is_partial` | `season` | `visitor_island_monthly` |
| `GET /api/season/when` | '언제 왐서' 화면: 고른 기간 안의 월별 입도객(`dom`·`fgn`)과 **그달 날씨(`temp` 평균기온 ℃ · `rain` 강수량 mm · `rain_days` 비 온 날, 관측소 4곳 평균, 2026-12-22)**, 계절 요약, 계절 평균 날씨. 화면은 월평균으로 보여 줌(하루 평균 안 씀) · 입도객 × 날씨 그래프·상관 r | `season`, `start`, `end` | `visitor_island_monthly`, `visitor_island_daily`, `weather_station_monthly` |
| `GET /api/season/where` | '어디 가나' 화면: 계절 검색 Top 10(기간 합계), 계절 특화도(`lift` = 그 계절 검색 비중 ÷ 1년 평균 비중, 4계절 합계 상위 60곳), 연령대별 Top 3, 관광지 유형 비중, 순위 변화, 읍면동 비중(`region.recent`·`pre`, 기간 첫해·마지막 해 `first`·`last`), 기간 안 석 달이 다 있는 계절연도 `span`, 첫해 순위 `rank_first`, 관광지 좌표 | `season`, `start`, `end` | `popular_spot_monthly`, `popular_spot`, `visitjeju_place`, `dim_month` |
| `GET /api/season/region` | 지도에서 고른 읍면동(행정동 경계로 동별로 누름): 제주 전체 검색 중 비중, 그 계절 인기 관광지 8곳, 유형 비중, 기간 안 그 계절 평균기온·월 강수량, **`monthly` = 달마다 이 지역 검색 비중 `share`(%) · 그 지역 `temp`·`rain` (관심 × 날씨 그래프, 2026-12-22)**, **`search_rank`·`region_count` = 읍면동 중 관심(검색 비중) 순위, `spots[].rank_all` = 관광지 제주 전체 순위**, **`arrivals` = 내비 도착 수·읍면동 43곳 중 순위, `center_spots` = 내비 동선 중심 관광지 Top 100에 든 이 동네 관광지(숙박·공항·항구·선착장·대형마트·면세점 제외, 그 계절에 없으면 `center_scope`='period'로 기간 전체), `monthly[].arrivals` = 달마다 내비 도착 수 (빈 동네 보강, 2026-12-22)** | `region_name`(필수), `season`, `start`, `end` | 위 + `dim_region`, `marine_region_coastal_type`, `weather_region_monthly`, `ijto_navigation_arrival_region_monthly`, `datalab_center_spot_monthly`, `visitjeju_place`(좌표 → 읍면동) |
| `GET /api/season/insight` · `/insight/when` · `/insight/where` | **언제 왐서·어디 감나 AI 인사이트 (2026-12-22 관광 기관 판단용으로 다시 씀):** 관광 기관(제주관광공사·제주도 관광 부서·관광협회) 담당자가 '언제·어디·누구에게·무엇을' 할지 정하도록, 고른 기간 안의 집계값만 근거 문장(`facts`, [번호] 붙임)으로 보내고 AI가 쓴 번호를 `result.basis`로 돌려줌(원본 행 X). 응답 `{ result: { summary, actions, basis, … }, is_mock, facts, evidence[{n, text, chart, label}], period{start, end, label, compare} }` — 누게 오맨·뭐에 쓰젠과 같은 모양(화면 드롭다운: 핵심 | 근거 데이터 | 기관 제안). when = 비수기(4계절 중 몫·순위·가장 붐비는 달 ÷ 한산한 달) · 기간 변화(기간 평균·처음 → 끝·외국인 비중) · 홍보 시기(달별 하루 평균) · 날씨 대응(날씨 나쁜 달), where = 지역 관심(읍면동 검색 비중 변화·상위 3곳 쏠림) · 홍보 소재(이 계절에만 뜨는 곳·검색 Top·유형·연령) · 실제 동선(중심 관광지)·소비(BC카드 지역, 관심 vs 소비) · 날씨 대응(날씨별 유형). 기간 밖 전년·2019 비교 없음, 코로나 = 2020-01~2023-12 | `question`(선택, 200자), `season`(봄·여름·가을·겨울·전체 또는 spring…), `start`, `end`, `preview`, (`/insight`만 `tab`) | 위 화면 API와 같음 |
| `GET /api/season/insight/part` | **'그래서' 자리의 AI 인사이트 (2026-12-23):** 화면 한 칸의 주제만, 고른 기간·계절·종합 비교·유형 조건으로 날씨와 관광이 함께 움직였는지 읽어 줌. 화면에서 버튼을 눌렀을 때만 부름. 응답 모양은 위와 같고 `evidence` 는 없음 | `part`(언제 왐서 mon·wx·plan / 어디 감나 spots·age·card·kind·wkind), `season`(봄·여름·가을·겨울), `compare`(기본 false), `kind`(wkind 만), `tone`(다시 묻기 조건 easy·todo·numbers), `start`·`end`, `preview` · 관계를 읽을 달(`data.months`)이 6달보다 적으면 AI를 부르지 않고 `result` = null · `data.plain` = AI 없이 상관 숫자로 만든 해석 (화면은 AI가 3초 안에 답하지 않거나 실패하면 이것을 보여 줌) · 답은 최대 1,000자 |
| `GET /api/season/offpeak` | **Q1 비수기가 깊어지나:** 연도별 가장 붐비는 달 ÷ 가장 한산한 달(`peak_low_ratio`), `winter_share_pct`, 2019 대비 `ratio_change` | `visitor_type`, `start_year`, `end_year` | `visitor_island_monthly` |
| ~~`GET /api/season/recovery`~~ | **삭제 (12-21):** 코로나 전 회복률 → 회의 결정으로 '기간 첫해 → 마지막 해' 비교로 바뀜. 자료 기간도 2020-01부터라 2019 기준을 쓸 수 없음 | | |
| `GET /api/season/region-change` | **Q7 관심이 늘어난·줄어든 지역:** 읍면동 검색 비중 변화 `change_pp`, `rising`·`falling`, 상위 3개 지역 비중. `compare=코로나 전`(기본) = 2019(겨울 2018) → 기간, `compare=기간 처음` = 기간 첫해 → 마지막 해(쓴 연도 `span`) | `season`, `limit`(기본 5), `start`, `end`, `compare` | `popular_spot_monthly`, `dim_month` |
| `GET /api/season/spots` | **Q9 계절마다 뜨는 관광지:** 기간 검색 Top + 계절 특화도 `lift`, 2019(겨울 2018) 순위 `rank_2019`, `is_new` | `season`, `age_group`, `limit`(기본 10), `start`, `end` | `popular_spot_monthly` |
| ~~`GET /api/season/attractions`~~ | **삭제 (12-21):** 유료관광지 입장객 → 아래 중심 관광지로 바꿈 (표 `datalab_paid_attraction_monthly`도 삭제, 마이그레이션 0004) | | |
| `GET /api/season/center-spots` | **실제로 가는 곳 (중심 관광지, 데이터랩 내비게이션 동선, 2020-01 ~ 2026-10):** 월별 상위 100곳의 연결 중심성을 계절로 묶어 기간 평균 상위 `top`, 기간 첫해 → 마지막 해 순위 변화 `rising`·`falling`(`rank_change` +면 오름), 계절연도별 1위 `yearly`(코로나 `is_covid`). 공항·항구·숙박은 뺌 | `season`, `limit`(기본 5, 최대 30), `start`, `end` | `datalab_center_spot_monthly` |
| `GET /api/season/spot` | **지도 기호를 누른 관광지 (2026-12-22):** 그 계절 검색 수·제주 전체 순위(`rank`/`spot_count`), 계절마다 순위 `by_season`, 연령대마다 순위 `by_age`, 계절연도마다 순위 `yearly`, 내비 동선 중심 관광지 평균 순위 `center`, 달마다 검색 수·동선 순위·그 지역 기온·강수량 `monthly`. 이름의 `/`·띄어쓰기는 무시하고 찾음 | `spot_name`(필수), `season`, `start`, `end` | `popular_spot(_monthly)`, `datalab_center_spot_monthly`, `weather_region_monthly` |
| `GET /api/season/correlation` | **날씨와 입도객의 상관관계 (2026-12-22):** 전체 입도객 × 날씨의 상관계수를 **계절마다 그 계절 달만으로** 계산(`by_season`). 4계절 공통 날씨는 기간 안 모든 달로 낸 `전체`(종합)도 있음. 공통 7가지(평균기온·강수량·비 온 날·평균 풍속·최대 순간풍속·습도·일조시간) + 여름(폭염일·열대야·장마 일수) + 겨울(영하인 날 = 하루 최저기온 0℃ 미만, 체감 영하인 날 = 하루 최저체감온도 0℃ 미만 · 제주 184 · 2020-12부터 · 마이그레이션 0006 적용 뒤 나옴, 가장 추운 날 기온) + 봄·가을(일교차), 관측소 4곳 평균. `raw` 그대로, `same_month` 같은 달(다른 해) 평균과의 차이끼리, `chance` 우연 수준(1.96÷√달 수), `n` 달 수. 6달 미만이면 null. 한파일(최저 -12℃ 이하)은 제주에 하루도 없어 넣지 않음. 상관은 원인을 뜻하지 않음 | `start`, `end` | `visitor_island_monthly`, `weather_station_monthly`, `weather_station_daily`, `weather_monsoon`, `weather_coldwave_daily` |
| `GET /api/season/card-region` | **실제 소비 지역 (BC카드 읍면동 매출, 2020~):** 기간 계절 평균 매출 Top `top`(억 원·비중·주 업종, 공항 `is_airport`), 같은 계절연도 검색 비중 순위 `search_rank`와 차이 `gap`(검색 순위 − 카드 순위, +면 관심보다 돈을 더 씀), 첫해 → 마지막 해 `rising`·`falling`(첫해 10억 원 이상), 업종 비중 `industries`, 계절연도별 합계 `yearly` (2026-12-21 추가) | `season`, `consumer_type`(내국인 관광객·도민), `limit`(기본 5), `start`, `end` | `card_region_industry_sales`, `popular_spot_monthly` |
| `GET /api/season/weather-impact` | **Q11 날씨 충격:** 비(1mm↑)·큰비(30mm↑)·강풍(20m/s↑)·폭염(33℃↑) 날 입도객이 같은 연·월·요일 평균보다 몇 % (`vs_expected_pct`). 코로나 구간 제외, 관측소 4곳 | `season`, `visitor_type` | `visitor_island_daily`, `weather_station_daily` |
| `GET /api/season/weather-kind` | **Q12 날씨 × 관광지 유형:** 12개월 날씨와 유형별 검색 비중, 한 단계 오를 때 변화 `per_step_pp`, 계절 패턴 `r_season`, 계절 효과 뺀 `r_dev`, 설명 `summary` | `weather`(`avg_temp_c`·`rain_mm`·`max_gust_ms`), `age_group` | `weather_station_monthly`, `popular_spot_monthly` |

```json
// GET /api/season/summary?season=여름 (한 행)
{ "season_year": 2025, "season": "여름", "per_day": 41753, "foreign_pct": 19.1, "share_pct": 28.0,
  "vs_prev_pct": 3.7, "vs_2019_pct": -4.9, "is_partial": false }

// GET /api/season/region?region_name=애월읍&season=여름
{ "region_name": "애월읍", "sigungu": "제주시", "coastal_type": "연안 어촌", "season": "여름",
  "search_share_pct": 10.0, "search_share_2019_pct": 6.1,
  "spots": [{ "name": "곽지해수욕장", "kind": "해변·바다", "search": 30592, "rank_in_region": 1 }],
  "kind_share": { "테마·실내": 60.0, "해변·바다": 40.0 },
  "weather": { "avg_temp_c": 27.1, "rain_mm": 160 } }
```
- 인기관광지는 **검색 수** 기준(월별 연령대별 Top 30)이라 실제 방문객 수가 아닙니다.
- 관광지 유형(`kind`)은 원본에 없어 이름 규칙으로 나눈 임시 분류입니다.
- **계절 API(`/api/season/*`)는 `start`·`end`(대시보드 기간 달력, 2026-12-17 홍미경)를 받습니다.** 2026-12-21부터 아무 달이나 받고 (화면은 기간 달력에서 고른 날짜의 달을 그대로 보냄) **기간 안의 달만** 계산합니다(9월만 주면 9월만, 계절 요약의 `is_partial`=기간 안에 석 달이 다 없음). 전년 대비도 기간 안끼리, 코로나 전(2019) 비교만 기간 밖 기준. 안 주면 최근 3년(2023-03 ~ 2026-02). `recent`가 그 기간의 [첫 계절연도, 끝 계절연도]입니다.
- **어디 가나 화면은 2026-12-17 1차 회의 결정으로 '코로나 전' 대신 '기간 첫해 → 마지막 해'를 비교**합니다 (`where`의 `span`·`rank_first`·`region.first/last`, `region-change?compare=기간 처음`). 코로나는 추이 그래프에 '코로나로 감소'로만 표시합니다. `compare`를 안 주면 예전과 같이 2019(겨울 2018) 기준.
- (12-21 이전 기록) 언제 오나 쪽(`summary`·`recovery`)의 코로나 전 비교 기준은 **봄·여름·가을 2019, 겨울 2018 겨울**(2019 겨울 = 2019.12~2020.02에 코로나 시작이 섞여서). `vs_2019_pct` 이름은 그대로지만 겨울 값은 2018 겨울 기준. `offpeak`은 달력 연도 2019, `recovery`는 계절마다 `base_season_year`를 함께 줌. 설계 근거: `docs/members/최글라라/계절대시보드_v3_설계.md`
- `weather-kind`의 `r_dev`가 0에 가깝거나 `r_season`과 방향이 반대면 날씨보다 계절(휴가철)이 겹친 결과로 봄
- 없는 읍면동은 `404`, AI 토큰이 없으면 `/insight`가 `503` (위 AI 인사이트 오류표와 같음)

## 예측 (홍미경)

### 다음 3개월 입도객 예측 (달별 · 정확도 %)
| 항목 | 내용 |
|---|---|
| 담당 | 홍미경 (`backend/app/routers/forecast.py` → `services/forecast_service.py` · `forecast_methods.py` · 날씨 `forecast_weather.py` · `app/kma_client.py`, 테스트 `backend/tests/test_forecast.py`) |
| Method / URL | `GET /api/forecast/visitors` |
| 설명 | **오늘 기준 다음 달부터 3개월**(`target_months`) 입도객을 전체·내국인·외국인으로 **달별** 예측. 달마다 정확도(%)와 80% 범위. 입도객 통계가 2개월쯤 늦게 나와 DB 마지막 달(`base_month`) 뒤 ~ 이번 달은 `pending_months`(통계 발표 전, 예측값)로 따로 줌. 부를 때마다 DB 최신 자료·오늘 날짜로 다시 계산 |
| 요청 파라미터 | `ahead` (1~3, 기본 3): 오늘 기준 몇 개월 뒤까지. 기간 달력(`start`·`end`)과는 상관없음. 마지막 자료에서 6개월 넘게 지나면 `503` (새 자료 적재 필요) |
| 사용 테이블 | `visitor_island_monthly`, `weather_station_monthly`(읽기만) |
| 외부 API | 기상청 ASOS 일자료 (공공데이터포털, 키 `.env`의 `DATA_GO_KR_KEY`) — 이미 시작된 달의 실제 날씨. 키가 없거나 실패하면 `observed`만 비고 예측은 그대로 |
| 화면 | 메인 히어로의 **[다음 3개월 예측]** 버튼 → 예측 상자 (`frontend/jeju-dashboard/assets/js/forecast.js`) |

```json
// GET /api/forecast/visitors (items 중 하나, months 중 하나, backtest는 12개 중 하나만)
{ "base_month": "2026-10", "today": "2026-12-22",
  "target_months": ["2027-01", "2027-02", "2027-03"], "pending_months": ["2026-11", "2026-12"],
  "items": [{ "visitor_type": "전체", "method": "Holt-Winters 시계열 모델 + 지난달 증가율 평균",
              "months": [{ "year_month": "2026-11", "months_ahead": 1, "months_from_now": -1, "pending": true, "season": "가을",
                           "predicted": 1127438, "low": 1057537, "high": 1197339, "band_pct": 6.2,
                           "accuracy_pct": 95.9, "backtest_mape_pct": 4.1,
                           "last_year_actual": 1203790, "yoy_pct": -6.3,
                           "backtest": [{ "year_month": "2026-10", "actual": 1260000, "predicted": 1252000, "error_pct": -0.7 }] }] }],
  "note": "통계로 계산한 예측값입니다. 실제 자료가 아닙니다. ...",
  "weather": { "months": [{ "year_month": "2026-11",
      "normal":   { "temp_c": 14.2, "rain_mm": 72, "rain_days": 8.3, "max_gust_ms": 28.8, "heatwave_days": 0.0, "years": "2016–2025" },
      "observed": { "temp_c": 14.1, "rain_mm": 174.0, "rain_days": 16.8, "max_gust_ms": 40.7, "heatwave_days": 0.0,
                    "days": 30, "days_in_month": 30, "complete": true, "until": "2026-11-30" },
      "outlook": null,
      "scenarios": [{ "condition": "rainy", "label": "비 온 날이 많은 달 (같은 달 평균보다 3일 이상 많음)", "short": "비 온 날 많음",
                      "effect_pct": -1.8, "effect_months": 7, "chance": "10년 중 1번", "chance_pct": 10, "predicted": 1107144 }],
      "happened": ["rainy", "strong_wind"], "adjusted": 1107144 }],
    "effect_basis": "2024-01 ~ 2026-10 (34개월, 코로나 뒤)", "outlook_issued": null, "note": "..." } }
```
- **정확도(`accuracy_pct`) = 100 − 평균 오차.** k개월 뒤 정확도는 최근 12개월의 각 달을 **k개월 전 시점까지의 자료만** 보고 예측해 본 평균 오차로 잽니다 → 멀리 볼수록 낮아짐
  (2026-12-22, 마지막 자료에서 1~5개월 뒤: 전체 95.9 · 94.1 · **93.8 · 92.8 · 91.5%**, 내국인 94.8 · 91.3 · **89.6 · 88.1 · 85.1%**, 외국인 93.3 · 92.2 · **92.5 · 92.0 · 89.7%** — 굵은 글씨가 지금 카드 1·2·3월)
- **오늘 기준 (2026-12-22 변경):** 예전엔 'DB 마지막 달 뒤 3개월'이라 오늘(12월) 보면 11월·12월이 카드에 나왔음 → 카드는 오늘 기준 다음 달부터 3개월, 그 사이 달은 `pending`.
  카드 달은 마지막 자료에서 3~5개월 뒤라 24개월 시험을 3~5개월 앞으로 다시 함 (평균 오차): 전체 hw+g1 **9.7%** (g1 10.9 · hw 10.1), 내국인 g1 10.5% (hw+g1 10.3 · 가운데 값 10.4 — 0.2%p 차이라 유지),
  외국인 가운데 값 28.7% vs g1 23.9% 지만 최근 12개월은 가운데 값 **8.6%** < g1 9.1% (아래 \* 와 같은 이유로 유지) → **방법은 바꾸지 않음**
- `low`~`high` = 그 시험 오차의 80%가 들어가는 폭 ("10번 중 8번은 이 안"), `yoy_pct` = 작년 같은 달 대비
- **방법 고른 근거 (2026-12-22 정확도 높이기):** 한 해만 시험하면 그해에만 잘 맞는 방법을 고를 수 있어서 **24개월(2024-11 ~ 2026-10)**을 시험.
  각 달을 1·2·3개월 전 시점까지의 자료만 보고 예측해 실제와 비교한 평균 오차 (1·2·3개월 뒤 평균)

  | 방법 | 전체 | 내국인 | 외국인 |
  |---|---|---|---|
  | 작년 같은 달 × 최근 3개월 증가율 (이전 내국인·외국인) | 8.7% | 8.5% | 18.1% |
  | **작년 같은 달 × 지난달 증가율** | 7.2% | **7.2%** | 14.7%* |
  | Holt-Winters (2023-01부터 학습, 이전 전체) | 7.6% | 9.4% | 31.7% |
  | **Holt-Winters + 지난달 증가율 평균** | **6.9%** | 7.5% | 19.4% |
  | **세 방법 중 가운데 값** | 7.6% | 7.4% | **16.9%** |

  \* 외국인만 예외: '지난달 증가율'은 2024~25 단체관광 회복기(한 번뿐인 급회복)에 덜 틀렸지만 최근 12개월은 더 틀려(8.7% vs 가운데 값 7.3%) 가운데 값을 고름
  → 전체 = Holt-Winters + 지난달 증가율 평균, 내국인 = 작년 같은 달 × 지난달 증가율, 외국인 = 세 방법(Holt-Winters · 지난달 증가율 · 최근 3개월 증가율) 중 가운데 값
- 시험해 보고 뺀 것: **설·추석 연휴가 다른 달로 옮겨 가는 효과 보정** (해마다 효과가 달라 오히려 오차가 커짐), **전체 = 내국인 예측 + 외국인 예측** (전체를 따로 예측하는 쪽이 더 정확)
- 2월 일수 차이를 없애려고 하루 평균으로 계산한 뒤 그 달 일수를 곱함. Holt-Winters는 코로나 기간을 빼려고 2023-01부터 학습
- 외부 라이브러리 없이 Python 기본 기능만 사용. 자료가 부족하면 `503`
- 화면에는 반드시 **'예측'** 표시와 함께 실제 값과 구분해서 보여 줄 것
- **날씨 (`weather`, 2026-12-22)** — 예측값은 바꾸지 않고 옆에 참고로 붙임 (`services/forecast_weather.py`)
  - `normal` 평년 = `weather_station_monthly` 최근 10년 같은 달 평균 (관측소 4곳 평균, 순간풍속은 4곳 중 최대 — Q11과 같은 묶음)
  - `months` 는 `pending_months` + `target_months` 순서 (통계 발표 전 달도 실제 날씨를 붙임)
  - `observed` 이미 시작된 달의 실제 날씨 = 기상청 ASOS API (어제까지, `complete`=그 달이 끝났는지). 6시간 캐시.
    DB와 2025-01 · 2026-08 · 2026-10 × 관측소 4곳을 비교해 평균기온·강수량·강수일·순간풍속·폭염일 **모두 같음** 확인
  - `outlook` 기상청 3개월 전망 — API가 없어(PDF만, 공공데이터포털·기상청 API허브 모두 확인) `backend/app/kma_outlook.json`에 손으로 적음. 비어 있으면 화면에서 그 줄을 숨김
    우리 자료로 전망을 계산해 보기도 함 (2021~2026 59개월, 낮음·비슷·높음 맞히기): 강수는 어떤 방법도 25~29%로 아무렇게나 찍는 것보다 못하고,
    기온은 '지난달 흐름 따라가기' 34~46%로 조금 나았지만 달 수가 적고 1개월 앞보다 2개월 앞이 더 잘 맞는 등 믿기 어려워 **쓰지 않음**
  - `scenarios` 그 날씨가 오면 전체 예측 × (1 + `effect_pct`/100). 판정 기준은 Q11 `/api/season/weather-impact`와 같음.
    `effect_pct` = 2024-01 이후 그 날씨였던 달 − 아닌 달 (같은 달 평균 대비 1일 입도객 %). 비 많은 달 −1.8%(7달), 강풍 −1.4%(16달), 폭염 +0.4%(8달)
    그 날씨였던 달이 3달 미만이거나, 최근 10년 같은 달 중 한 번도 없거나 **절반 넘게** 그랬으면(겨울 강풍처럼 그 달의 보통) 뺌
  - `happened`·`adjusted` 다 끝난 달: 실제로 일어난 날씨와, 그중 시나리오에 있는 효과를 곱한 전체 예측
  - 효과가 1~2%라 80% 범위 안 → 화면에는 '참고' 시나리오로만 보여 줌

## 기관 브리핑 (홍미경, 2026-12-23)

### 다음 3개월 홍보 · 분산 계획 요약 (관광공사 · 도 관광 부서용)

| 항목 | 내용 |
|---|---|
| 기능 이름 | 기관 브리핑 (화면 `briefing.html`, 상단 바 '기관 브리핑' 버튼) |
| Method · URL | `GET /api/briefing` |
| 요청 값 | 없음 (오늘 기준 다음 3개월) |
| 층 구조 | `routers/briefing.py` → `services/briefing_service.py` (계산) → `repositories/visitor_repository` · `weather_repository` (ORM). 예측은 `forecast_service` 그대로 |
| 응답 | `months[]`: 달별 예측 입도객 · 하루 평균 · **평소(최근 3년 하루 평균) 대비 붐빔 %** · 단계(붐빔 +5% 이상 / 보통 / 한산 −5% 이하) · 평년 날씨 위험(`wind` 강풍 순간풍속 30m/s 이상 · `rain` 비 온 날 12일 이상 · `heat` 폭염 2일 이상 · `cold` 평균기온 8℃ 이하) · 행사 적합도 |
| | `festival_calendar[12]`: 1~12월 관광객 %(1년 하루 평균 대비) · 비 온 날 · 기온 → `outdoor`(야외 추천: 관광객 적음 + 비 온 날 11.5일 미만 · 10~25℃ · 폭염 1일 미만) / `indoor`(실내 · 야간: 관광객 적지만 날씨가 맞지 않음) / `busy`(이미 붐빔) |
| | `festival_pick`: 다음 3개월 중 추천 달 (야외 > 실내, 같으면 관광객 적은 달) · `peak`: 그 뒤 처음 오는 성수기(+3% 이상)와 분산 안내 준비를 마칠 달(2개월 전) |
| | `foreign` (④, 12-23): 달별 외국인 예측 · 하루 평균 · 전체 중 % + 같은 달(최근 3년) 국적 상위 4 → `languages` 안내 언어 비중(예측 인원 가중, '기타' 국가는 영어) |
| | `weekdays` (⑤): 같은 달(최근 3년, 채운 날 제외) 요일별 하루 평균 대비 % · 달마다 가장 붐비는 / 한산한 요일 · `weekend_gap_pct`(금 · 토 · 일 − 월 ~ 목) |
| | `night` (⑥): 달별 야간 방문객 1년 평균 대비 % · 관광객(외지인) 소비 중 야간 % · 최근 기간 야간 방문 많은 동네(내국인 · 외국인 3곳) · 야간 인기 장소 5곳(숙박 제외). 읽기: `repositories/briefing_repository.py`, 계산: `services/briefing_extra.py`, 모델 `models/night.py` · `VisitorIslandDaily` |
| | `crowd` (⑦ 몰릴 곳, 12-23): **한국관광공사 관광지 집중률 예측 API**(`tour_client.py`, 키 `DATA_GO_KR_KEY`)의 앞으로 30일 날짜별 집중률(관광지마다 가장 붐빌 때 = 100) 중, 같은 달(최근 3년) 관광객(외지인) 검색이 많은 인기관광지(`datalab_popular_spot_monthly`, 숙박 · 교통 · 면세점 제외 40곳)만 → `spots`(평균 집중률 상위 6곳 · 80 이상인 날 수 · 최고 날짜 · 날짜별 값), `months`(다음 3개월 중 예측 기간과 겹치는 달의 몰릴 곳 3곳). 이름은 덧붙임(`[유네스코 …]`, `(… 국가지질공원)`) · 띄어쓰기를 빼고 맞춤. API 실패 · 키 없음이면 `null` (3초 · 6시간 캐시 · 실패 10분 기억) |
| 주의 | 한산한 달 = 비수기 홍보, 붐비는 달 = 분산 안내의 판단 근거 (평소 대비 붐빔 %). 현장 인력 수는 계산하지 않음. 기상청 API는 부르지 않음 (평년 날씨만). 관광공사 집중률 API 첫 호출은 약 1초, 그 뒤 6시간은 캐시 |
| 테스트 | `backend/tests/test_briefing.py` (가짜 자료로 계산 규칙 + 이름 맞추기 · 집중률 · API 실패 캐시 + 팀 DB API 2개, API 테스트는 관광공사 API를 부르지 않음) |

### ② 선택한 달 살펴보기 (1~12월 자세히)

| 항목 | 내용 |
|---|---|
| 기능 이름 | 브리핑 ①에서 달을 누르면 오른쪽 ②가 그 달로 바뀜 — 탭 [행사 적기 · 누가 오나 · 뜨는 관광지 · 날씨 달력] |
| Method · URL | `GET /api/briefing/months` |
| 요청 값 | 없음 (12달을 한 번에 → 화면은 받아 두고 누를 때 바로 바꿈) |
| 응답 | `months[12]`: `who`(최근 3년 같은 달 내국인 목적 상위 5 · 형태, 연령대, 거주 시도 상위 5 — 비중과 1년 비중과의 차이 %p / 외국인 국적 상위 5 비중 — 2019 비교 없음), `spots`(관광객(외지인) 내비 검색 상위 10곳 · 1년 평균보다 그 달에 더 찾는 정도 %), `weather`(최근 10년 관측소 4곳 상순 · 중순 · 하순별 비 0.1mm 이상 · 강풍 순간 20m/s 이상 · 폭염 33℃ 이상 날 비율과 평균기온), `weather_best`(셋의 합이 가장 낮은 순 = 행사 날짜 후보) |
| 사용 테이블 | `ijto_domestic_visitor_purpose_monthly` · `ijto_domestic_visitor_type_monthly` · `ijto_visitor_gender_age_monthly` · `ijto_visitor_origin_sigungu_monthly` · `ijto_foreign_visitor_country_monthly` · `datalab_popular_spot_monthly` · `weather_station_daily` (모두 읽기만, ORM) |
| 층 구조 | `routers/briefing.py` → `repositories/briefing_repository.py` (`*_by_month`: 달 01~12로 묶어 합계, `weather_tendays`) → `services/briefing_extra.py` (`month_details`: 비중 · 차이 계산) |
| 주의 | `models/weather.py` 의 `WeatherStationDaily` 는 #28(최글라라)에도 같은 이름으로 있음 → 병합할 때 열을 합침. 응답 약 0.1초 |
| 테스트 | `backend/tests/test_briefing.py` (비중 차이 · 국적 · 관광지 · 상중하순 · 모양 + 팀 DB API 1개) |

## 양식

### (기능 이름)
| 항목 | 내용 |
|---|---|
| 담당 | |
| Method / URL | `GET /api/...` |
| 설명 | |
| 요청 파라미터 | `year_month` (예: `2025-08`), `region_name` (예: `노형동`) |
| 응답 예시 | 아래 참고 |
| 사용 테이블 | |

```json
{
  "year_month": "2025-08",
  "region_name": "노형동"
}
```
