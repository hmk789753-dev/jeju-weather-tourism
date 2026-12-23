# spending — 소비·데이터랩 데이터 수집·정제·적재 (김경철)

데이터랩·카드사 자료를 정리해서 팀 DB(`jeju_db`)에 올리는 코드를 둡니다.

- **담당:** 김경철
- **코드만 GitHub에 올립니다.** 원본·정제 결과·마이그레이션 초안은 `data/` 아래에 두고 올리지 않습니다 (`.gitignore`의 `data/*`, `*.csv`, `*.zip`)
- **DB 테이블 이름:** 앞에 데이터 종류를 붙입니다 (`card_*`, `bccard_*`, `datalab_*`)
- **공통 키:** `year_month` (`YYYY-MM`), `region_name` (행정 읍면동, 예: `노형동`), `adm_cd` (행안부 10자리)
- 경로는 [`paths.py`](paths.py) 한 곳에서만 정합니다
- 접속 정보는 레포 루트 `.env`의 `PG*` 값 (백엔드·Alembic과 같음). 비밀번호를 코드에 쓰지 않습니다
- 정제할 때 원본을 어떻게 바꿨는지는 [`CLEANING.md`](CLEANING.md)
- 이 데이터를 쓰는 API: [`backend/app/routers/spending.py`](../backend/app/routers/spending.py) (`/api/spending/...`), [`backend/app/routers/season.py`](../backend/app/routers/season.py) (`/api/spending/season/...`, 뭐에 쓰젠 화면), 명세는 [API 명세](../docs/04_API_명세.md)

## 폴더 구조

```
spending/                              코드 (GitHub)
├─ paths.py                            경로: 원본·정제 결과·초안 위치
├─ load_to_postgres.py                 공통 적재 코드 (+ 야간관광·카드 테이블 9개 정의)
├─ clean_datalab_*.py                  원본 → data/processed/spending/*.csv
├─ load_cleaned_*.py                   정제 CSV → 팀 DB (load_to_postgres.main 사용)
└─ CLEANING.md                         정제 기록

data/                                  데이터 (GitHub 제외, 각자 PC)
├─ raw/spending/                       받은 원본 그대로 (고치지 않음)
│  ├─ night_tour/                      데이터랩 야간관광·관광 소비액 추이 (YYYYMM_YYYYMM네비게이션|방문자수|소비액추이, *_데이터랩_다운로드)
│  ├─ card/                            BC카드 업종별 이용금액, 카드 사용건 추이
│  ├─ spending_yearly/                 데이터랩 관광지출액 연도별 (YYYYMM_YYYYMM내국인|외국인)
│  ├─ spending_daily/                  데이터랩 관광지출액 월별·일별 (YYYYMMDD_MMDD 내국인|외국인)
│  ├─ foreign/                         데이터랩 외래객 방한현황 (제주_방문자수_*, 제주_관광소비_*)
│  ├─ region_gender_age/               데이터랩 읍면동 성·연령 구성비 (제주_읍면동_성연령별_*)
│  ├─ industry_gender_age/             데이터랩 업종별 성·연령 소비 구성비 (제주_업종별_성별|연령별_소비구성비_*)
│  └─ demand_index/                    데이터랩 관광수요 지수 (1_관광수요지수, 2_대분류, 3_세부지표)
├─ processed/spending/                 정제 결과 CSV
└─ migration_drafts/                   새 테이블 마이그레이션 초안 (db/migrations 로 옮겨 PR)
```

원본은 데이터랩에서 받은 폴더 이름 그대로 해당 종류 폴더에 넣으면 됩니다. 원본을 다른 곳에 두었다면 `.env`에 `SPENDING_RAW=경로`를 적습니다.

## 팀 DB 규칙 (2026-12-21~)

| # | 규칙 | 이 폴더 코드에서 |
|---|---|---|
| 1 | 테이블 구조(생성·삭제·열·기본키·외래키·설명)는 **Alembic 마이그레이션으로만**: 디스코드 알림 → `db/` 마이그레이션 PR → 다른 사람이 Merge → DB 관리자가 `alembic upgrade head` | 적재 코드는 `CREATE`/`DROP` 안 함. DB에 없는 테이블이면 멈추고 `data/migration_drafts/`에 `op.create_table` 초안을 만듦 |
| 2 | 적재는 **임시표 → UPSERT** ([`etl/upsert.py`](../etl/upsert.py)), `DROP`/`TRUNCATE` 금지 | `etl/upsert.py`를 그대로 씀. 다시 실행해도 안전. 단, 기본키가 자동 번호(`id`)뿐인 표 3개는 이미 자료가 있으면 쓰기 전에 멈춤 (아래 '다시 실행할 때 주의') |
| 3 | 모든 테이블에 기본키, `year_month` → `dim_month`, `region_name`/`adm_cd` → `dim_region` 외래키 | 초안에 자동으로 넣음. 기본키 없는 테이블엔 적재 안 함 |
| 4 | 분석 기간 **2020-01 ~ 2026-10, 월별** | 기간 밖·일별 행이 있으면 멈춤 (팀 합의 때만 `--allow-outside-period`) |
| 5 | 테이블 설명의 기간 = 실제 데이터 기간 | 적재 후 실제 기간 출력, 다르면 ⚠️ |
| 6 | `data_update_log` 기록, 업로드 후 디스코드에 "테이블 / 내용 / 행 수" | `--by`, `--note` |

