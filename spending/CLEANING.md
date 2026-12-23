# 정제 기록 (spending/)

정제 스크립트(`spending/clean_*.py`)가 원본을 어떻게 바꾸는지 적습니다. 결과 CSV는 `data/processed/spending/`에 생기고 GitHub에 올리지 않습니다.

## 정제 데이터 (데이터랩 관광소비 2018-01 ~ 2026-10)

`python spending/clean_datalab_spending.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/spending_yearly/` 의 `YYYYMM_YYYYMM내국인|외국인` 폴더 18개.

| 파일 | 내용 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_tour_spending_industry_monthly.csv` | 월별 업종(중분류)별 관광 소비액 | 4,664 | year_month, visitor_type, industry_mid |
| `datalab_tour_spending_industry_share.csv` | 연도별 업종 지출 비율 (대분류·중분류) | 378 | year_month_start, visitor_type, industry_mid |
| `datalab_tour_spending_sigungu_share.csv` | 연도별 제주시·서귀포시 지출 비율 | 36 | year_month_start, visitor_type, sigungu_name |

### 컬럼

| 컬럼 | 원본 컬럼 | 설명 |
|---|---|---|
| year_month | 기준년월 | `202001` → `2020-01` |
| year_month_start / year_month_end | (폴더명) | 비율 파일의 집계 기간. 2026년은 `2026-01`~`2026-10` |
| visitor_type | (폴더명) | 내국인 / 외국인 |
| industry_large | 대분류 | 쇼핑업, 숙박업, 식음료업, 여가서비스업, 여행업, 운송업, 의료웰니스업. 총합 행은 `전체` |
| industry_mid | 중분류 | 21개 업종(외국인은 카지노·의료관광 포함 23개) + `관광총소비` |
| spending_krw | 소비액(천원) | **원 단위** 정수 (천원 × 1000, `2.5E8` 같은 지수표기 해제) |
| large_share_pct / mid_share_pct | 대분류·중분류 지출액 비율 | % (중분류 비율은 대분류 안에서의 비율) |
| sigungu_name | 기초지자체 명 | 제주시 / 서귀포시 |
| share_pct | 기초지자체 지출액 비율(%) | % |

### 정제 내용
- 뺀 컬럼: `광역지자체`(전부 제주특별자치도)
- 월별 파일에 없던 `대분류`를 업종별 파일에서 붙임
- 연월 정렬 (원본은 월 순서가 섞여 있음)
- 검증: 중복 0건, 결측 0건, 업종 합계 = 관광총소비(오차 0.01% 이내), 폴더 기간 밖 연월 0건
- 0원 3건(외국인 카지노 2020-05·06·12)은 코로나 휴업으로 보고 그대로 둠
- 이상값 점검(업종별 중앙값의 5배 초과 / 0.2배 미만): 음수 0건. 튀는 값은 2020~2022년 코로나 급감(특히 외국인 면세점·카지노·호텔)과 2023년 이후 외국인 회복 구간에 몰려 있어 실제 추세로 보고 수정하지 않음
- 원본 금액의 지수표기(`2.55955486E8`)는 유효숫자 9자리이고, 최댓값이 3.69억 천원(1E9 미만)이라 반올림 손실 없음
- 비율 합계: 시군구 = 100.0%, 대분류 합 99.8~100.2%, 대분류 안 중분류 합 99.9~100.1% (원본 소수 1자리 반올림 오차)
- 관광총소비 값은 기존 `datalab_tour_spending_monthly`(2020년~)와 같음. 이 데이터는 **2018~2019년이 추가**되고 업종별로 나뉜 것

### SQL에서 쓸 때
- 업종별 분석은 `WHERE industry_mid <> '관광총소비'` 로 총합 행을 빼고 집계
- 내·외국인 소비가 비율 파일에서 대분류별로 반복 저장됨(대분류 비율이 중분류 행마다 있음) → 대분류만 볼 땐 `DISTINCT`

## 정제 데이터 (데이터랩 관광소비 일별 2021-01-01 ~ 2023-12-31)

`python spending/clean_datalab_spending_daily.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/spending_daily/` 의 `... 내국인|외국인` 월별 폴더 72개 (36개월 × 2).

| 파일 | 내용 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_tour_spending_industry_daily.csv` | 일별 업종(중분류)별 관광 소비액 | 48,180 | base_date, visitor_type, industry_mid |
| `datalab_tour_spending_industry_share_monthly.csv` | 월별 업종 지출 비율 (대분류·중분류) | 1,512 | year_month, visitor_type, industry_mid |
| `datalab_tour_spending_sigungu_share_monthly.csv` | 월별 제주시·서귀포시 지출 비율 | 144 | year_month, visitor_type, sigungu_name |

