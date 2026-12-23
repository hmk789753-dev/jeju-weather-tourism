# ERD

> 팀 ERD (2026-12-15, 최글라라). `jeju_db`에 있던 테이블 28개를 기준으로 설계하고, 키와 연결 값을 DB에서 직접 점검했습니다.
> **2026-12-15 팀 DB에 적용 완료:** 기준표 2개(`dim_month`, `dim_region`) 생성, 자료형 통일, 기본키 12개·외래키 25개 추가 → 테이블 30개 모두 기본키 있음.
> 같은 날 정리: 옛 읍면동 테이블 2개(`region_weather_station`, `marine_region_coastal_type`)도 `dim_region`에 연결 → **외래키 총 27개**.
> **2026-12-16 추가:** 데이터랩 일별 관광 소비 테이블 6개(2018~2023 김경철 3개, 2024~2026 최글라라 3개) 반영 → 테이블 36개 모두 기본키 있음, **외래키 총 33개**.
> **2026-12-16 오후 추가:** 제주관광빅데이터플랫폼 자료 21개 테이블(`ijto_*` 20개, `skt_floating_population_monthly`) 신설. 모두 `dim_month`, 읍면동이 있는 3개는 `dim_region`에도 연결 → **테이블 57개 모두 기본키 있음, 외래키 총 57개**.
> 같은 날 11:14 홍미경이 인기관광지 테이블 2개(`popular_spot`, `popular_spot_monthly`)를 올림 (`dim_month`·`dim_region`·`popular_spot` 외래키 6개) → **현재 테이블 59개, 외래키 63개** (2026-12-16 DB에서 확인). 이 2개의 관계도·분류는 2026-12-23에 넣음.
> **2026-12-17 추가 (최글라라):** 한국관광 데이터랩 인기관광지 테이블 2개(`datalab_popular_spot_monthly` 32,100행 2018-01~2026-11, `datalab_paid_attraction_monthly` 7,527행 2018-01~2025-12 → **2026-12-21 삭제**) 적재. 둘 다 `dim_month` 외래키 1개씩 → **테이블 61개 모두 기본키 있음, 외래키 총 65개** (2026-12-17 DB에서 확인).
> **2026-12-21 삭제 (홍미경, 최글라라 동의):** 렌터카 표 `rentcar_operation_monthly`를 쓰지 않기로 해서 마이그레이션 `0002_drop_rentcar`로 지움 → **테이블 60개, 외래키 64개**. 아래 본문의 렌터카 언급은 당시 기록입니다.
> **2026-12-21 ~ 22 (마이그레이션 0003 · 0004):** 김경철 `0003_region_gender_age` — 읍면동 성·연령 구성비 표 2개(`datalab_region_gender_age_visitor_share`, `..._spending_share`, 외래키 3개씩). 최글라라 `0004_existing_tables` — 이미 팀 DB에 있던 표 6개(`datalab_center_spot_monthly` 중심 관광지, `datalab_foreign_*` 외국인 방문·소비 5개)를 기록에 넣고, 중심 관광지로 바꾸며 지운 `datalab_paid_attraction_monthly`를 기록에서도 삭제 → **표 67개, 외래키 70개** (2026-12-22 DB에서 확인, Alembic 기록표 `alembic_version` 제외). `check_baseline.py`로 팀 DB와 차이 0.
> **2026-12-22 ~ 23 (마이그레이션 0005 · 0006):** 김경철 `0005_industry_demand` — 업종별 성·연령 소비 구성비(`datalab_industry_gender_age_spending_share`)와 관광수요 지수 2개(`datalab_demand_index_monthly`, `datalab_demand_indicator_monthly`), 외래키 1개씩. 최글라라 `0006_weather_coldwave` — 한파 날짜별 표 `weather_coldwave_daily`, 외래키 2개 → **표 71개, 외래키 75개** (2026-12-23 DB에서 확인, `alembic_version` 제외).
> **2026-12-23 (마이그레이션 0007):** 김경철 `0007_foreign_country_monthly` — 외국인 관광소비 국가별 비율 월별(`datalab_foreign_spending_country_share_monthly`, 외래키 `year_month` → `dim_month`) → **표 72개, 외래키 76개** (2026-12-23 DB에서 확인, 2,733행)
> 적용 전 백업: DB 관리자 PC `C:\Users\ICT01\jeju_db_backup\jeju_db_before_fk_20261215.dump` (pg_dump). 이력은 `data_update_log`에 기록.

## 1. 설계 방향
- 가운데에 **기준표(dimension) 4개**를 두고, 나머지 데이터 테이블(fact)을 기준표에 연결한다.
- 기준표는 "여러 테이블이 같이 쓰는 값"을 한 번만 적어 두는 표다. 외래키(FK)는 기준표를 가리킨다.
- 팀 공통 키는 그대로 쓴다: **`year_month`**(`YYYY-MM`), **`region_name`**(읍면동 43곳).

| 기준표 | 한 행 | 기본키 | 지금 DB | 연결 컬럼 |
|---|---|---|---|---|
| `dim_month` | 연월 1개 | `year_month` | **없음 → 새로 만듦** (2016-01 ~ 2026-12, 132행) | `year_month` |
| `dim_region` | 읍면동 1곳 | `adm_cd` (`region_name`도 고유) | `region_weather_station` + `marine_region_coastal_type`을 합쳐 새로 만듦 | `region_name`, `adm_cd` |
| `weather_station` | 관측소 1곳 | `station_id` | 있음 (4곳) | `station_id` |
| `beach_info` | 해수욕장 1곳 | `beach_name` | 있음 (12곳) | `beach_name` |

## 2. 관계도

키 컬럼만 적었습니다. 전체 컬럼은 [API 명세](04_API_명세.md)와 Swagger(`/docs`)에서 볼 수 있습니다.

