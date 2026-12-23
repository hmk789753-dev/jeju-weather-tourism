# 데이터 적재 (최글라라)

원본 파일을 읽어 팀 DB(`jeju_db`)에 올리는 스크립트와 **데이터 출처**를 정리합니다.
원본 파일은 각자 PC에만 두고 GitHub에 올리지 않습니다. 접속 정보는 레포 루트 `.env`(날씨는 `weather/.env`)에서 읽습니다.

## 다시 실행하는 방식 (팀 공통: 임시표 → UPSERT)

모든 적재 스크립트는 **몇 번을 다시 실행해도 안전**하게 같은 방식으로 올립니다. 공통 코드: [`upsert.py`](upsert.py)

1. 대상 테이블과 같은 모양의 **임시표**를 만듭니다 (트랜잭션이 끝나면 자동 삭제)
2. 원본 행을 임시표에 `COPY` 합니다
3. 기본키 기준으로 `INSERT ... ON CONFLICT (기본키) DO UPDATE` 합니다
   - 새 키는 추가하고, 값이 바뀐 행만 수정하고, 값이 같은 행은 건드리지 않습니다
4. 한 번 실행 = 한 트랜잭션. 하나라도 실패하면 아무것도 바뀌지 않습니다
5. `data_update_log`에 "원본 몇 행 → 추가·수정·그대로 몇 행"이 남습니다

| 이전 방식 | 문제 | 지금 |
|---|---|---|
| 날씨: `DROP TABLE` 후 다시 만들기 | 나중에 건 외래키·기본키·설명이 같이 지워지거나, 다른 테이블이 참조하면 실패 | 임시표 → UPSERT |
| 데이터픽: `TRUNCATE` 후 다시 넣기 | 다시 넣는 동안 테이블이 비고, 무엇이 바뀌었는지 알 수 없음 | 임시표 → UPSERT |

- **원본에서 사라진 행은 지우지 않습니다.** 원본이 줄었다면 확인한 뒤 따로 `DELETE` 합니다.
- 2026-12-17 세 스크립트를 같은 원본으로 다시 실행해 **모든 행이 "그대로"**(추가 0, 수정 0)이고, 대상 테이블 30개 내용(해시)·외래키 63개가 전과 같음을 확인했습니다.

## 실행 (레포 루트에서)

```powershell
python etl/load_ijto.py --src C:/Users/<나>/Downloads
```
```powershell
python etl/load_datalab_daily.py --src C:/Users/<나>/Downloads
```
```powershell
cd weather; python etl_weather.py --src data/raw --upload --note "메모"
```

## 데이터 출처

### 1. 날씨 — 기상청 기상자료개방포털 (`weather/etl_weather.py`)
- 출처: 기상청 기상자료개방포털 (data.kma.go.kr), 종관기상관측(ASOS) 제주 4개 지점: 제주시(184)·고산(185)·성산(188)·서귀포(189)
- 메뉴: 데이터 › 조건별분석(월·일 기온·강수·바람·습도·일조), 기후통계분석(폭염일수·열대야일수·강수일수·장마). 자세한 조건은 [`weather/README.md`](../weather/README.md)
- 정제: 이상값(센서 오류로 보이는 값)은 빈칸 처리, 보건 지표(불쾌지수·열지수·온열지수)는 계산해서 추가

| 테이블 | 내용 | 기간 | 행 수 |
|---|---|---|---|
| `weather_region_monthly` | 읍면동 × 월 날씨 (가장 가까운 관측소 값) | 2016-01 ~ 2026-10 | 5,590 |
| `weather_station_monthly` | 관측소 × 월 | 2016-01 ~ 2026-10 | 520 |
| `weather_station_daily` | 관측소 × 일 + 보건 지표 | 2016-01-01 ~ 2026-10-31 | 15,828 |
| `weather_monsoon` | 연도 × 관측소 장마 | 2016 ~ 2026 | 44 |
| `weather_coldwave_daily` | 제주(184) × 겨울 하루 체감온도·한파특보·영향예보 (`weather/etl_coldwave.py`, 표는 마이그레이션 0006) | 2020-12 ~ 2026-02 (12·1·2월) | 541 |
| `weather_station`, `region_weather_station` | 관측소 4곳 좌표, 읍면동 43곳 ↔ 가장 가까운 관측소 | - | 4, 43 |

