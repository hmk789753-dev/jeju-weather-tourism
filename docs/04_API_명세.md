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

> 날씨 숫자 단위: 기온 ℃, 강수 mm, 바람 m/s, 습도 %, 일조 시간, 일수는 일.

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
| 담당 | 최글라라 |
| Method / URL | `GET /api/analysis/correlation` |
| 설명 | `r_raw`: 그대로 비교한 상관계수(계절 효과 섞임), `r_seasonal_adjusted`: 같은 월 평균 대비 편차끼리의 상관계수(날씨 영향 판단에 사용), `interpretation`: 한 줄 해석. 기간 24개월 이상 필요 |
| 요청 파라미터 | `weather`(`rain_mm`, `rain_days`, `avg_temp_c`, `heatwave_days`, `tropical_night_days`, `max_gust_ms`, `discomfort_index`), `target`(`visitors`, `domestic_visitors`, `foreign_visitors`, `card_sales`), `start`, `end`, `region_name`(`card_sales`일 때만) |
| 사용 테이블 | `visitor_island_monthly`, `weather_station_monthly` / `card_region_industry_sales`, `weather_region_monthly` |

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

### 분석 오류 응답
| 상황 | 코드 |
|---|---|
| 상관계수 기간이 24개월 미만, 일 비교 기간이 28일 미만, `region_name`을 `card_sales` 외에 사용 | `422` |
| 없는 읍면동 | `404` |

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