## 실행 (레포 루트에서)

```powershell
pip install "psycopg[binary]" sqlalchemy
```

새 데이터를 올리는 순서:
```powershell
python spending/clean_datalab_xxx.py                    # 1. 정제 → data/processed/spending/
python spending/load_cleaned_xxx.py --dry-run           # 2. 검증 + 기간 점검 (DB 접속 안 함)
python spending/load_cleaned_xxx.py --migration         # 3. 새 테이블이면 초안 → db/migrations PR
python spending/load_cleaned_xxx.py --by kkc --note "무엇을 왜"   # 4. (Merge·upgrade 후) 적재
```

**다시 실행할 때 주의:** `card_region_industry_sales`, `datalab_night_poi_rank`, `datalab_night_poi_category_rank`는 기본키가 자동 번호(`id`)뿐이라 같은 자료를 다시 넣으면 행이 두 배가 됩니다. 그래서 `load_to_postgres.py`는 이 표에 자료가 있으면 DB에 아무것도 쓰지 않고 멈춥니다. 이 표를 빼고 나머지 표만 올리려면 `--skip-existing`을 붙입니다.

| 데이터 | 정제 | 적재 |
|---|---|---|
| 야간관광·관광 소비액 추이·카드 (9개 테이블) | (원본을 바로 읽음) | `load_to_postgres.py` |
| 관광소비 업종별·시군구별 연도별 (2018-01~2026-10) | `clean_datalab_spending.py` | `load_cleaned_spending.py` |
| 관광소비 일별 (2021-01-01~2023-12-31) | `clean_datalab_spending_daily.py` (연도별 정제를 먼저: 월 합계 검증) | `load_cleaned_spending_daily.py` |
| 외래객 방한현황 (2020-01~2026-10) | `clean_datalab_foreign.py` (연도별 정제를 먼저: 중복 검증) | `load_cleaned_foreign.py` |
| 읍면동 성·연령 구성비 (2020-01~2026-10) | `clean_datalab_region_gender_age.py` | `load_cleaned_region_gender_age.py` |
| 업종별 성·연령 소비 구성비 (2020-01~2026-10) | `clean_datalab_industry_gender_age.py` | `load_cleaned_industry_gender_age.py` |
| 관광수요 지수 (2020-01~2026-10) | `clean_datalab_demand_index.py` | `load_cleaned_demand_index.py` |
| 외국인 소비 국가별 비율 월별 (2020-01~2026-10) | `clean_datalab_foreign_country_monthly.py` (연도별·외래객 정제를 먼저: 검증용) | `load_cleaned_foreign_country_monthly.py` |

## 테이블 (행 수는 2026-12-23 팀 DB 기준)