### 2. 관광 — 제주관광빅데이터플랫폼 (`etl/load_ijto.py`, 21개)
- 출처: 제주관광빅데이터플랫폼 데이터픽. 파일 이름 앞 번호는 데이터픽 자료 번호
- SKT 유동인구·리 단위 방문객·부속섬 방문객은 같은 플랫폼에서 따로 받은 파일
- 내용이 같은 원본 3쌍(성별/연령대, 내비게이션 도착/차량 도착 등)은 하나만 적재
- 모든 테이블 `year_month` → `dim_month` 외래키, 읍면동이 있으면 `adm_cd` → `dim_region` 외래키

| 테이블 | 내용 | 원본 파일 | 기간 | 행 수 |
|---|---|---|---|---|
| `ijto_foreign_visitor_country_monthly` | 국가별 외국인 입도객 (월) | `ijto/19_*.csv` | 2016-01 ~ 2026-10 | 1,560 |
| `ijto_domestic_visitor_purpose_monthly` | 방문 목적별 내국인 입도객 (월) | `ijto/20_*.csv` | 2016-01 ~ 2026-10 | 780 |
| `ijto_domestic_visitor_type_monthly` | 방문 형태별 내국인 입도객 (월, 개별/패키지 등) | `ijto/40_*.csv` | 2016-01 ~ 2026-10 | 390 |
| `ijto_visitor_origin_sigungu_monthly` | 제주 방문 관광객 거주지 분포 (월 × 거주 시군구) | `ijto/23_*.csv` | 2019-01 ~ 2026-10 | 21,342 |
| `ijto_visitor_gender_age_monthly` | 제주 방문객 성별·연령대 (월) | `ijto/89_*.csv` | 2019-01 ~ 2026-10 | 1,316 |
| `ijto_air_monthly` | 제주 항공 운항·여객 (월) | `ijto/50_*.csv` | 2023-01 ~ 2026-09 | 44 |
| `ijto_ferry_monthly` | 제주 여객선 이용객 (월) | `ijto/52_*.csv` | 2023-01 ~ 2026-09 | 45 |
| `ijto_cruise_ship_monthly` | 크루즈 입항 선박별 승객 (월, 입항 연월 기준) | `ijto/59_*.csv` | 2024-01 ~ 2026-12 | 337 |
| `ijto_cruise_foreign_country_monthly` | 외국인 크루즈 입도객 국가별 (월) | `ijto/49_*.csv` | 2016-01 ~ 2026-12 | 1,452 |
| `ijto_charter_bus_monthly` | 전세버스 가동률 (월) | `ijto/56_*.csv` | 2023-01 ~ 2025-11 | 35 |
| `ijto_navigation_arrival_region_monthly` | 내비게이션 도착 건수 읍면동별 (월) | `ijto/46_*.csv` | 2021-01 ~ 2026-10 | 3,009 |
| `ijto_oreum_arrival_monthly` | 오름별 차량 도착 수 (월) | `ijto/91_*.csv` | 2021-01 ~ 2026-10 | 6,276 |
| `ijto_gotjawal_arrival_monthly` | 곶자왈별 차량 도착 수 (월) | `ijto/92_*.csv` | 2021-01 ~ 2026-10 | 404 |
| `ijto_hallasan_visitor_monthly` | 한라산 탐방객 (월) | `ijto/53_*.csv` | 2021-01 ~ 2026-09 | 68 |
| `ijto_golf_visitor_monthly` | 골프장 내장객 (월, 도내 / 도외 및 외국인) | `ijto/54_*.csv` | 2023-01 ~ 2026-09 | 84 |
| `ijto_foreign_card_region_monthly` | 외국인 관광객 출신 권역별·업종별 카드 소비 (월) | `ijto/55_*.csv` | 2020-01 ~ 2026-10 | 2,752 |
| `ijto_foreign_spending_country_monthly` | 국가별·업종별 외국인 카드 소비 (월) | `ijto/60_*.csv` | 2020-01 ~ 2026-10 | 334,794 |
| `ijto_dining_price_monthly` | 제주 외식 물가 메뉴별 (월) | `ijto/63_*.csv` | 2016-01 ~ 2026-08 | 1,024 |
| `skt_floating_population_monthly` | SKT 읍면동별 유동인구 (월, 제주관광빅데이터플랫폼 제공) | `제주 SKT*.csv` | 2019-01 ~ 2026-09 | 3,999 |
| `ijto_ri_visitor_monthly` | 리 단위 내·외국인 방문객 (월, 12개 읍면) | `제주도 리 단위 내외국인 방문객*.csv` | 2025-01 ~ 2026-09 | 2,541 |
| `ijto_island_visitor_monthly` | 부속섬 5곳 방문객 (월) | `제주 부속섬 방문객 현황*.csv` | 2023-01 ~ 2026-09 | 220 |

