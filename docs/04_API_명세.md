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