```mermaid
erDiagram
    dim_month ||--o{ weather_region_monthly : "year_month"
    dim_month ||--o{ weather_station_monthly : "year_month"
    dim_month ||--o{ weather_station_daily : "year_month"
    dim_month ||--|| visitor_island_monthly : "year_month"
    dim_month ||--o{ visitor_island_daily : "year_month"
    dim_month ||--o{ card_region_industry_sales : "year_month"
    dim_month ||--o{ bccard_industry_spending_monthly : "year_month"
    dim_month ||--o{ datalab_tour_spending_monthly : "year_month"
    dim_month ||--o{ datalab_tour_spending_industry_monthly : "year_month"
    dim_month ||--o{ datalab_tour_spending_industry_daily : "year_month"
    dim_month ||--o{ datalab_tour_spending_industry_share_monthly : "year_month"
    dim_month ||--o{ datalab_tour_spending_sigungu_share_monthly : "year_month"
    dim_month ||--o{ datalab_tour_spending_daily_2024_2026 : "year_month"
    dim_month ||--o{ datalab_tour_spending_industry_share_2024_2026 : "year_month"
    dim_month ||--o{ datalab_tour_spending_sigungu_share_2024_2026 : "year_month"
    dim_month ||--o{ ijto_foreign_visitor_country_monthly : "year_month"
    dim_month ||--o{ ijto_domestic_visitor_purpose_monthly : "year_month"
    dim_month ||--o{ ijto_domestic_visitor_type_monthly : "year_month"
    dim_month ||--o{ ijto_visitor_origin_sigungu_monthly : "year_month"
    dim_month ||--o{ ijto_visitor_gender_age_monthly : "year_month"
    dim_month ||--o{ ijto_air_monthly : "year_month"
    dim_month ||--o{ ijto_ferry_monthly : "year_month"
    dim_month ||--o{ ijto_cruise_ship_monthly : "year_month"
    dim_month ||--o{ ijto_cruise_foreign_country_monthly : "year_month"
    dim_month ||--o{ ijto_charter_bus_monthly : "year_month"
    dim_month ||--o{ ijto_navigation_arrival_region_monthly : "year_month"
    dim_month ||--o{ ijto_oreum_arrival_monthly : "year_month"
    dim_month ||--o{ ijto_gotjawal_arrival_monthly : "year_month"
    dim_month ||--o{ ijto_hallasan_visitor_monthly : "year_month"
    dim_month ||--o{ ijto_golf_visitor_monthly : "year_month"
    dim_month ||--o{ ijto_foreign_card_region_monthly : "year_month"
    dim_month ||--o{ ijto_foreign_spending_country_monthly : "year_month"
    dim_month ||--o{ ijto_dining_price_monthly : "year_month"
    dim_month ||--o{ skt_floating_population_monthly : "year_month"
    dim_month ||--o{ ijto_ri_visitor_monthly : "year_month"
    dim_month ||--o{ ijto_island_visitor_monthly : "year_month"
    dim_month ||--o{ datalab_night_visitor_monthly : "year_month"
    dim_month ||--o{ datalab_night_spending_ratio_monthly : "year_month"
    dim_month ||--o{ popular_spot_monthly : "year_month"
    dim_month ||--o{ datalab_popular_spot_monthly : "year_month"
    dim_month ||--o{ datalab_center_spot_monthly : "year_month"
    dim_month ||--o{ datalab_region_gender_age_visitor_share : "year_month"
    dim_month ||--o{ datalab_region_gender_age_spending_share : "year_month"
    dim_month ||--o{ datalab_industry_gender_age_spending_share : "year_month"
    dim_month ||--o{ datalab_demand_index_monthly : "year_month"
    dim_month ||--o{ datalab_foreign_spending_country_share_monthly : "year_month"
    dim_month ||--o{ datalab_demand_indicator_monthly : "year_month"
    dim_month ||--o{ weather_coldwave_daily : "year_month"
    dim_month ||--o{ marine_visitor_monthly : "year_month"

    dim_region ||--o{ weather_region_monthly : "adm_cd"
    dim_region ||--o{ card_region_industry_sales : "region_name"
    dim_region ||--o{ marine_visitor_region_yearly : "region_name"
    dim_region ||--o{ datalab_night_visitor_region : "region_name"
    dim_region ||--o{ datalab_night_spending_region : "region_name"
    dim_region ||--o{ beach_info : "region_name"
    dim_region ||--o{ ijto_navigation_arrival_region_monthly : "adm_cd"
    dim_region ||--o{ skt_floating_population_monthly : "adm_cd"
    dim_region ||--o{ datalab_region_gender_age_visitor_share : "region_name, adm_cd"
    dim_region ||--o{ datalab_region_gender_age_spending_share : "region_name, adm_cd"
    dim_region ||--o{ ijto_ri_visitor_monthly : "adm_cd"
    dim_region |o--o{ visitjeju_place : "region_name"
    dim_region ||--o{ popular_spot : "region_name, adm_cd"
    dim_region ||--o{ popular_spot_monthly : "region_name, adm_cd"
    popular_spot ||--o{ popular_spot_monthly : "spot_name"

    weather_station ||--o{ dim_region : "가장 가까운 관측소"
    weather_station ||--o{ weather_station_monthly : "station_id"
    weather_station ||--o{ weather_station_daily : "station_id"
    weather_station ||--o{ weather_monsoon : "station_id"
    weather_station ||--o{ weather_coldwave_daily : "station_id"

    beach_info ||--o{ beach_visitor_yearly : "beach_name"

    dim_region ||--|| region_weather_station : "adm_cd (원래 테이블)"
    dim_region ||--|| marine_region_coastal_type : "region_name (원래 테이블)"

    dim_month {
        char7 year_month PK
        smallint year
        smallint month
        text season
        smallint days_in_month
    }
    dim_region {
        varchar adm_cd PK
        text region_name UK
        text sigungu
        text region_type
        int station_id FK
        text coastal_type
    }
    weather_station {
        int station_id PK
        text station_name
    }
    beach_info {
        text beach_name PK
        text region_name FK
    }
    weather_region_monthly {
        char7 year_month PK
        varchar adm_cd PK
        int station_id FK
    }
    weather_station_monthly {
        int station_id PK
        char7 year_month PK
    }
    weather_station_daily {
        int station_id PK
        date obs_date PK
        char7 year_month FK
    }
    weather_monsoon {
        int station_id PK
        smallint year PK
    }
    visitor_island_monthly {
        char7 year_month PK
    }
    visitor_island_daily {
        date visit_date PK
        char7 year_month FK
    }
    card_region_industry_sales {
        bigint id PK
        char7 year_month FK
        text consumer_type
        text region_name FK
        text industry_name
    }
    bccard_industry_spending_monthly {
        char7 year_month PK
        text consumer_type PK
        text industry_name PK
    }
    datalab_tour_spending_monthly {
        char7 year_month PK
        text visitor_type PK
        text category PK
    }
    datalab_tour_spending_industry_monthly {
        char7 year_month PK
        text visitor_type PK
        text industry_large PK
        text industry_mid PK
    }
    datalab_tour_spending_industry_daily {
        date base_date PK
        text visitor_type PK
        text industry_large PK
        text industry_mid PK
        char7 year_month FK
    }
    datalab_tour_spending_industry_share_monthly {
        char7 year_month PK
        text visitor_type PK
        text industry_large PK
        text industry_mid PK
    }
    datalab_tour_spending_sigungu_share_monthly {
        char7 year_month PK
        text visitor_type PK
        text sigungu_name PK
    }
    datalab_tour_spending_daily_2024_2026 {
        date spend_date PK
        text visitor_type PK
        text category PK
        char7 year_month FK
    }
    datalab_tour_spending_industry_share_2024_2026 {
        char7 year_month PK
        text visitor_type PK
        text industry_large PK
        text industry_mid PK
    }
    datalab_tour_spending_sigungu_share_2024_2026 {
        char7 year_month PK
        text visitor_type PK
        text sigungu_name PK
    }
    datalab_night_visitor_monthly {
        char7 year_month PK
        text visitor_type PK
    }
    datalab_night_spending_ratio_monthly {
        char7 year_month PK
        text visitor_type PK
    }
    popular_spot {
        text spot_name PK
        text region_name FK
    }
    popular_spot_monthly {
        char7 year_month PK
        text age_group PK
        text spot_name_raw PK
        text spot_name FK
    }
    datalab_popular_spot_monthly {
        char7 year_month PK
        text visitor_type PK
        text poi_id PK
    }
    datalab_center_spot_monthly {
        char7 year_month PK
        text poi_id PK
    }
    datalab_region_gender_age_visitor_share {
        char7 year_month PK
        text region_name PK
        text gender PK
        text age_group PK
    }
    datalab_region_gender_age_spending_share {
        char7 year_month PK
        text region_name PK
        text gender PK
        text age_group PK
    }
    datalab_industry_gender_age_spending_share {
        char7 year_month PK
        text sigungu_name PK
        text industry_mid PK
        text gender PK
        text age_group PK
    }
    datalab_demand_index_monthly {
        char7 year_month PK
        text category_large PK
    }
    datalab_demand_indicator_monthly {
        char7 year_month PK
        text indicator_name PK
    }
    weather_coldwave_daily {
        int station_id PK
        date obs_date PK
        char7 year_month FK
    }
    marine_visitor_monthly {
        char7 year_month PK
        text visitor_group PK
    }
    marine_visitor_region_yearly {
        int base_year PK
        text region_name PK
    }
    datalab_night_visitor_region {
        char7 year_month_start PK
        char7 year_month_end PK
        text visitor_type PK
        text region_name PK
    }
    datalab_night_spending_region {
        char7 year_month_start PK
        char7 year_month_end PK
        text visitor_type PK
        text region_name PK
    }
    beach_visitor_yearly {
        int year PK
        text beach_name PK
    }
    region_weather_station {
        varchar adm_cd PK
        int station_id
    }
    marine_region_coastal_type {
        text region_name PK
        text coastal_type
    }
    visitjeju_place {
        text place_name PK
        text region_name FK
    }
```

