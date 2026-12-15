# spending — 소비 관련 데이터 (김경철)

소비 관련 데이터를 수집·정리해서 팀 DB(`jeju_db`)에 올리는 코드를 둡니다.

- **담당:** 김경철
- **DB 테이블 이름:** 앞에 데이터 종류를 붙입니다 (`card_*`, `bccard_*`, `datalab_*`)
- **데이터 파일:** 이 폴더가 아니라 `data/`에 둡니다 (GitHub에 안 올라감)
- **공통 키:** `year_month` (`YYYY-MM`), `region_name` (행정 읍면동, 예: `노형동`)

## 파일
| 파일 | 하는 일 |
|---|---|
| `backend/app/routers/spending.py` | 소비 API (`/api/spending/...`), 명세는 [API 명세](../docs/04_API_명세.md) |

## 실행 방법
(정해지면 적어 주세요)
