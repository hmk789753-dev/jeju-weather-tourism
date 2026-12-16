# 최글라라 진행 상황

- **담당:** 날씨 데이터 관리, 팀 DB 구축·운영, pgAdmin 그룹 생성·관리
- **브랜치 / 코드 폴더:** `choi` / `weather/`
- **DB 테이블:** `weather_region_monthly`(메인), `weather_station_monthly`, `weather_station_daily`, `weather_monsoon`, `region_weather_station`, `weather_station`, `data_update_log`

## 진행 기록 (최근 날짜가 위)

| 날짜 | 한 일 | 다음 할 일 | 막힌 점 / 도움 필요 |
|---|---|---|---|
| 2026-12-15 | 날씨 API 7개(`/api/weather`)와 날씨 × 관광 결합 분석 API 4개(`/api/analysis`) 구현, 테스트 23개, kkc 백엔드 PR(#1) main 병합 | LLM 인사이트 API(`/api/insights`), 팀 ERD 확정 | 강사 AI 서버(172.18.31.50:8001) 응답 없음 |
| 2026-12-10 | 팀 DB(`jeju_db`) 구축, 날씨 데이터 정제·업로드, 이상값 처리 규칙 추가, docs 초안(기획·ERD·아키텍처) 작성 | | |

> 위 기록은 choi 브랜치의 커밋과 문서를 보고 홍미경이 옮겨 적었습니다. 직접 고쳐 주세요.