**연결하지 않은 테이블 10개 (pgAdmin ERD에서 선 없이 떠 있는 것)**

일부러 외래키를 걸지 않았습니다. 연결할 키(연월 하나, 읍면동)가 없거나 분석 데이터가 아니기 때문입니다.

| 테이블 | 무엇인가 | 연결 안 한 이유 |
|---|---|---|
| `datalab_night_poi_rank` | 야간 인기 관광지 순위 | 기간(시작~끝) 집계이고 지역이 시군(제주시·서귀포시)뿐 |
| `datalab_night_poi_category_rank` | 카테고리별 야간 인기 관광지 순위 | 위와 같음 |
| `datalab_tour_spending_industry_share` | 업종별 관광 소비 비중(%) | 기간 집계라 월 기준표와 맞지 않음 |
| `datalab_tour_spending_sigungu_share` | 시군별 관광 소비 비중(%) | 기간 집계, 지역이 시군 |
| `data_update_log` | 업로드 이력 (누가, 언제, 어떤 테이블) | 분석 데이터가 아닌 관리용 기록 |
| `datalab_foreign_visitor_monthly` | 외국인 방문자 수 월별 (데이터랩 집계라 입도객 수보다 큼) | 0004에서 팀 DB 구조 그대로 기록 (기본키만 있음) |
| `datalab_foreign_visitor_country_share`, `datalab_foreign_spending_country_share`, `datalab_foreign_easypay_country_share` | 외국인 방문 · 소비 · 간편결제 국가별 비율 | 연 단위 기간 집계 |
| `datalab_foreign_easypay_industry_monthly` | 외국인 간편결제 업종별 월별 | 0004에서 팀 DB 구조 그대로 기록 (기본키 없음) |

**`dim_region`의 원래 테이블 2개:** `region_weather_station`(읍면동 → 관측소), `marine_region_coastal_type`(읍면동 → 연안 유형)은 `dim_region`을 만들 때 합친 테이블입니다. API와 업로드 스크립트가 쓰고 있어서 지우지 않고, `dim_region`을 가리키는 외래키로 연결했습니다 (1:1).

