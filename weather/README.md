# 제주 날씨 데이터 → 팀 DB 업로드

이 스크립트는 기상청에서 받은 제주 날씨 CSV를 정제합니다. 정제한 데이터를 **읍면동 × 연월** 단위로 팀 PostgreSQL에 올립니다.

- 기간: 2016-01 ~ 2026-10
- 관측소: 기상청 ASOS 4곳 (제주시·고산·성산·서귀포)

## 1. 준비

아래 명령은 모두 이 `weather` 폴더에서 실행합니다.

```powershell
cd weather
pip install -r requirements.txt
```

1. `.env.example`을 복사해 `.env`를 만듭니다.
2. DB 담당자가 공유한 IP, 포트, 비밀번호를 `.env`에 채웁니다.
3. 기상청 원본 CSV는 `data/raw/` 폴더에 넣습니다. 파일 이름은 바꾸지 않아도 됩니다.

| 원본 | 기상자료개방포털 메뉴 | 조건 |
|---|---|---|
| 기온·강수량·바람·습도·일조일사 (월) | 데이터 › 조건별분석 | 지상, 검색구분 **월**, 4개 지점 |
| 기온·강수량·바람·습도·일조일사 (일) | 데이터 › 조건별분석 | 지상, 검색구분 **일**, 4개 지점 |
| 폭염일수, 열대야일수, 강수일수, 장마 | 기후통계분석 | 제주 지점 |
| 한파 (달별 zip, 로그인 필요) | 데이터 › 날씨 이슈별 데이터 › 한파 | 겨울 달, 2020-11부터. `etl_coldwave.py`로 따로 적재 |

## 2. 실행

```powershell
# 정제 결과만 CSV로 확인 (DB에 접속하지 않음)
python etl_weather.py --src data/raw --csv output
```

```powershell
# 팀 DB에 업로드 (이력 메모 필수로 남기기)
python etl_weather.py --src data/raw --upload --note "처음 업로드"
```

- 다시 올려도 안전합니다: **임시표 → UPSERT** 방식이라 테이블을 지우지 않고, 값이 바뀐 행만 고치고 새 행만 추가합니다 (외래키·설명이 그대로 남음). 팀 공통 방식과 데이터 출처는 [`etl/README.md`](../etl/README.md)
- 업로드할 때마다 `data_update_log` 테이블에 누가, 언제, 몇 행을, 어떤 메모로 올렸는지 남습니다.

## 3. 만들어지는 테이블

| 테이블 | 단위 | 행 수 | 용도 |
|---|---|---|---|
| **weather_region_monthly** | 연월 × 읍면동 | 5,590 | **다른 팀 데이터와 연결하는 메인 테이블** |
| weather_station_monthly | 연월 × 관측소 | 520 | 관측소 원래 값 |
| weather_station_daily | 날짜 × 관측소 | 15,828 | 일별 값 + 보건 지표 |
| weather_monsoon | 연도 × 관측소 | 44 | 장마 시작·종료일, 강수량 |
| weather_coldwave_daily | 날짜 (제주 184) | 541 | 겨울 최저체감온도, 한파특보, 영향예보 (마이그레이션 0006) |
| region_weather_station | 읍면동 | 43 | 읍면동 ↔ 가장 가까운 관측소 연결표 |
| weather_station | 관측소 | 4 | 관측소 이름·좌표 |
| data_update_log | 업로드 1회 | - | 수정 이력 |

모든 테이블과 컬럼에 한국어 설명(`COMMENT`)이 달려 있습니다. DBeaver나 pgAdmin에서 테이블을 열면 볼 수 있습니다.

### 공통 키

- `year_month`: 연월. 기본 형식은 `2025-08`입니다. 팀에서 `202508`로 정하면 `etl_weather.py` 맨 위의 `YM_FORMAT = 'YYYYMM'`으로 바꿉니다.
- `region_name`: 읍면동 이름 (예: `노형동`). 행정동 코드 `adm_cd`도 같이 들어 있습니다.

```sql
-- 예: 다른 팀 유동인구 테이블과 연결
SELECT p.*, w.avg_temp_c, w.rain_mm, w.discomfort_index
FROM   skt_floating_pop p
JOIN   weather_region_monthly w
  ON   w.year_month = p.year_month AND w.region_name = p.region_name;
```

### 주요 컬럼

| 컬럼 | 뜻 |
|---|---|
| avg_temp_c / max_temp_c / min_temp_c | 평균 / 최고 / 최저 기온 (℃) |
| rain_mm, rain_days | 강수량 (mm), 강수일수 |
| heatwave_days, tropical_night_days | 폭염일수 (최고 33℃↑), 열대야일수 |
| avg_humidity_pct, avg_wind_ms, sunshine_hr | 습도 (%), 풍속 (m/s), 일조시간 |
| discomfort_index | 불쾌지수 (68 미만 낮음 / 75 이상 높음 / 80 이상 매우 높음) |
| heat_index_c, wbgt_c, summer_apparent_temp_c … | 열지수, 온열지수 등 보건 지표 |

## 4. 알아 둘 점

- **읍면동 값은 가장 가까운 관측소 값입니다.**
  - 날씨 관측소는 4곳뿐이라 읍면동마다 실제로 관측한 값이 아닙니다.
  - 예를 들어 노형동과 연동은 같은 제주시 관측소 값을 씁니다.
  - 어느 관측소인지는 `station_name` 컬럼에 있습니다.
- **보건 지표**(불쾌지수, 열지수 등)는 기상청 기후변화 상황지도의 산식으로 계산했습니다.
  - 일 자료로 날마다 계산한 뒤 월평균을 냈습니다.
  - 누적폭염강도만 월 합계, 최대폭염강도만 월 최댓값입니다.
- 일 자료에서 강수량이 빈칸인 날은 비가 오지 않은 날(0mm)로 넣었습니다.

## 5. 전처리 규칙 (결측치 → 이상값 → 표준화 → 매핑)

| 단계 | 규칙 |
|---|---|
| 결측치 | 강수량 빈칸만 0mm로 채움. 나머지 빈칸은 추정해서 채우지 않고 NULL. 월평균은 빈 날을 빼고 계산 |
| 이상값 | 최저습도 5% 미만 → NULL (4일: 성산 2021-03-30·04-08, 서귀포 2018-04-13·2019-01-26). 월 최저습도는 정상인 날의 최솟값으로 다시 계산 |
| | 일 평균풍속 0.0 → NULL (2일: 고산 2018-06-02·03, 같은 날 순간풍속은 있음) |
| | 최고 < 최저기온, 습도 0~100 밖, 기온·강수 범위 밖: 0건 |
| 표준화 | 컬럼 영어 snake_case + 한국어 설명, 날짜 `YYYY-MM-DD`, 연월 `YYYY-MM`, 관측소 '제주' → '제주시' |
| 매핑 | 43개 읍면동 중심점에서 가장 가까운 관측소 값 사용 |

- 일사량은 성산(전 기간)·서귀포(약 3,000일)가 비어 있어 분석에 쓰지 않는 것이 좋습니다.
- 이상값 규칙은 `etl_weather.py`의 `OUTLIER_RULES`에 있습니다.
- **데이터 파일(CSV)과 `.env`는 GitHub에 올리지 않습니다.** `.gitignore`에 들어 있습니다.
