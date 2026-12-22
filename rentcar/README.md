# rentcar — 렌트카 관련 데이터 (강경식)

> **2026-12-21 사용 안 함.** 렌터카 데이터는 화면에서 쓰지 않기로 해서 DB 표 `rentcar_operation_monthly`와 API `/api/rentcar`를 지웠습니다 (마이그레이션 `db/migrations/versions/0002_drop_rentcar.py`). 지우기 전 데이터는 홍미경 PC `data/backup/`에 CSV로 있습니다.

렌트카 관련 데이터를 수집·정리해서 팀 DB(`jeju_db`)에 올리는 코드를 둡니다.

- **담당:** 강경식
- **DB 테이블 이름:** 앞에 데이터 종류를 붙입니다 (예: `rentcar_*`)
- **데이터 파일:** 이 폴더가 아니라 `data/`에 둡니다 (GitHub에 안 올라감)
- **공통 키:** `year_month` (`YYYY-MM`), `region_name` (행정 읍면동, 예: `노형동`)

## 파일
| 파일 | 하는 일 |
|---|---|
| (코드를 올리면 적어 주세요) | |

## 실행 방법
(정해지면 적어 주세요)