**같은 데이터가 기간별로 나뉜 테이블**
- 데이터랩 일별 관광 소비: 2018~2023은 `datalab_tour_spending_industry_daily`, 2024~2026은 `datalab_tour_spending_daily_2024_2026`. 비중도 `..._share_monthly`(2018~2023)와 `..._share_2024_2026`(2024~2026)으로 나뉨
- 담당자가 달라 테이블은 그대로 두고, `/api/analysis/spending/*`가 읽을 때만 이어 붙임 (2023-12-31까지는 `..._industry_daily`, 2024-01-01부터는 `..._daily_2024_2026`). 컬럼 이름이 다름: `base_date`↔`spend_date`, `industry_mid`↔`category` (`'관광총소비'`가 하루 합계)
- **2026-12-16 09:36 변경:** 2024~2026 일별 소비 45,468행이 `datalab_tour_spending_industry_daily`에도 같은 형식으로 합쳐짐 (`data_update_log` id 73, 원본 테이블은 남김) → 이 테이블은 이제 2018-01-01 ~ 2026-10-31. API는 2024년 이후를 두 번 세지 않도록 이 테이블에서 2023-12-31까지만 읽음. 합친 상태를 유지할지 되돌릴지는 팀 확인 필요

**`beach_visitor_yearly.region_name`에 FK가 없는 이유:** 해수욕장 이름(`beach_name` → `beach_info`)으로 이미 연결되고, `region_name`은 `beach_info`에서 옮겨 적은 값입니다. 값은 모두 `dim_region` 안에 있음 (2026-12-16 확인).

**FK가 아닌 연결 (조인 조건으로만 씀)**
- 일 단위 날씨 ↔ 입도객: `weather_station_daily.obs_date = visitor_island_daily.visit_date` (관측소 184 제주시 기준)
- 일 단위 관광 소비 ↔ 날씨·입도객: `datalab_tour_spending_daily_2024_2026.spend_date = weather_station_daily.obs_date = visitor_island_daily.visit_date` (`category = '관광총소비'`가 하루 합계)
- 제주 전체 월 데이터 ↔ 날씨: `weather_station_monthly` 4곳 평균을 `year_month`로 연결 (`/api/analysis`가 이 방식)

## 3. 테이블 분류