### 정제 내용
- 폴더 이름 형식이 제각각이라(`202101_0131`, `2021101_20211130`, `2022601_0630`, `20230901_0931`) 기간은 **파일 안의 날짜**로 판별. 폴더마다 한 달·모든 날짜가 있는지, 같은 달 폴더가 둘인지 검사
- 기준일 `20210101` → `base_date` `2021-01-01`, `year_month` `2021-01` 같이 저장
- 금액: 천원 × 1000 → 원 단위 정수
- **결측 처리:** 외국인 일부 업종(수상운송, 캠핑장/펜션, 관광유원시설 등)은 소비가 없는 날 행 자체가 없음 → 0원으로 채우고 `is_filled=true` (961행). 일별 합계가 월별 값과 ±0.16% 안에서 같아서(1,584개 조합 전부) 가려진 값이 아니라 소비 없음으로 판단
- 원본에 0으로 적힌 값(684행)은 그대로 0, `is_filled=false`
- 검증: 빈 값 0건, 중복 0건, 음수 0건, 매일 업종 합계 = 관광총소비(0.01% 이내), 시군구 비율 합 100%, 대분류 비율 합 99.8~100.2%
- 이상값: 그 달 평균의 8배를 넘는 날은 1건(2022-11-10 외국인 카지노 6.3억 원). 카지노 특성상 가능한 값이라 유지

## 정제 데이터 (데이터랩 외래객 지역별 방한현황 - 제주, 2020-01 ~ 2026-10)

`python spending/clean_datalab_foreign.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/foreign/` 의 `제주_방문자수_202001-202610/`, `제주_관광소비_202001-202610/` (연도별 하위 폴더 7개씩).

| 파일 | 원본 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_foreign_visitor_monthly.csv` | 외국인 방문자수 | 82 | year_month |
| `datalab_foreign_visitor_country_share.csv` | 국가별 외국인 방문 현황 | 174 | year_month_start, country |
| `datalab_foreign_spending_country_share.csv` | 국가별 관광소비 유형 | 236 | year_month_start, country |
| `datalab_foreign_easypay_country_share.csv` | 외국인 간편결제 국적별 관광소비 (2024~) | 11 | year_month_start, country |
| `datalab_foreign_easypay_industry_monthly.csv` | 외국인 간편결제 업종별 관광소비 추이 (2024~) | 272 | year_month, industry_large |

### 정제 내용
- 올리지 않은 파일 3종(기존 팀 테이블과 값이 같음, 스크립트가 매번 검증):
  - 관광소비 유형 = `datalab_tour_spending_industry_share` 외국인 행 (154행 전부 일치)
  - 외국인 관광소비 추이(백만원) = 기존 외국인 `관광총소비` ÷ 100만 반올림 (82개월 전부 일치)
  - 업종별 관광소비 추이(대분류, 천원) = 기존 외국인 중분류를 대분류로 합한 값 (±1천원 반올림 차이), `전체` = `관광총소비`
- 국가 표기를 팀 `ijto_*_country_monthly` 테이블에 맞춤: `싱가포르`→`싱가폴`, 방문자 파일 `오스트레일리아`→`호주`(소비 파일 표기)
- 연월 `202001` → `2020-01`, 비율 파일 기간은 폴더명(`YYYYMM-YYYYMM`)으로 `year_month_start/end`
- 금액: 간편결제 천원 × 1000 → 원. 방문자 수 `484742.0` → 정수
- 결측: 빈 값 0건. 비율 파일에서 연도에 따라 빠진 국가(2021 방문 호주, 2023·2026 소비 러시아, 2024 간편결제 대만)는 원본대로 행 없음. 간편결제 업종별 2024-01·03 여가서비스업은 행이 없어 0원 + `is_filled=true` (업종 합 = 전체로 확인)
- 검증: 중복 0건, 음수 0건, 폴더 기간 밖 연월 0건, 국가 비율 합 99.8~100.2%
- 주의: 데이터랩 외국인 방문자 수는 입도객 통계(`visitor_island_monthly.foreign_visitors`)와 정의가 달라 3배 이상 큼. 두 값을 섞어 쓰지 말 것

## 정제 데이터 (데이터랩 읍면동별 성·연령 구성비 - 관광소비/방문자수, 2020-01 ~ 2026-10)

`python spending/clean_datalab_region_gender_age.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/region_gender_age/` 의 `제주_읍면동_성연령별_관광소비_202001-202610/`, `제주_읍면동_성연령별_방문자수_202001-202610/` (월별 하위 폴더, CSV 4종씩. 파일명 앞 다운로드 시각 접두어는 있기도 없기도 하고, 같은 종류가 두 벌인 달은 내용이 같음을 확인 후 하나만 씀).

| 파일 | 원본 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_region_gender_age_spending_share.csv` | 성별/연령별 소비금액 구성비 | 35,260 (82개월×43동×10) | year_month, region_name, gender, age_group |
| `datalab_region_gender_age_visitor_share.csv` | 성별/연령별 방문자 구성비 | 35,260 (82개월×43동×10) | year_month, region_name, gender, age_group |

