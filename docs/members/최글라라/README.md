# 최글라라 진행 상황

- **담당:** 날씨 데이터 관리, 팀 DB 구축·운영, pgAdmin 그룹 생성·관리, 백엔드 API(날씨·분석·조회·AI 인사이트), 팀 ERD 설계
- **브랜치 / 코드 폴더:** `choi` / `weather/`, `backend/`
- **DB 테이블:** `weather_region_monthly`(메인), `weather_station_monthly`, `weather_station_daily`, `weather_monsoon`, `region_weather_station`, `weather_station`, `data_update_log`, 기준표 `dim_month`, `dim_region`

## 진행 기록 (최근 날짜가 위)

| 날짜 | 한 일 | 다음 할 일 | 막힌 점 / 도움 필요 |
|---|---|---|---|
| 2026-12-15 | **백엔드 API 구현** (kkc의 FastAPI 뼈대 위에 추가)<br>- 날씨 API 7개 (`/api/weather`: 관측소·읍면동 목록, 읍면동·관측소·제주 평균 월별, 관측소 일별, 장마)<br>- 날씨 × 관광 결합 분석 API 4개 (`/api/analysis`: 입도객, 지역 소비, 상관계수, 날씨 조건별 입도객). 같은 달 평균과 비교해 계절 효과를 뺌<br>- 입도객·지역·렌터카 조회 API (`/api/visitors`, `/api/region`, `/api/rentcar`)<br>- AI 인사이트 API (`/api/insights`): 분석 API 집계값만 프롬프트에 넣어 교육용 AI 서버를 호출, JSON 정리, preview 모드<br>- 공통 요청 로그(`backend/logs/app.log`), 422·500 예외 처리, CORS<br>- 테스트 39개 작성, 전부 통과<br>**팀 ERD 설계·DB 적용**<br>- 기준표 `dim_month`, `dim_region` 신설, 기본키 12개, 외래키 27개 (적용 전 `pg_dump` 백업)<br>- pgAdmin ERD에서 선 없이 보이는 테이블 5개와 그 이유를 `02_ERD.md`에 정리<br>**PR #1~#5 main 병합** (kkc 백엔드 뼈대 포함), API 명세·아키텍처·역할 분담표 갱신<br>**개인 작업 (GitHub 미반영)**<br>- ERD 연습 DB(`erd_practice_choi`): 팀 DB 구조만 복사해 외래키 연습<br>- 인사이트 대시보드(`dashboard/`): 팀 DB 테이블 30개를 10개 주제(기후, 날씨 충격, 입도객, 업종별 소비, 지역, 야간관광, 바다, 렌터카 등)로 시각화 | AI 서버 실제 응답 확인 후 인사이트 문구 점검, 대시보드 팀 공유·main 반영 여부 결정 | 강사 AI 서버(172.18.31.50:8001) 응답 없음 |
| 2026-12-10 | 팀 DB(`jeju_db`) 구축, 이상값 처리 규칙 추가 (최저습도 5% 미만, 일 평균풍속 0.0 → NULL), docs 초안(기획·ERD·아키텍처) 작성, 프롬프트 회고 작성, 이날 문서관리 담당 | | |
| 2026-12-09 | 기상청 날씨 데이터 정제·팀 DB 업로드 스크립트 작성 (`weather/etl_weather.py`)<br>- 조건별분석(월·일), 기후통계(폭염·열대야·강수일수·장마) CSV 정제<br>- 관측소 4곳 값을 제주 43개 읍면동에 연결 (공통 키: 연월 + 읍면동)<br>- 불쾌지수·열지수를 일 자료로 계산한 뒤 월평균<br>- 업로드할 때 테이블·컬럼 설명(COMMENT)과 업로드 이력(`data_update_log`) 기록 | | |

## 데이터 정리 메모
- 일사량: 성산은 전 기간(3,952일), 서귀포는 3,021일이 비어 있습니다.
- 관측소가 없는 읍면동은 가까운 관측소 값을 같이 씁니다 (`region_weather_station`).