| 단위 | 테이블 | 한 행은 | 기본키 (설계) | 담당 |
|---|---|---|---|---|
| **월 × 읍면동** | `weather_region_monthly` | 읍면동 한 곳의 한 달 날씨 | `year_month, adm_cd` | 최글라라 |
| | `card_region_industry_sales` | 읍면동·구분·업종의 한 달 카드 매출 (원본 행 그대로) | `id` | 김경철 |
| **월 × 읍면동 (12-21 추가)** | `datalab_region_gender_age_visitor_share` | 읍면동 한 곳의 한 달 방문자 성·연령 구성비(%) 2020-01 ~ 2026-10 | `year_month, region_name, gender, age_group` | 김경철 |
| | `datalab_region_gender_age_spending_share` | 읍면동 한 곳의 한 달 관광 소비 성·연령 구성비(%) 2020-01 ~ 2026-10 | 위와 같음 | 김경철 |
| **월 × 시 (12-22 추가)** | `datalab_industry_gender_age_spending_share` | 제주시·서귀포시 한 곳의 한 달·업종별 관광 소비 성·연령 구성비(%) 2020-01 ~ 2026-10 | `year_month, sigungu_name, industry_mid, gender, age_group` | 김경철 |
| **월 × 관측소** | `weather_station_monthly` | 관측소 한 곳의 한 달 날씨 | `station_id, year_month` | 최글라라 |
| **월 (제주 전체)** | `visitor_island_monthly` | 한 달 입도객 | `year_month` | 홍미경 |
| | `bccard_industry_spending_monthly` | 한 달·소비자 구분·업종 소비 | `year_month, consumer_type, industry_name` | 김경철 |
| | `datalab_tour_spending_monthly` | 한 달·방문자 구분·항목 관광 소비 | `year_month, visitor_type, category` | 김경철 |
| | `datalab_tour_spending_industry_monthly` | 한 달·방문자 구분·업종(대·중분류) 소비 | `year_month, visitor_type, industry_large, industry_mid` | 김경철 |
| | `datalab_night_visitor_monthly` | 한 달·방문자 구분 야간 방문자 | `year_month, visitor_type` | 김경철 |
| | `datalab_night_spending_ratio_monthly` | 한 달·방문자 구분 야간 소비 비율 | `year_month, visitor_type` | 김경철 |
| | `popular_spot_monthly` | 한 달·연령대별 인기관광지 검색 순위 30위 (2018-01 ~ 2026-10) | `year_month, age_group, spot_name_raw` | 홍미경 |
| | `datalab_popular_spot_monthly` | 한 달·구분(전체·현지인·외지인)·장소 인기관광지 검색 수 Top 100 | `year_month, visitor_type, poi_id` | 최글라라 |
| | `datalab_center_spot_monthly` | 한 달 중심 관광지 Top 100 (내비게이션 동선 연결 중심성 `centrality`, 2020-01 ~ 2026-10, 12-21 유료관광지 입장객 대신) | `year_month, poi_id` | 최글라라 |
| | `datalab_foreign_visitor_monthly` | 한 달 외국인 방문자 수 (데이터랩 집계, 2020-01 ~ 2026-10) | `year_month` | 최글라라 |
| | `datalab_foreign_easypay_industry_monthly` | 한 달·업종(대분류) 외국인 간편결제 소비 (2024-01 ~ 2026-10) | 없음 | 최글라라 |
| | `datalab_demand_index_monthly` | 한 달 관광수요 지수: 종합과 대분류 4개, 전국평균 포함 (2020-01 ~ 2026-10, 사람 수·금액이 아닌 지수) | `year_month, category_large` | 김경철 |
| | `datalab_demand_indicator_monthly` | 한 달 관광수요 지수의 세부지표 43개 (2020-01 ~ 2026-10) | `year_month, indicator_name` | 김경철 |
| | `marine_visitor_monthly` | 한 달·연안 구분 방문자 | `year_month, visitor_group` | 홍미경 |
| | `datalab_tour_spending_industry_share_monthly` | 한 달·방문자 구분·업종(대·중분류) 지출 비율(%) (2018-01 ~ 2023-12) | `year_month, visitor_type, industry_large, industry_mid` | 김경철 (확인 필요) |
| | `datalab_tour_spending_sigungu_share_monthly` | 한 달·방문자 구분 제주시/서귀포시 지출 비율(%) (2018-01 ~ 2023-12) | `year_month, visitor_type, sigungu_name` | 김경철 (확인 필요) |
| | `datalab_tour_spending_industry_share_2024_2026` | 한 달·방문자 구분·업종(대·중분류) 지출 비율(%) (2024-01 ~ 2026-10) | `year_month, visitor_type, industry_large, industry_mid` | 최글라라 |
| | `datalab_tour_spending_sigungu_share_2024_2026` | 한 달·방문자 구분 제주시/서귀포시 지출 비율(%) (2024-01 ~ 2026-10) | `year_month, visitor_type, sigungu_name` | 최글라라 |
| **일** | `weather_station_daily` | 관측소 한 곳의 하루 날씨 | `station_id, obs_date` | 최글라라 |
| | `weather_coldwave_daily` | 제주 관측소의 겨울 하루 체감온도·한파특보·영향예보 (2020-12 ~ 2026-02, 12·1·2월만) | `station_id, obs_date` | 최글라라 |
| | `visitor_island_daily` | 하루 입도객 | `visit_date` | 홍미경 |
| | `datalab_tour_spending_industry_daily` | 하루·방문자 구분·업종(대·중분류) 관광 소비액, 원 단위 (2018-01-01 ~ 2026-10-31, 2024년 이후는 12-16에 합친 행). 원본에 없던 날은 0원으로 채우고 `is_filled = true` | `base_date, visitor_type, industry_large, industry_mid` | 김경철 (확인 필요) |
| | `datalab_tour_spending_daily_2024_2026` | 하루·방문자 구분(내국인/외국인)·항목(관광총소비 또는 업종 중분류) 관광 소비액, 원 단위 (2024-01-01 ~ 2026-10-31) | `spend_date, visitor_type, category` | 최글라라 |
| **월 × 읍면동 (12-16 추가)** | `skt_floating_population_monthly` | 읍면동 한 곳의 한 달 SKT 유동인구 (내·외국인) 2019-01 ~ 2026-09 | `year_month, adm_cd` | 최글라라 |
|  | `ijto_navigation_arrival_region_monthly` | 읍면동 한 곳의 한 달 내비게이션 도착 건수 2021-01 ~ 2026-10. 원본 코드는 옛 8자리라 이름으로 `adm_cd` 연결 | `year_month, adm_cd` | 최글라라 |
| **월 × 리** | `ijto_ri_visitor_monthly` | 리 한 곳의 한 달 내·외국인 방문객 (12개 읍면, 121개 리) 2025-01 ~ 2026-09 | `year_month, ri_cd` | 최글라라 |
| **월 × 장소** | `ijto_oreum_arrival_monthly` | 오름 한 곳의 한 달 도민·관광객 차량 도착 2021-01 ~ 2026-10. 같은 이름·주소에 2행인 달이 있어 `point_no`로 구분, **분석 시 SUM** | `year_month, place_name, address, point_no` | 최글라라 |
|  | `ijto_gotjawal_arrival_monthly` | 곶자왈 한 곳의 한 달 차량 도착 2021-01 ~ 2026-10 (위와 같은 방식) | `year_month, place_name, address, point_no` | 최글라라 |
|  | `ijto_island_visitor_monthly` | 부속섬 한 곳(5곳)의 한 달 방문객 2023-01 ~ 2026-09 (2025-12 없음) | `year_month, island` | 최글라라 |
|  | `ijto_cruise_ship_monthly` | 크루즈 선박 한 척의 한 달 승객 (입항 연월) 2024-01 ~ 2026-12 | `year_month, ship_name` | 최글라라 |
| **월 × 구분 (제주 전체)** | `ijto_foreign_visitor_country_monthly` | 한 달 국가별 외국인 입도객 2016-01 ~ 2026-10 (합계가 `visitor_island_monthly.foreign_visitors`와 같음) | `year_month, region_group, country` | 최글라라 |
|  | `ijto_domestic_visitor_purpose_monthly` | 한 달 방문 목적별 내국인 입도객 2016-01 ~ 2026-10 | `year_month, purpose` | 최글라라 |
|  | `ijto_domestic_visitor_type_monthly` | 한 달 방문 형태별(개별·패키지 등) 내국인 입도객 2016-01 ~ 2026-10 | `year_month, type_group, travel_type` | 최글라라 |
|  | `ijto_visitor_origin_sigungu_monthly` | 한 달 거주 시군구별 방문 관광객 2019-01 ~ 2026-10 | `year_month, origin_sigungu_cd` | 최글라라 |
|  | `ijto_visitor_gender_age_monthly` | 한 달 성별·연령대별 방문객 2019-01 ~ 2026-10 | `year_month, gender, age_group` | 최글라라 |
|  | `ijto_cruise_foreign_country_monthly` | 한 달 국가별 외국인 크루즈 입도객 2016-01 ~ 2026-12 | `year_month, country` | 최글라라 |
|  | `ijto_golf_visitor_monthly` | 한 달 골프장 내장객 (도내 / 도외 및 외국인) 2023-01 ~ 2026-09 (2025-10~12 없음) | `year_month, visitor_group` | 최글라라 |
|  | `ijto_foreign_card_region_monthly` | 한 달 외국인 출신 권역·업종별 카드 소비 2020-01 ~ 2026-10 | `year_month, user_type, industry, origin_region` | 최글라라 |
|  | `ijto_foreign_spending_country_monthly` | 한 달 국가·업종별 외국인 카드 소비 2020-01 ~ 2026-10. 원본에 칸이 없는 세부 구분(읍면동으로 보임) 때문에 한 조합에 최대 43행 → `row_no`로 구분, **분석 시 반드시 SUM** | `year_month, industry, country, row_no` | 최글라라 |
|  | `ijto_dining_price_monthly` | 한 달 메뉴별 외식 가격 2016-01 ~ 2026-08 | `year_month, region, menu` | 최글라라 |
| **월 (제주 전체, 12-16 추가)** | `ijto_air_monthly` | 한 달 항공 운항·여객 2023-01 ~ 2026-09 (2025-12 없음) | `year_month` | 최글라라 |
|  | `ijto_ferry_monthly` | 한 달 여객선 이용객 2023-01 ~ 2026-09 | `year_month` | 최글라라 |
|  | `ijto_hallasan_visitor_monthly` | 한 달 한라산 탐방객 2021-01 ~ 2026-09 (2025-12 없음) | `year_month` | 최글라라 |
|  | `ijto_charter_bus_monthly` | 한 달 전세버스 가동률 2023-01 ~ 2025-11 | `year_month` | 최글라라 |
| **연** | `weather_monsoon` | 관측소 한 곳의 한 해 장마 | `station_id, year` | 최글라라 |
| | `beach_visitor_yearly` | 해수욕장 한 곳의 한 해 이용객 (1~12월) | `year, beach_name` | 홍미경 |
| | `marine_visitor_region_yearly` | 읍면동 한 곳의 1년 방문자 (**전년 12월 ~ 그해 11월**) | `base_year, region_name` | 홍미경 |
| **기간 집계** | `datalab_night_visitor_region` | 기간·방문자 구분별 읍면동 야간 방문 비율·순위 | `year_month_start, year_month_end, visitor_type, region_name` | 김경철 |
| | `datalab_night_spending_region` | 기간·방문자 구분별 읍면동 야간 소비 비율·순위 | 위와 같음 | 김경철 |
| | `datalab_tour_spending_industry_share` | 기간·방문자 구분별 업종 비중 | `year_month_start, year_month_end, visitor_type, industry_large, industry_mid` | 김경철 |
| | `datalab_tour_spending_sigungu_share` | 기간·방문자 구분별 시군 비중 | `year_month_start, year_month_end, visitor_type, sigungu_name` | 김경철 |
| | `datalab_night_poi_rank` | 기간별 야간 인기 관광지 순위 | 자연키 없음 → `id` 추가 | 김경철 |
| | `datalab_night_poi_category_rank` | 기간·카테고리별 야간 인기 관광지 순위 | 자연키 없음 → `id` 추가 | 김경철 |
| | `datalab_foreign_visitor_country_share`, `datalab_foreign_spending_country_share`, `datalab_foreign_easypay_country_share` | 연 단위 기간별 외국인 방문 · 소비 · 간편결제 국가 비율 | 없음 | 최글라라 |
| **장소·기준** | `popular_spot` | 인기관광지 하나 (189곳, 읍면동·좌표) | `spot_name` | 홍미경 |
| | `visitjeju_place` | 장소 하나 (언급 수, 좌표) | `place_name` | 홍미경 |
| | `region_weather_station` | 읍면동 → 가장 가까운 관측소 | `adm_cd` | 최글라라 |
| | `marine_region_coastal_type` | 읍면동 → 연안 유형 | `region_name` | 홍미경 |
| | `weather_station`, `beach_info` | 기준표 | `station_id`, `beach_name` | 최글라라, 홍미경 |

