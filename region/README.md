# region — 지역 관련 데이터 (홍미경)

지역 관련 데이터를 수집·정리해서 팀 DB(`jeju_db`)에 올리는 코드를 둡니다.

- **담당:** 홍미경
- **DB 테이블 이름:** 앞에 데이터 종류를 붙입니다 (`visitor_island_*`, `beach_*`, `visitjeju_place`, `marine_*`)
- **데이터 파일:** 이 폴더가 아니라 `data/`에 둡니다 (GitHub에 안 올라감)
- **공통 키:** `year_month` (`YYYY-MM`), `region_name` (행정 읍면동, 예: `노형동`)

## 파일
| 파일 | 하는 일 |
|---|---|
| `clean_data.py` | 원본 CSV·zip을 정리해서 `data/`에 CSV로 저장 (입도 관광객 월·일, 해수욕장, VISIT JEJU 장소, 연안 방문자) |
| `upload_db.py` | 정리한 CSV를 팀 DB에 업로드 (영어 컬럼 + 한국어 COMMENT, `data_update_log` 기록) |
| `geo_region.py` | 위도·경도 → 행정 읍면동 판정 (행정동 경계 GeoJSON, 처음 실행 때 자동으로 내려받음) |
| `explore_daily.py` | 일별 입도 관광객 탐색용 (빈 날 보간 확인) |
| `test_api.py` | 제주데이터허브 API 호출 테스트 (`.env`의 `JEJU_API_KEY` 필요) |

## 필요한 원본 (`data/` 아래, 각자 PC에)
| 경로 | 내용 | 받는 곳 |
|---|---|---|
| `data/raw/jeju_visitors_monthly_raw.csv` | 제주 월간 입도 관광객 | 제주관광빅데이터플랫폼 |
| `data/jeju_visitors_daily.csv` | 제주 일별 입도 관광객 | 제주관광빅데이터플랫폼 |
| `data/raw/jeju_beaches_raw.csv` | 제주특별자치도 해수욕장정보 | 공공데이터포털 |
| `data/raw/jeju_places_raw.csv` | VISIT JEJU 여행장소 | 공공데이터포털 (제주관광공사) |
| `data/raw/datalab_marine/*.zip` | 데이터랩 '연안' 화면 다운로드 (1년 단위) | 한국관광 데이터랩 |

## 실행 방법
어느 폴더에서 실행해도 저장소의 `data/`와 `.env`를 씁니다.

```powershell
pip install -r region/requirements.txt

# 1. 정리 (DB에 접속하지 않음)
python region/clean_data.py

# 2. 올릴 내용 확인 (DB에 접속하지 않음)
python region/upload_db.py --dry-run

# 3. 팀 DB에 업로드 (.env 에 비밀번호 필요, 강의실 네트워크에서만)
python region/upload_db.py --by hong --note "무엇을 왜 올리는지"
python region/upload_db.py --by hong --note "..." --only beach_visitor_yearly   # 일부 테이블만
```

## 정리 규칙 메모
- `visitjeju_place.region_name`은 **좌표 기준**입니다. 주소는 사용자 입력이라 좌표와 어긋나는 경우가 많습니다.
- 데이터랩 zip 이름의 기간은 실제 내용과 다를 수 있습니다. 코드가 zip 안의 `기준년월`로 기간을 정하고, 히트맵 합계가 월별 추이와 안 맞는 zip은 제외합니다.
- `beach_visitor_yearly`의 2026년은 언론 보도 수치(반올림, 12곳 중 5곳)입니다 (`is_approx` 열).
- 다른 사람이 올린 같은 이름의 테이블은 덮어쓰지 않습니다 (`--force`로만 가능).