| 테이블 | 원본 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_night_visitor_monthly` | 야간관광 방문객 수 추이 | 152 | year_month, visitor_type |
| `datalab_night_visitor_region` | 야간관광 인기동네 | 559 | year_month_start~end, region_name |
| `datalab_tour_spending_monthly` | (내국인/외국인/외지인/현지인) 관광 소비액 추이 4종 통합 | 328 | year_month, visitor_type |
| `datalab_night_spending_ratio_monthly` | 야간관광 소비 비율 추이 | 328 | year_month, visitor_type |
| `datalab_night_spending_region` | 야간관광 소비 인기동네 | 1,204 | year_month_start~end, region_name |
| `datalab_night_poi_rank` | 야간관광 인기관광지 | 3,502 | year_month_start~end, rank |
| `datalab_night_poi_category_rank` | 야간관광 카테고리별 인기관광지 | 11,363 | year_month_start~end, category_mid, rank |
| `bccard_industry_spending_monthly` | BC카드 업종별 이용금액 | 1,230 | year_month, consumer_type, industry_name |
| `card_region_industry_sales` | 카드 사용건 추이 | 688,901 | year_month, region_name (자연키 없음, id) |
| `datalab_tour_spending_industry_monthly` | 관광소비 추이 (업종 중분류별) | 4,664 | year_month, visitor_type, industry_mid |
| `datalab_tour_spending_industry_share` | 업종별 지출액 비율 (연 단위) | 378 | year_month_start, visitor_type, industry_mid |
| `datalab_tour_spending_sigungu_share` | 제주시/서귀포시 지출액 비율 (연 단위) | 36 | year_month_start, visitor_type, sigungu_name |
| `datalab_tour_spending_industry_daily` | 관광소비 추이 일별 (업종 중분류별, 2018-01-01~2026-10-31) | 141,944 | base_date, visitor_type, industry_mid |
| `datalab_tour_spending_industry_share_monthly` | 업종별 지출액 비율 (월 단위, 2018-01~2023-12) | 3,021 | year_month, visitor_type, industry_mid |
| `datalab_tour_spending_sigungu_share_monthly` | 제주시/서귀포시 지출액 비율 (월 단위, 2018-01~2023-12) | 288 | year_month, visitor_type, sigungu_name |
| `datalab_foreign_visitor_monthly` | 외래객 방한현황 - 외국인 방문자수 | 82 | year_month |
| `datalab_foreign_visitor_country_share` | 국가별 방문자 비율 (연 단위) | 174 | year_month_start, country |
| `datalab_foreign_spending_country_share` | 국가별 관광소비 비율 (연 단위) | 236 | year_month_start, country |
| `datalab_foreign_spending_country_share_monthly` | 국가별 관광소비 비율 (월 단위, 마이그레이션 `0007`) | 2,733 | year_month, country |
| `datalab_foreign_easypay_country_share` | 간편결제 국적별 비율 (연 단위, 2024~) | 11 | year_month_start, country |
| `datalab_foreign_easypay_industry_monthly` | 간편결제 업종별 소비액 (2024-01~) | 272 | year_month, industry_large |
| `datalab_region_gender_age_spending_share` | 읍면동 관광소비 성·연령 구성비 | 35,260 | year_month, region_name, gender, age_group |
| `datalab_region_gender_age_visitor_share` | 읍면동 방문자 성·연령 구성비 | 35,260 | year_month, region_name, gender, age_group |
| `datalab_industry_gender_age_spending_share` | 업종별 성별·연령별 소비 구성비 (제주시/서귀포시) | 33,620 | year_month, sigungu_name, industry_mid, gender, age_group |
| `datalab_demand_index_monthly` | 관광수요 지수 종합 + 대분류 4개 (전국평균 포함) | 410 | year_month, category_large |
| `datalab_demand_indicator_monthly` | 관광수요 지수 세부지표 43개 | 3,526 | year_month, indicator_name |

읍면동 성·연령 구성비 2개는 마이그레이션 `0003_region_gender_age`(PR #29)로 표를 만들고 2026-12-22 적재 (`data_update_log` id 159·160)

업종별 성·연령 소비 구성비와 관광수요 지수 2개는 마이그레이션 `0005_industry_demand`(PR #35)로 표를 만들고 2026-12-23 적재 (`data_update_log` id 164~166)

외국인 소비 국가별 비율 월별은 2026-12-23에 적재했습니다 (마이그레이션 `0007_foreign_country_monthly`, 2,733행). 원본은 데이터랩에서 한 달씩 받은 zip이고 `data/raw/spending/foreign_monthly/`에 받은 이름 그대로 둡니다 (파일 안에 달이 없어 이름의 `YYYYMM-YYYYMM`으로 구분).

### 참고
- 인기동네·인기관광지는 월별이 아니라 **기간 집계**(연 단위, 2026년은 01~10월)라 `year_month_start`/`year_month_end`로 표시
- 금액은 모두 **원** 단위 (`spending_krw`, `sales_krw`). 데이터랩 소비액은 원본 천원 × 1000
- `card_region_industry_sales`는 같은 연월·구분·읍면동·업종에 행이 여러 개라 항상 `SUM()`으로 집계
- `datalab_tour_spending_industry_*`의 `industry_mid='관광총소비'` 행은 총합이라 업종별 집계 땐 뺌
- `datalab_foreign_visitor_monthly`는 데이터랩 방문자 집계라 입도객(`visitor_island_monthly.foreign_visitors`)과 정의가 달라 값이 큼. 섞어 쓰지 말 것
- `datalab_foreign_spending_country_share_monthly`은 비율(%)이라 여러 달을 합칠 때 단순 평균하지 않고, 그 달 외국인 소비 금액(`datalab_tour_spending_industry_monthly`의 `관광총소비`)으로 가중 평균합니다. 이렇게 합친 1년 값은 연 단위 표와 0.1%p 안에서 같음
- `datalab_region_gender_age_*`는 비율(%)이고, 연령 구간이 관광소비(10대~80대)와 방문자수(10대 미만~70대)가 다름
- `datalab_industry_gender_age_spending_share`는 비율(%)이고 시군구별 업종 금액이 없어 **제주 전체 값으로 합칠 수 없음**. 제주시·서귀포시를 따로 보여 줄 것. 내국인·외국인 구분도 없음
- `datalab_demand_*`는 이름이 '소비액·방문자수'여도 **금액·인원이 아닌 지수**. 숙박·체류 지표는 2023-07~2024-03에 값이 끊겨 추이 비교에 쓰지 않음 ([`CLEANING.md`](CLEANING.md))
- `datalab_tour_spending_industry_daily`의 2024~2026년은 최글라라 테이블(`datalab_tour_spending_daily_2024_2026`, [`etl/README.md`](../etl/README.md))을 같은 형식으로 합친 것. 두 표를 더하면 두 번 세게 됨
- 월 단위 지출 비율 2개는 2023-12까지이고, 2024~2026년은 최글라라 테이블(`datalab_tour_spending_*_share_2024_2026`)