## 4. 점검 결과 (2026-12-15, DB를 읽기만 해서 확인)

| 항목 | 결과 |
|---|---|
| 기본키가 이미 걸린 테이블 | 16개 ✅ (`weather_*`, `visitor_island_*`, `beach_*`, `marine_*`, `region_weather_station`, `visitjeju_place`, `card_region_industry_sales(id)`) |
| 기본키가 없는 테이블 | 11개 (`bccard_*`, `datalab_*`, `rentcar_*`) → 3장의 기본키 후보가 **모두 중복·빈칸 없음** ✅ (야간 관광지 순위 2개만 제외) |
| `datalab_night_poi_rank`, `..._category_rank` | 같은 기간·순위에 여러 행 (공동 순위) ⚠️ → 자연키 대신 `id` |
| `region_name` | 읍면동이 있는 9개 테이블 모두 43곳 안에 있음 ✅ (`visitjeju_place` 3행은 빈칸) |
| `region_weather_station.station_id` → `weather_station` | 모두 연결됨 ✅ |
| `beach_visitor_yearly.beach_name` → `beach_info` | 모두 연결됨 ✅ |
| `year_month` 범위 | 2016-01 ~ 2026-11 → `dim_month`(2016-01 ~ 2026-12) 안에 모두 들어감 ✅ |
| `year_month` 자료형 | `text` 7개 테이블, `char(7)` 6개 테이블로 섞임 ⚠️ → **12-15 `char(7)`로 통일 ✅** |
| `adm_cd` 자료형 | `varchar(10)` 3개, `char(10)` 3개로 섞임 ⚠️ → **12-15 `varchar(10)`으로 통일 ✅** |
| `card_region_industry_sales` | 68만 8,901행인데 연월·구분·읍면동·업종 조합은 3만 4,646개 (한 조합에 평균 약 20행) ⚠️ 분석할 때 항상 `SUM` |
| 구분값 | 카드: `도민`·`내국인 관광객`(·`외국인 관광객`), 데이터랩: `내국인`·`외국인`·`외지인`·`현지인` → 이름이 서로 다름 ⚠️ |

**2026-12-16 다시 점검 (테이블 36개)**

| 항목 | 결과 |
|---|---|
| 기본키 | 36개 테이블 모두 있음 ✅ (일별 소비 2018~2023 테이블 3개에 새로 추가) |
| `year_month` | 컬럼이 있는 20개 테이블 모두 `char(7)`이고 `dim_month` 외래키 있음 ✅ |
| `region_name`·`adm_cd` | `beach_visitor_yearly`만 FK 없음 (위 이유) |
| 데이터 기간 | 날씨·입도객 2016-01 ~ 2026-10, 카드·데이터랩 월별 2020-01 ~ 2026-10, 데이터랩 일별 소비 2018-01 ~ 2026-10 → 분석 기간(2021-01 ~ 2025-12) 모두 포함 ✅ |
| 렌터카 `rentcar_operation_monthly` | **2023-01 ~ 2025-10만 있음** ⚠️ 분석 기간 중 2021~2022년, 2025-11·12 없음 → 대시보드에 "렌터카는 2023년부터" 표시 (추가 수집은 강경식 확인) |