### 3. 관광 소비 — 한국관광 데이터랩 (`etl/load_datalab_daily.py`)
- 출처: 한국관광 데이터랩 (datalab.visitkorea.or.kr) › 지역별 관광지출액, 제주특별자치도, 월별 zip 68개 (2024-01 ~ 2026-10 × 내국인·외국인)
- zip 하나에 CSV 3개(관광소비 추이, 업종별 지출액, 지역별 지출액). 소비액은 천원 → 원으로 바꿔 저장
- 2018~2023년 같은 자료는 김경철 테이블(`datalab_tour_spending_*`)에 있고, 여기 `_2024_2026` 테이블과 합치지 않습니다

| 테이블 | 내용 | 기간 | 행 수 |
|---|---|---|---|
| `datalab_tour_spending_daily_2024_2026` | 일별 × 중분류 관광 소비액 (원) | 2024-01 ~ 2026-10 | 45,468 |
| `datalab_tour_spending_industry_share_2024_2026` | 업종 대·중분류 지출 비율 (월) | 2024-01 ~ 2026-10 | 1,428 |
| `datalab_tour_spending_sigungu_share_2024_2026` | 제주시/서귀포시 지출 비율 (월) | 2024-01 ~ 2026-10 | 136 |

### 4. 인기관광지 — 한국관광 데이터랩 (`etl/collect_datalab_popular.py` → `etl/load_datalab_popular.py`)
- 출처: 한국관광 데이터랩 › 지역별 분석 › 지역별 관광 현황(`getAreaDataForm.do`) › **인기관광지** 탭, 제주특별자치도, 월간
- 화면 안내는 "2020년 1월부터"지만 2018-01로 조회해도 자료가 나와 2018-01부터 받음 (2026-12-17 확인)
- 수집: 화면이 부르는 `/visualize/getTempleteData.do`를 그대로 부름 (로그인 필요 없음). 순위는 기간을 넓히면 합산 순위가 돼서 **한 달씩**
- **차단 안 당하게**: 요청 사이 5~10초 무작위 대기, 60건마다 10분 휴식, 응답이 느려지거나 오류가 나면 대기를 늘림(최대 6배, 계속 느리면 20분 휴식), 403·429·HTML 응답이면 바로 멈춤. 받은 달은 `data/raw/datalab_popular/raw/`에 저장돼 다시 실행하면 이어서 받음. 요청별 응답시간은 `monitor_log.csv`

| 테이블 | 내용 | qid | 기간 |
|---|---|---|---|
| `datalab_popular_spot_monthly` | 인기관광지 월별 Top 100 (내비게이션 목적지 검색 수), 전체·현지인·외지인 | `LN_03_01_038`·`_036`·`_037` | 2018-01 ~ 2026-11 |

```powershell
python etl/collect_datalab_popular.py --test
```
```powershell
python etl/collect_datalab_popular.py
```
```powershell
python etl/load_datalab_popular.py --by choi --note "데이터랩 인기관광지 2018~2026"
```
- **2026-12-21 삭제**: 유료관광지 입장객(`datalab_paid_attraction_monthly`, 2018-01~2025-12, 7,527행)은 표를 DROP 하고 원본 JSON 27개도 지움. 어디 감나 '실제로 가는 곳'은 아래 4-1 중심 관광지로 바꿈