### 정제 내용
- 올리지 않은 파일: `구성비 순위`·`구성비 히트맵` (두 파일이 같고, 값 = 성별 구성비 남성 값. 방문자수 11개월만 0.01 반올림 차이)
- 긴 형식 한 표: 성별 행은 `age_group='전체'`, 연령 행은 `gender='전체'`. 읍면동·월마다 성별 합 100, 연령 합 100 (±0.1 검증)
- 연령 구간: 관광소비 10대~80대, 방문자수 10대 미만~70대 (원본 구간이 다름, 그대로 둠)
- 결측: 관광소비 연령 구간이 없는 103행(추자면 등 소규모 동의 10대·80대)은 0% + `is_filled=true`
- 기간: 82개월 모두 있음 (처음 받을 때 빠졌던 관광소비 2022-02~2024-04, 방문자수 2022-02~2024-03 을 다시 받아 채움). 빠진 달·다른 달과 값이 똑같은 달이 있으면 스크립트가 중단
- 읍면동 43개 모두 `dim_region` 에 있음, `adm_cd` 는 행안부 10자리

## 정제 데이터 (데이터랩 업종별 성·연령 소비 구성비, 2020-01 ~ 2026-10)

`python spending/clean_datalab_industry_gender_age.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/industry_gender_age/` 의 성별·연령별 CSV 2개.

| 파일 | 행 수 | 키 |
|---|---:|---|
| `datalab_industry_gender_age_spending_share.csv` | 33,620 (성별 6,724 + 연령 26,896) | year_month, sigungu_name, industry_mid, gender, age_group |

### 정제 내용
- 긴 형식 한 표: 성별 행은 `age_group='전체'`, 연령 행은 `gender='전체'` (읍면동 구성비 표와 같은 방식)
- 업종 20개 + `관광총소비`. 이름은 `datalab_tour_spending_industry_monthly.industry_mid`(내국인)와 모두 같음
- 결측: 원본에 없는 연령 구간 587행은 0% + `is_filled=true` (나머지 합이 이미 100%)
- 서귀포시 렌터카는 82개월 모두 원본에 없어 행을 만들지 않음
- 검증: 중복 0건, 성별 합·연령 합 100 (±0.1), 82개월 모두 있음
- 주의: 내국인·외국인 구분이 없는 자료 (데이터랩 화면에서도 확인). 화면에 쓸 때 "내국인"으로 적지 않고 "내·외국인 구분 없음"으로 표시

## 정제 데이터 (데이터랩 관광수요 지수, 2020-01 ~ 2026-10)

`python spending/clean_datalab_demand_index.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/demand_index/` 의 CSV 3개.

| 파일 | 원본 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_demand_index_monthly.csv` | 1 종합 지수 + 2 대분류 | 410 (82개월×5) | year_month, category_large |
| `datalab_demand_indicator_monthly.csv` | 3 세부지표 | 3,526 (82개월×43) | year_month, indicator_name |

### 정제 내용
- 종합 지수는 `category_large='종합'`, 전국평균은 원본에 없어 빈칸
- 세부지표 이름의 띄어쓰기만 맞춤 (`역사관광 유형 검색량` → `역사관광유형 검색량`). 값은 그대로
- 주의: `숙박 비중`이 2023-06 120.66 → 2023-07 62.29, 2024-03 61.68 → 2024-04 105.06 으로 끊김 (2박·3박 방문자수도 같은 때). 집계 기준이 바뀐 것으로 보여 이 구간을 걸친 추이 비교에 쓰지 않음. 이 값이 들어가는 `관광 수요 강도`도 같음
- 쇼핑업·식음료 소비액 지수는 거의 변하지 않아(최근 3년 표준편차 0.01) 업종 비교에는 실제 금액 표를 씀

## 정제 데이터 (데이터랩 외국인 관광소비 국가별 비율 월별, 2020-01 ~ 2026-10)

`python spending/clean_datalab_foreign_country_monthly.py` 로 다시 만들 수 있습니다. 원본: `data/raw/spending/foreign_monthly/` 의 한 달짜리 zip·폴더 82개 (압축을 풀 필요 없음).

| 파일 | 원본 | 행 수 | 키 |
|---|---|---:|---|
| `datalab_foreign_spending_country_share_monthly.csv` | 국가별 관광소비 유형 | 2,733 (82개월) | year_month, country |

### 정제 내용
- 원본 파일 안에 달이 없어 받은 폴더·zip 이름의 기간(`YYYYMM-YYYYMM`)으로 `year_month`를 만듦. 이름을 바꾸면 안 됨
- 국가 표기는 팀 `ijto_*_country_monthly` 테이블에 맞춤: `싱가포르`→`싱가폴`
- 검증: 82개월이 하나씩 모두 있음, 달 안 국가 중복 0건, 달마다 비율 합 100 (±0.5), 함께 받은 업종별 금액 = 기존 월별 표, 소비 금액으로 가중 평균한 값 = 연 단위 표 (0.1%p 이내)
- 주의: 비율(%)만 있고 국가별 금액은 없음. 여러 달을 합칠 때는 단순 평균하지 않고 그 달 외국인 소비 금액으로 가중 평균