**2026-12-16 오후 다시 점검 (테이블 57개)**

| 항목 | 결과 |
|---|---|
| 기본키 | 57개 테이블 모두 있음 ✅ |
| 외래키 | 57개 (`dim_month` 21개, `dim_region` 3개 추가) ✅ → 홍미경 인기관광지 2개 테이블 포함 현재 63개 |
| 새 테이블 21개 | 행 수·기간·숫자 합계가 원본 CSV와 모두 같음 ✅ |
| 출처 표시 | 테이블·컬럼마다 한글 설명(COMMENT), `data_update_log`에 21건 기록 |

## 5. 연결 예시 (분석 API에서 실제로 쓰는 방식)

```sql
-- 읍면동별 월 카드 매출 × 그 읍면동 날씨 (/api/analysis/region/spending/monthly)
WITH s AS (
    SELECT year_month, region_name, SUM(sales_krw) AS sales_krw
    FROM card_region_industry_sales
    GROUP BY year_month, region_name
)
SELECT s.year_month, s.region_name, w.rain_mm, w.rain_days, s.sales_krw
FROM s
JOIN weather_region_monthly w USING (year_month, region_name);
```

## 6. 이 설계로 얻는 것
- **모든 테이블이 같은 연월·읍면동 목록을 가리킴:** 오타나 없는 읍면동이 들어오면 적재할 때 바로 오류가 나서 잘못된 데이터가 섞이지 않음
- **pgAdmin·ERD 도구에서 선이 자동으로 그려짐:** 지금은 FK가 0개라 테이블만 보이고 선이 없음
- **대시보드 필터 목록을 한 곳에서:** 연월 목록은 `dim_month`, 읍면동 목록은 `dim_region`에서 가져오면 됨

## 7. 결정 사항 (2026-12-15 적용, 회의에서 공유)

| # | 안건 | 결정 |
|---|---|---|
| 1 | FK를 실제 DB에 걸지, 문서로만 둘지 | **걸었음.** 키 점검이 모두 통과해서 지금 데이터 그대로 걸림 |
| 2 | `year_month`·`adm_cd` 자료형 통일 | `year_month` → `char(7)`, `adm_cd` → `varchar(10)`. FK는 같은 자료형끼리 거는 게 안전 |
| 3 | `region_weather_station` + `marine_region_coastal_type` → `dim_region` 하나로 합칠지 | **합쳤음.** 기존 두 테이블은 지우지 않고 `dim_region`을 가리키는 외래키로 연결 (API가 쓰고 있음) |
| 4 | 기본키 없는 11개 테이블에 기본키 추가 | 3장 후보 그대로 추가, 야간 관광지 순위 2개는 `id` |
| 5 | 카드 매출 원본 행을 그대로 둘지 | **그대로 둔다** (원본 보존). 분석은 `SUM` |
| 6 | 구분값(`consumer_type`, `visitor_type`) 기준표를 만들지 | **이번에는 안 만든다.** 출처마다 뜻이 달라 억지로 합치면 오해 생김. 문서에 뜻만 적음 |
| 7 | 연 단위 기준 차이 (해양 12~11월, 해수욕장 1~12월) | 그대로 두고 대시보드에 표시 |
| 8 | 누가, 언제 적용할지 | DB 관리자(최글라라)가 2026-12-15 적용, 적용 전 백업. 적용 뒤 API 테스트 39개 통과 |

## 8. 적용 SQL (2026-12-15 실행함)

> 한 번에 실행해서 중간에 실패하면 전체가 취소되게 `BEGIN ... COMMIT`으로 묶었습니다.
> **시험 실행 (2026-12-15):** 팀 DB에서 52개 문장을 모두 실행해 보고 바로 취소(ROLLBACK)했습니다. 오류 없이 FK 25개, 기본키 있는 테이블 30개(기준표 2개 포함)가 만들어지는 것을 확인했고, DB에는 아무것도 남지 않았습니다.

