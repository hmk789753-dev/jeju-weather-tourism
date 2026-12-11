# ERD

> 초안 (2026-12-10, choi). 2026-12-10 기준 `jeju_db`에 실제로 올라온 테이블로 그렸습니다. 회의에서 관계를 확정해 주세요.

## 연결 원칙
- 모든 테이블은 **`year_month`(연월)** 와 **`region_name`(읍면동)** 으로 연결한다.
- 제주 전체 단위 테이블(입도객 등)은 `year_month`로만 연결한다.
- 연 단위 테이블(해수욕장)은 `year`로 연결한다.
- 기간 집계 테이블(`year_month_start ~ year_month_end`)은 월별 연결 대상에서 제외하고 순위 참고용으로 쓴다.

## 관계도

```mermaid
erDiagram
    weather_station ||--o{ region_weather_station : "가장 가까운 관측소"
    weather_station ||--o{ weather_station_monthly : ""
    weather_station ||--o{ weather_station_daily : ""
    weather_station ||--o{ weather_monsoon : ""
    region_weather_station ||--o{ weather_region_monthly : "adm_cd"

    weather_region_monthly }o--o{ card_region_industry_sales : "year_month + region_name"
    weather_region_monthly }o--o{ datalab_night_visitor_region : "region_name (기간 집계)"
    weather_region_monthly }o--o{ datalab_night_spending_region : "region_name (기간 집계)"
    weather_region_monthly }o--o{ beach_info : "region_name"
    weather_region_monthly }o--o{ visitjeju_place : "region_name"

    weather_station_monthly }o--o{ visitor_island_monthly : "year_month"
    weather_station_daily }o--o{ visitor_island_daily : "obs_date = visit_date"
    weather_station_monthly }o--o{ bccard_industry_spending_monthly : "year_month"
    weather_station_monthly }o--o{ datalab_night_visitor_monthly : "year_month"
    weather_station_monthly }o--o{ datalab_night_spending_ratio_monthly : "year_month"
    weather_station_monthly }o--o{ datalab_tour_spending_monthly : "year_month"
    beach_info ||--o{ beach_visitor_yearly : "beach_name"

    weather_station {
        int station_id PK
        text station_name
    }
    region_weather_station {
        varchar adm_cd PK
        text region_name
        int station_id FK
    }
    weather_region_monthly {
        text year_month PK
        varchar adm_cd PK
        text region_name
        int station_id
        numeric avg_temp_c
        numeric rain_mm
        smallint heatwave_days
        numeric discomfort_index
    }
    weather_station_monthly {
        int station_id PK
        text year_month PK
    }
    weather_station_daily {
        int station_id PK
        date obs_date PK
        text year_month
    }
    weather_monsoon {
        int station_id PK
        smallint year PK
    }
    card_region_industry_sales {
        int id PK
        text year_month
        text consumer_type
        text region_name
        text industry_name
        bigint sales_krw
    }
    visitor_island_monthly {
        text year_month PK
        int total_visitors
    }
    visitor_island_daily {
        date visit_date PK
        text year_month
        int total_visitors
    }
    bccard_industry_spending_monthly {
        text year_month
        text consumer_type
        text industry_name
    }
    datalab_night_visitor_monthly {
        text year_month
        text visitor_type
    }
    datalab_night_spending_ratio_monthly {
        text year_month
        text visitor_type
    }
    datalab_tour_spending_monthly {
        text year_month
        text visitor_type
    }
    datalab_night_visitor_region {
        text year_month_start
        text year_month_end
        text region_name
    }
    datalab_night_spending_region {
        text year_month_start
        text year_month_end
        text region_name
    }
    beach_info {
        text beach_name PK
        text region_name
    }
    beach_visitor_yearly {
        smallint year
        text beach_name
        int visitors
    }
    visitjeju_place {
        text place_name
        text region_name
        float lat
        float lon
    }
```

> `PK` 표시는 현재 DB에 실제로 걸린 기본키 기준이 아니라 "이 조합이 한 행을 구분한다"는 설계 의도입니다. 팀원 테이블은 컬럼 일부만 적었습니다.

## 키 점검 결과 (2026-12-10)
| 항목 | 결과 |
|---|---|
| `year_month` 형식 | 모든 테이블 `YYYY-MM` ✅ |
| `region_name` | 카드 매출·야간관광·해수욕장 모두 날씨 43개 읍면동과 일치 ✅ |
| `visitjeju_place.region_name` | 3,255건 중 25건 빈칸 ⚠️ |
| `card_region_industry_sales` | 같은 연월·구분·읍면동·업종에 여러 행 (원본 그대로) ⚠️ 집계 후 연결 필요 |

## 정할 것
- [ ] 기준표 `dim_region`(43개 읍면동), `dim_month`(연월)를 만들어 외래키로 묶을지
- [ ] 기간 집계 테이블(datalab_*_region, *_rank)을 분석에 쓸지
- [ ] 관광지 입장객, 읍면동 방문객 테이블 추가 여부
