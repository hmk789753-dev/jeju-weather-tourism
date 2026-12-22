# 김경철 진행 상황

- **담당:** 소비 관련 데이터 모음 관리
- **브랜치 / 코드 폴더:** `kkc` / `spending/`, API는 `backend/app/routers/spending.py`, `analysis_spending.py`, `season.py`, 화면은 `frontend/jeju-dashboard/` '누게 오맨'·'뭐에 쓰젠' 스크롤 구역(`assets/js/pages/who.js`·`spend.js`, `assets/js/charts.js`) (초안 `frontend/who_what/`은 2019 비교 기준이라 2026-12-22 삭제, git 149ded1에 남음)
- **DB 테이블:**
  - 카드 매출: `card_region_industry_sales`, `bccard_industry_spending_monthly`
  - 관광소비: `datalab_tour_spending_monthly`, `datalab_tour_spending_industry_monthly`, `datalab_tour_spending_industry_share`, `datalab_tour_spending_sigungu_share`
  - 관광소비 일별: `datalab_tour_spending_industry_daily` (2018-01-01 ~ 2026-10-31, 내국인·외국인, 업종 대·중분류)
  - 야간관광: `datalab_night_visitor_monthly`, `datalab_night_spending_ratio_monthly`, `datalab_night_visitor_region`, `datalab_night_spending_region`, `datalab_night_poi_rank`, `datalab_night_poi_category_rank`
- **API:** 소비 10개 (`/api/spending/...`), 결합 분석 상관계수에 소비 지표 5개 추가, 날씨 조건별 일 관광 소비 비교 `/api/analysis/spending/daily-condition`, 비의 양·연속 일수별 소비 `/api/analysis/spending/rain-profile`, 계절 분석 8개 (`/api/visitors/season/*`, `/api/spending/season/*`, 소비 변화 분해 `decompose`·크루즈 `cruise` 포함), 계절 AI 인사이트 `/api/insights/season` ([API 명세](../../04_API_명세.md))

## 진행 기록 (최근 날짜가 위)