```sql
BEGIN;

-- 1) 연월 기준표
CREATE TABLE dim_month AS
SELECT to_char(d, 'YYYY-MM')::char(7)              AS year_month,
       extract(year  FROM d)::smallint             AS year,
       extract(month FROM d)::smallint             AS month,
       CASE WHEN extract(month FROM d) IN (3,4,5)  THEN '봄'
            WHEN extract(month FROM d) IN (6,7,8)  THEN '여름'
            WHEN extract(month FROM d) IN (9,10,11) THEN '가을'
            ELSE '겨울' END                        AS season,
       extract(day FROM (d + interval '1 month - 1 day'))::smallint AS days_in_month
FROM generate_series('2016-01-01'::date, '2026-12-01', interval '1 month') AS d;
ALTER TABLE dim_month ADD PRIMARY KEY (year_month);

-- 2) 읍면동 기준표 (기존 두 테이블은 그대로 둠)
CREATE TABLE dim_region AS
SELECT r.adm_cd::varchar(10) AS adm_cd, r.region_name, r.sigungu, r.region_type, r.station_id, m.coastal_type
FROM region_weather_station r
LEFT JOIN marine_region_coastal_type m USING (region_name);
ALTER TABLE dim_region ADD PRIMARY KEY (adm_cd);
ALTER TABLE dim_region ADD CONSTRAINT dim_region_name_uk UNIQUE (region_name);
ALTER TABLE dim_region ADD FOREIGN KEY (station_id) REFERENCES weather_station (station_id);

-- 3) 자료형 통일 (text → char(7), char(10) → varchar(10))
ALTER TABLE weather_region_monthly    ALTER COLUMN year_month TYPE char(7);
ALTER TABLE weather_station_monthly   ALTER COLUMN year_month TYPE char(7);
ALTER TABLE weather_station_daily     ALTER COLUMN year_month TYPE char(7);
ALTER TABLE visitor_island_monthly    ALTER COLUMN year_month TYPE char(7);
ALTER TABLE visitor_island_daily      ALTER COLUMN year_month TYPE char(7);
ALTER TABLE marine_visitor_monthly    ALTER COLUMN year_month TYPE char(7);
ALTER TABLE rentcar_operation_monthly ALTER COLUMN year_month TYPE char(7);
ALTER TABLE card_region_industry_sales    ALTER COLUMN adm_cd TYPE varchar(10);
ALTER TABLE datalab_night_visitor_region  ALTER COLUMN adm_cd TYPE varchar(10);
ALTER TABLE datalab_night_spending_region ALTER COLUMN adm_cd TYPE varchar(10);

-- 4) 기본키 없는 테이블에 기본키
ALTER TABLE bccard_industry_spending_monthly       ADD PRIMARY KEY (year_month, consumer_type, industry_name);
ALTER TABLE datalab_tour_spending_monthly          ADD PRIMARY KEY (year_month, visitor_type, category);
ALTER TABLE datalab_tour_spending_industry_monthly ADD PRIMARY KEY (year_month, visitor_type, industry_large, industry_mid);
ALTER TABLE datalab_night_visitor_monthly          ADD PRIMARY KEY (year_month, visitor_type);
ALTER TABLE datalab_night_spending_ratio_monthly   ADD PRIMARY KEY (year_month, visitor_type);
ALTER TABLE rentcar_operation_monthly              ADD PRIMARY KEY (year_month);
ALTER TABLE datalab_night_visitor_region           ADD PRIMARY KEY (year_month_start, year_month_end, visitor_type, region_name);
ALTER TABLE datalab_night_spending_region          ADD PRIMARY KEY (year_month_start, year_month_end, visitor_type, region_name);
ALTER TABLE datalab_tour_spending_industry_share   ADD PRIMARY KEY (year_month_start, year_month_end, visitor_type, industry_large, industry_mid);
ALTER TABLE datalab_tour_spending_sigungu_share    ADD PRIMARY KEY (year_month_start, year_month_end, visitor_type, sigungu_name);
ALTER TABLE datalab_night_poi_rank                 ADD COLUMN id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY;
ALTER TABLE datalab_night_poi_category_rank        ADD COLUMN id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY;

-- 5) 외래키: 연월
ALTER TABLE weather_region_monthly                 ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE weather_station_monthly                ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE weather_station_daily                  ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE visitor_island_monthly                 ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE visitor_island_daily                   ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE card_region_industry_sales             ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE bccard_industry_spending_monthly       ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE datalab_tour_spending_monthly          ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE datalab_tour_spending_industry_monthly ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE datalab_night_visitor_monthly          ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE datalab_night_spending_ratio_monthly   ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE marine_visitor_monthly                 ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE rentcar_operation_monthly              ADD FOREIGN KEY (year_month) REFERENCES dim_month;

-- 6) 외래키: 읍면동·관측소·해수욕장
ALTER TABLE weather_region_monthly        ADD FOREIGN KEY (adm_cd)      REFERENCES dim_region (adm_cd);
ALTER TABLE card_region_industry_sales    ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);
ALTER TABLE marine_visitor_region_yearly  ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);
ALTER TABLE datalab_night_visitor_region  ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);
ALTER TABLE datalab_night_spending_region ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);
ALTER TABLE beach_info                    ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);
ALTER TABLE visitjeju_place               ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);
ALTER TABLE weather_station_monthly       ADD FOREIGN KEY (station_id)  REFERENCES weather_station;
ALTER TABLE weather_station_daily         ADD FOREIGN KEY (station_id)  REFERENCES weather_station;
ALTER TABLE weather_monsoon               ADD FOREIGN KEY (station_id)  REFERENCES weather_station;
ALTER TABLE beach_visitor_yearly          ADD FOREIGN KEY (beach_name)  REFERENCES beach_info;

-- 7) (같은 날 추가) dim_region의 원래 테이블 2개 연결
ALTER TABLE region_weather_station     ADD FOREIGN KEY (adm_cd)      REFERENCES dim_region (adm_cd);
ALTER TABLE marine_region_coastal_type ADD FOREIGN KEY (region_name) REFERENCES dim_region (region_name);

COMMIT;
```

**적용 뒤 팀원이 지킬 것**
- 확인: 없는 값을 넣으면 막힙니다. 예) `beach_info`에 `region_name = '노형 동'`(띄어쓰기 오타) → `ForeignKeyViolation` 오류
- 되돌리기가 필요하면 DB 관리자에게 말해 주세요. 외래키만 지우면 되고 데이터는 사라지지 않습니다.
- 데이터를 다시 올릴 때는 **기준표(`dim_month`, `dim_region`)를 먼저** 올리고 데이터 테이블을 올립니다. 순서가 바뀌면 FK 오류가 납니다.
- 테이블을 통째로 지우고 다시 만드는 스크립트(`DROP TABLE`)는 그 테이블을 가리키는 FK 때문에 막힐 수 있습니다. 담당자는 `TRUNCATE` 후 `INSERT` 방식으로 바꿉니다.

## 9. 추가 적용 SQL (2026-12-16 실행함)

> 데이터를 바꾸지 않고 키만 추가. 키 후보의 중복·빈칸, `year_month`가 `dim_month` 안에 있는지 먼저 확인함. 이력은 `data_update_log`에 기록.

```sql
BEGIN;
ALTER TABLE datalab_tour_spending_industry_daily         ADD PRIMARY KEY (base_date, visitor_type, industry_large, industry_mid);
ALTER TABLE datalab_tour_spending_industry_daily         ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE datalab_tour_spending_industry_share_monthly ADD PRIMARY KEY (year_month, visitor_type, industry_large, industry_mid);
ALTER TABLE datalab_tour_spending_industry_share_monthly ADD FOREIGN KEY (year_month) REFERENCES dim_month;
ALTER TABLE datalab_tour_spending_sigungu_share_monthly  ADD PRIMARY KEY (year_month, visitor_type, sigungu_name);
ALTER TABLE datalab_tour_spending_sigungu_share_monthly  ADD FOREIGN KEY (year_month) REFERENCES dim_month;
COMMIT;
-- 2024~2026 테이블 3개(datalab_tour_spending_*_2024_2026)는 만들 때부터 기본키와 dim_month 외래키를 넣음 (적재 스크립트는 DB 관리자 PC에만 있음, GitHub 미반영)
```
