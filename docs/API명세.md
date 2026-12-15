# API 명세: 날씨 (최글라라)

> 팀 명세 파일(`docs/04_API_명세.md`)로 합칠 때 아래 "날씨" 절을 그대로 옮겨 붙이면 됩니다.
> 공통: 기간 파라미터 `start`·`end`(`YYYY-MM`, 둘 다 포함)를 안 주면 `2021-01 ~ 2025-12`가 기본값입니다 (`backend/app/common.py`).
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