| 날짜 | 한 일 | 다음 할 일 | 막힌 점 / 도움 필요 |
|---|---|---|---|
| 2026-12-17 | 오전: '누가 오나'·'무엇에 쓰나' 화면(`frontend/who_what/`)과 PR #7 작성, 소비 변화 분해(`decompose`)·크루즈(`cruise`)·계절 AI 인사이트(`/api/insights/season`) API 추가, 분석을 홍미경 님 대시보드(`frontend/jeju-dashboard/`) 스크롤 구역으로 옮김(차트 모음 `charts.js`). 오후: '누게 오맨' 탭을 코로나 전 비교 대신 **전년 같은 계절 비교**로 다시 구성 — 국적·출발 권역 지도(본토 축소 + 제주 확대로 한 화면), 내국인·외국인 월별 선 그래프 하나(코로나 기간 띠 표시), 방문 목적·여행 형태·연령 원그래프, 숫자 카드(하루 평균 입도객·외국인 하루 평균·가장 늘어난 국적·출발 권역 1위). 기간 달력과 연동(그래프·국적·문구가 고른 기간을 따름, 출발 권역 자료가 없는 2019.3 이전은 '자료 없음'으로 표시), AI 인사이트 근거 문장을 화면 숫자와 같은 기준으로 맞춤, 테스트 108개 통과. 팀원 브랜치(choi·hong·main) 병합하고 kkc에 푸시 | '뭐에 쓰젠' 탭도 코로나 기준을 빼고 재구성(비교 기준·남길 그래프 결정), kkc → main PR, AI 인사이트가 고른 기간을 받도록 하기 | 데이터랩 외국인 소비가 2026.3부터 약 1.6~1.9배로 계단식 상승(모든 업종·모든 달, 중복 행 없음) — 원본 대조 필요(적재 스크립트가 저장소에 없음), 어디 감나 인기 관광지 API는 테이블 미적재로 503(최글라라 님께 공유), 모바일(390px)에서 지도 글자가 작음 |
| 2026-12-16 | 관광소비 일별 테이블 2개를 `datalab_tour_spending_industry_daily` 하나로 통합(2018-01-01 ~ 2026-10-31, 141,944행)하고, 날씨 결합 API 2개(`daily-condition`, `rain-profile`)와 계절 API 6개(`/api/visitors/season/*`, `/api/spending/season/*`, 새 파일 `season.py`)를 만듦, 테스트 70개 통과. 계절은 3개월 구분(12·1·2월 = 겨울, 연도는 12월이 속한 해)이고, 관광객이 계절을 만든다는 결과가 나옴(도민 소비 쏠림 지수 2.0, 외국인 관광객 50.5) | 팀에 통합 테이블 공유·ERD 반영 요청(최글라라), 원본 `_2024_2026` 삭제와 겨울 연도 이름 결정, 사장님 시즌 캘린더 API 만들기 | `ijto_*` 입도객 테이블을 계절 API에 써도 되는지 담당자 확인 필요 |
| 2026-12-15 | FastAPI 백엔드 뼈대(`backend/`, DB 연결·공통 파라미터) 생성, main 병합(PR #1) / 소비 API 10개 구현·명세 작성 (카드 매출, BC카드 업종, 관광소비·비중, 야간관광 월별·읍면동·관광지 순위) / 결합 분석 상관계수에 소비 지표 5개 추가 (야간 소비 비율, BC카드 여가·숙박·음식점업, 도민 소비), 테스트 45개 통과 | kkc → main 병합 요청 (상관계수 소비 지표), `analysis.py` 수정 내용 최글라라 님께 공유 | 결합 API에 관광 총소비·야간 방문자 수는 아직 없음 (외국인 소비는 코로나 회복 영향이 섞여 해석 주의) |
| 2026-12-11 | 정제한 관광소비 CSV 3개를 팀 규칙·정제 체크리스트로 점검 (결측 0건, 음수 0건) / 적재 스크립트 dry-run 통과 (4,664 / 378 / 36행) | 팀 공용 pg 접속 확인 후 실제 적재, 테이블 이름 기록 | 공용 DB 서버(팀원 PC)가 꺼져 있어 적재 실패 |
| 2026-12-10 | 데이터랩 관광소비 CSV(2018~2026, 내국인·외국인) 정제: 컬럼 이름 정리, 단위 변환(천원→원), 정렬, 중복·결측·이상값 점검 | 정제본 팀 DB 적재 | 2026-03부터 외국인 소비 약 2배: 실제 증가인지 집계 변화인지 입도객 데이터로 확인 필요 |
| | 제주 데이터랩 CSV 원본 수집 (아래 표) | | |

## 데이터 정리 메모
- 카지노 0원 3건은 원본에 0으로 적혀 있어 NULL로 바꾸지 않고 0으로 둡니다 (NULL이면 평균이 부풀려짐).
- 기존 테이블과 겹치는 총합 값은 둘 다 둡니다. 같은 이름 테이블이 있으면 덮어쓰지 않고 멈춥니다.
- `card_region_industry_sales`는 같은 연월·구분·읍면동·업종에 여러 행이 있어 API에서 항상 `SUM`으로 합칩니다. 구분은 `내국인 관광객`, `도민`뿐입니다 (외국인 없음).
- `datalab_tour_spending_industry_monthly`에는 업종 합계 행(`industry_large='전체'`, 관광총소비)이 섞여 있어, 그대로 더하면 두 배가 됩니다. API는 기본으로 뺍니다.
- 야간 방문자 수는 내국인·외국인만 있고, 야간 소비 비율은 내국인·외국인·외지인·현지인 4개 구분입니다.
- `datalab_tour_spending_industry_daily`: 원본에 없는 날·업종은 0원, `is_filled = true`로 채워 매일 업종 수가 같습니다(내국인 21개, 외국인 23개). 2024년 이후 행은 `datalab_tour_spending_daily_2024_2026`의 `category`를 `industry_mid`로 옮기고, 대분류는 기존 중분류→대분류 대응을 씁니다. 업종 합계 행(`관광총소비`)이 섞여 있어 그대로 더하면 두 배가 됩니다.
- 날씨와 비교할 때 금액은 하루 평균으로 바꿔 비교합니다 (2월 윤년 등 날짜 수 차이 제거).

## 수집 데이터

제주특별자치도 데이터랩에서 내려받은 CSV 원본입니다. 파일명은 원본 그대로(앞자리 숫자는 다운로드 시각)입니다.

| 폴더 | 내용 | 기간 |
|---|---|---|
| `야간관광_방문자수/` | 야간관광 방문객 수 추이, 인기동네 | 2020 ~ 2026(1~10월), 연도별 |
| `야간관광_소비액추이/` | 내국인·외국인·외지인·현지인 관광 소비액 추이, 야간관광 소비 비율 추이, 소비 인기동네 | 2020 ~ 2026(1~10월), 연도별 |
| `야간관광_인기관광지_내비게이션/` | 야간관광 인기관광지, 카테고리별 인기관광지 (내비게이션 검색 기반) | 2020 ~ 2026(1~10월), 연도별 |
| `관광소비_월별/` | 관광소비 추이, 업종별 지출액, 지역별 지출액 | 2020-12, 2026-05 ~ 2026-09, 월별 |

> CSV 원본은 GitHub에 올리지 않고 각자 PC의 `data/`에 둡니다.
> 데이터랩은 zip 이름의 기간과 실제 내용의 기간이 다른 경우가 있었으니, 파일 안의 기준년월을 확인해 주세요.