### 4-1. 중심 관광지 — 한국관광 데이터랩 (`etl/collect_datalab_center.py` → `etl/load_datalab_center.py`, 2026-12-21)
- 출처: 한국관광 데이터랩 › 지역별 관광 현황 › **중심-연관관광지**(`getTourLocalDataForm.do`), **제주특별자치도 전체(SGG_CD=50)**, 월간
- 내용: 내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳 상위 100곳/월. `centrality` = 연결 중심성(클수록 여행 동선의 중심). **방문객 수가 아님**
- 기간: 2020-01 ~ 2026-10 (팀 통일 기간), 한 달 = 요청 1건 = 82건
- 수집: 화면이 표를 받을 때 부르는 `/visualize/getTempleteData.do`(qid `LN_03_01_043`)를 그대로 부름 (로그인 다운로드 아님). 차단 방지는 4번과 같음(같은 코드 재사용). 원본은 `data/raw/datalab_center/raw/`, 합본 `center_spot_monthly.csv`, 요청 기록 `monitor_log.csv`
- API(`/api/season/center-spots`)는 공항·항구·여객터미널·선착장(교통 거점)과 숙박을 빼고 씀

| 테이블 | 내용 | qid | 기간 |
|---|---|---|---|
| `datalab_center_spot_monthly` | 제주 월별 중심 관광지 상위 100곳 (이름·시군구·분류·연결 중심성·좌표) | `LN_03_01_043` | 2020-01 ~ 2026-10 |

```powershell
python etl/collect_datalab_center.py --test
```
```powershell
python etl/collect_datalab_center.py
```
```powershell
python etl/load_datalab_center.py --by choi --note "데이터랩 중심 관광지 2020~2026"
```

### 5. 매달 자동 갱신 — 공공 API (`etl/update_monthly.py`, 홍미경, 2026-12-22)
- CSV를 내려받지 않고 API로 **끝난 달까지의 새 달만** 추가합니다. 이미 DB에 있는 달은 바꾸지 않습니다
- 실행: 홍미경 PC의 윈도우 작업 스케줄러가 매달 5일에 돌립니다. 그 PC가 켜져 있고 팀 DB에 연결돼야 합니다
- 키: 레포 루트 `.env`의 `DATA_GO_KR_KEY`(기상청) · `JEJU_DATAHUB_KEY`(제주데이터허브)

| 자료 | 출처 | 테이블 |
|---|---|---|
| 입도객 | 제주데이터허브 API (통계가 2개월쯤 늦게 올라옴) | `visitor_island_monthly` |
| 국가별 외국인 입도객 | 제주데이터허브 API | `ijto_foreign_visitor_country_monthly` |
| 날씨 | 기상청 ASOS API | `weather_station_daily`, `weather_station_monthly`, `weather_region_monthly` |

확인만 하기 (DB를 바꾸지 않음):
```powershell
python etl/update_monthly.py
```
이미 있는 달을 API로 다시 계산해 DB와 비교하기:
```powershell
python etl/update_monthly.py --check 2026-08 2026-10
```
새 달을 팀 DB에 추가하기:
```powershell
python etl/update_monthly.py --upload --by <이름> --note "2026-11 자동 갱신"
```

### 6. 기준표
- `dim_month`(연월), `dim_region`(제주 읍면동 43곳, 행정동 코드 `adm_cd`): 팀 공통 키를 맞추려고 만든 표.

### 다른 팀원 테이블
- 입도객·지역·해수욕장·장소(홍미경), 카드·데이터랩 소비·외래객·읍면동 성연령(김경철, 수집·정제·적재 코드 [`spending/`](../spending/README.md)), 렌터카(강경식, 12-21 삭제) 테이블의 출처는 각자 폴더 README(`region/`, `spending/`, `rentcar/`)에 있습니다

> 행 수·기간은 2026-12-17 DB 기준입니다.
