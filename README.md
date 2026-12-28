# jeju-weather-tourism

**제주 관광은 날씨와 계절에 따라 어떻게 달라지는가**

날씨 · 입도객 · 관광지 검색 · 관광 소비 데이터를 한 DB에 모아, 제주 관광 기관이 **비수기 대책 · 홍보 시기 · 지역 분산 · 기상 악화 대응**을 데이터로 판단하게 돕는 계절 대시보드입니다.

## 프로젝트 소개

| | 내용 |
|---|---|
| **배경** | 제주는 계절과 날씨에 따라 관광객이 크게 오르내리지만, 날씨 · 입도객 · 소비 자료가 기관마다 흩어져 있어 한눈에 비교하기 어렵습니다. |
| **해결하려는 문제** | "비수기가 더 깊어지고 있나?", "코로나 기간(2020~2023) 뒤 얼마나 달라졌나?", "어느 지역 관심이 줄었나?", "비가 많은 달에 관광객이 얼마나 줄어드나?"를 숫자와 근거로 바로 답하기 |
| **타깃 사용자** | 제주관광공사 · 제주도 관광 부서 (주 사용자), 관광협회 · 지역 상권 단체 · 연구 기관 |
| **사용자가 얻는 것** | 계절별 월평균 입도객 · 기간 처음 → 끝 변화 · 성수기/비수기 차이, 관심이 늘고 준 지역, 날씨별 영향, 계절별 소비 업종과 "그래서 무엇을 하나" 한 줄 |
| **목표** | 수집 → 팀 DB(PostgreSQL) → FastAPI → 대시보드 → AI 해설까지 이어지는 풀스택 분석 서비스 |
| **기간** | 2026-12-08 ~ 12-28 (12-27 최종 제출, 12-28 발표) |
| **팀** | 5명 ([팀원과 역할](#팀원과-역할)) |

자세한 기획(타깃 · 질문 · 시나리오 · MVP · 기술 선택 이유)은 [기획서](docs/01_프로젝트_기획서.md)를 보세요.

### 사용한 기술

| 구분 | 기술 | 쓴 곳 |
|---|---|---|
| 데이터 수집 · 정제 | Python (지역 자료는 pandas) | `weather/`, `region/`, `spending/`, `etl/` |
| DB | PostgreSQL 18, Alembic (구조 변경 이력) | 팀 DB `jeju_db`, `db/` |
| 백엔드 | FastAPI, SQLAlchemy 2 ORM · psycopg 3 | `backend/` |
| 프론트엔드 | HTML · CSS · JavaScript (프레임워크 없음), 차트는 SVG | `frontend/jeju-dashboard/` |
| AI | 교육용 AI 서버 (`/ai/generate`) | `backend/app/ai_client.py` |
| 테스트 · 협업 | pytest, Git · GitHub (PR · Issues) | `backend/tests/` |

고른 이유는 [기획서 7. 기술 선택 이유](docs/01_프로젝트_기획서.md#7-기술-선택-이유)에 있습니다.

## 주요 기능

| 화면 | 답하는 질문 | 주요 API |
|---|---|---|
| **메인** | 계절마다 제주는 어떤가? 월별 입도객 · 기온, 연안 방문자, 검색 Top 3 | `/api/season/when`, `/api/weather/jeju/monthly`, `/api/season/spots` |
| **언제 왐서** (언제 오나) | 비수기가 깊어지나(Q1)? 고른 기간 처음 → 끝 얼마나 달라졌나(Q2)? 날씨가 나쁜 달 얼마나 빠지나(Q11)? | `/api/season/when`, `/correlation`, `/weather-impact` |
| **누게 오맨** (누가 오나) | 어느 나라 · 어느 지역에서, 어떤 목적으로 오나? | `/api/visitors/season/*` |
| **뭐에 쓰젠** (무엇에 쓰나) | 계절마다 어떤 업종에 얼마를 쓰나? 어느 나라 · 어느 연령대가 쓰나? 물가를 빼면? | `/api/spending/season/*`, `/api/spending/tour/industry/monthly` |
| **어디 감나** (어디 가나) | 어디로 가나? 관심이 늘고 준 지역은? 관심이 소비로 이어지나? 지도 핀 → 지역 살펴보기 | `/api/season/where`, `/region-change`, `/card-region`, `/center-spots`, `/weather-kind`, `/region` |
| 메인 예측 | 다음 3개월 입도객 예측 · 정확도(%) | `/api/forecast/visitors` |
| **기관 브리핑** (관광공사 · 도 관광 부서용) | 다음 석 달 붐빔 · 날씨 위험 · 행사 적기 · 홍보 시기, 외국인 · 요일 · 야간, 30일 붐빌 곳, 고른 달 살펴보기(누가 오나 · 뜨는 관광지 · 날씨 달력) | `/api/briefing`, `/api/briefing/months` (+ 한국관광공사 관광지 집중률 API) |
| 공통 | **계절 버튼**, **기간 달력**(메인은 연도, 메뉴 화면은 **월 달력** — 고른 달 그대로 계산, 자료 2020.01~2026.10 월별만, 코로나 2020~2023 표시), 서버가 꺼지면 예시값 | 기간을 받는 API에 `start`·`end` 자동 전달 |
| AI 인사이트 | 화면의 집계값을 교육용 AI 서버에 보내 요약 · 위험 · 제안 문장 생성 | `/api/insights/season`(누게 오맨 · 뭐에 쓰젠), `/api/season/insight`(언제 왐서 · 어디 감나). 두 화면의 '그래서' 칸 인사이트(`/insight/part`)는 AI 없이 백엔드가 계산한 해석. 토큰은 서버 `.env`의 `AI_TEAM_TOKEN`에만 |

백엔드 API는 72개입니다 (`/health` 포함, 2026-12-23 코드 기준. [API 명세](docs/04_API_명세.md), 서버를 켜면 http://127.0.0.1:8000/docs).

## 화면

| 메인 | 언제 왐서 |
|---|---|
| ![메인](docs/images/main.png) | ![언제 왐서](docs/images/when.png) |
| **누게 오맨** | **뭐에 쓰젠** |
| ![누게 오맨](docs/images/who.png) | ![뭐에 쓰젠](docs/images/spend.png) |
| **어디 감나** | |
| ![어디 감나](docs/images/where.png) | |

## 아키텍처

```mermaid
flowchart LR
  A["원본 데이터<br/>기상청 · 제주관광빅데이터플랫폼<br/>한국관광 데이터랩 · VISIT JEJU"] -->|"Python 정제<br/>(weather/ region/ spending/ etl/)"| B[("PostgreSQL 18<br/>jeju_db · 테이블 72개")]
  B -->|"SQLAlchemy ORM (층 구조)<br/>+ psycopg SQL (분석 3곳)"| C["FastAPI<br/>backend/ · API 72개"]
  C -->|"집계값만<br/>X-Team-Token"| D["교육용 AI 서버<br/>/ai/generate"]
  D -->|"요약 · 위험 · 제안 JSON"| C
  C -->|JSON| E["대시보드<br/>frontend/jeju-dashboard/<br/>HTML · CSS · JS"]
```

자세한 구성은 [아키텍처](docs/03_아키텍처.md), 테이블 관계는 [ERD](docs/02_ERD.md).

### 백엔드 층 구조와 ORM

`routers`(주소 · 요청 검사) → `services`(계산) → `repositories`(DB 읽기) → `models`(표 = 클래스) 순서로 나눕니다. 라우터 11개 모두 SQL을 직접 실행하지 않습니다. 방법과 진행 현황은 [09 층 구조 · ORM](docs/09_백엔드_층구조_ORM.md)에 있습니다.

| 상태 (2026-12-23 `main` 기준) | 라우터 |
|---|---|
| ORM으로 바꿈 | `forecast`(본보기), `briefing`, `insights`, `season`, `season_trend`, `visitors`, `weather`, `region`, `spending`, `analysis_spending` |
| 층만 나눔 | `analysis` (같은 달 평균과의 비교 · 상관계수를 DB가 계산하는 SQL 3곳은 `repositories/analysis_repository.py`에 그대로 둠) |

화면에 중요한 기능부터 바꿨습니다. 한 번에 라우터 하나씩, `backend/tools/api_snapshot.py`로 바꾸기 전과 후의 응답이 같은지 비교하며 옮깁니다.

## 실행 방법

```powershell
# 1. 저장소 받기 (처음 한 번)
git clone https://github.com/hmk789753-dev/jeju-weather-tourism.git
cd jeju-weather-tourism

# 2. 환경 변수: .env.example 을 복사해 .env 를 만들고 값 채우기 (값은 디스코드 DM, GitHub에 올리지 않음)
copy .env.example .env

# 3. 백엔드 (팀 DB가 켜져 있어야 실제 데이터, 강의실 네트워크)
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload       # http://127.0.0.1:8000/docs 에서 API 확인

# 4. 대시보드: VS Code에서 frontend/jeju-dashboard/index.html 우클릭 → Open with Live Server
#    (또는 새 터미널에서) python -m http.server 5500 --directory frontend/jeju-dashboard → http://127.0.0.1:5500
```

`.env` 항목 (`.env.example`):

```
PGHOST=        # 팀 DB 서버 IP
PGPORT=5432
PGDATABASE=jeju_db
PGUSER=team
PGPASSWORD=    # DM으로 받은 비밀번호
KAKAO_REST_API_KEY=  # 관광지 좌표 찾기 (region/geocode_spots.py, 데이터 정리 때만)
KAKAO_JS_KEY=        # 카카오맵 (선택)
AI_TEAM_TOKEN=       # 강사님이 준 팀 토큰 (AI 인사이트)
AI_BASE_URL=         # AI 서버 주소 (디스코드에서 확인, 비우면 AI 해설만 안 나옴)
DATA_GO_KR_KEY=      # 공공데이터포털 키: 기상청 날씨(3개월 예측 · 매달 자동 갱신), 한국관광공사 30일 붐빌 곳(기관 브리핑). 비워도 나머지는 나옴
JEJU_DATAHUB_KEY=    # 제주데이터허브 키: 입도객 (매달 자동 갱신 때만)
```

- 서버가 꺼져 있으면 예시값이 나옵니다. API가 켜져 있는지는 http://127.0.0.1:8000/docs 가 열리는지로 확인합니다 (출처 문구는 화면에 쓰지 않음). 자세한 오류 원인은 화면이 아니라 `backend/logs/app.log`에 남습니다.
- 테스트: `backend/`에서 `python -m pytest tests -q` (2026-12-23 기준 260개 이상, DB가 없으면 DB가 필요한 테스트만 건너뜀)
- DB 구조(테이블 72개)는 Alembic 마이그레이션으로 관리: `pip install -r db/requirements.txt` → `db/`에서 `alembic history` · `python check_baseline.py` ([db/README.md](db/README.md))
- 새 달 자료: `etl/update_monthly.py`가 매달 5일 입도객 · 국가별 외국인 · 날씨를 공공 API에서 받아 팀 DB에 추가합니다 (홍미경 PC 작업 스케줄러). 나머지 자료는 손으로 적재합니다 ([etl/README.md](etl/README.md))
- 자주 나는 오류와 해결은 [이슈 관리 · 트러블슈팅](docs/07_이슈_관리.md)

## 문서

| 문서 | 내용 |
|---|---|
| **[서비스 기획 및 아키텍처 설계서](docs/architecture.md)** | 제출용. 개요 · 구조 그림 · 요청 흐름 · 설계 결정 |
| **[구축 및 운영 가이드](docs/12_구축_운영_가이드.md)** | 제출용. 실행 · 확인 · 로그 · 데이터 갱신 · 업데이트 · 장애 점검 순서 |
| **[트러블슈팅 보고서](docs/13_트러블슈팅_보고서.md)** | 제출용. 영향이 컸던 문제 3건의 원인 · 해결 · 재발 방지 |
| **[발표자료](docs/presentation/README.md)** | 제출용. PDF · PPTX와 발표 안내 |
| [01 기획서](docs/01_프로젝트_기획서.md) | 배경 · 타깃 · 질문 · 시나리오 · MVP · 기술 선택 이유 · 분석 기준 · 데이터 출처 |
| [02 ERD](docs/02_ERD.md) | 테이블 72개 · 외래키 76개의 관계 |
| [03 아키텍처](docs/03_아키텍처.md) | 데이터 흐름 · API 흐름 · 서버 구성 |
| [04 API 명세](docs/04_API_명세.md) | 엔드포인트 · 파라미터 · 요청/응답 예시 |
| [05 역할 분담표](docs/05_역할_분담표.md) | 팀원별 · 기능별 · 날짜별 담당 |
| [06 문서관리 로테이션](docs/06_문서관리_로테이션.md) | 날짜별 병합 · 문서 담당 |
| [07 이슈 관리](docs/07_이슈_관리.md) | 예상 리스크 · 트러블슈팅(문제 → 원인 → 해결 → 결과) |
| [08 데이터 검증](docs/08_데이터_검증.md) | 대시보드 숫자 ↔ 원본 대조 |
| [09 층 구조 · ORM](docs/09_백엔드_층구조_ORM.md) | 백엔드 층 구조, ORM 전환 방법과 진행 현황 |
| [10 팀원 작업 가이드](docs/10_팀원_작업_가이드.md) | 하루 Git 순서, 전환 순서, PR 확인 목록 |
| [11 데이터 점검표](docs/11_데이터_점검표.md) | 탭별로 쓰는 API · 테이블, 기간과 빠진 달 |

## 팀원과 역할

| 이름 | 담당 | 코드 폴더 | 진행 상황 |
|---|---|---|---|
| 최글라라 | 날씨 데이터 · 팀 DB 구축 · 운영, 백엔드 공통(예외 · 로깅 · AI), 계절 API, 언제 왐서 · 어디 감나 화면 | `weather/`, `etl/` | [보기](docs/members/최글라라/README.md) |
| 홍미경 | 지역 데이터(입도객 · 해수욕장 · 연안 · 관광지 검색), 대시보드 틀 · 메인 · API 연결 · 기간 달력 | `region/`, `frontend/jeju-dashboard/` | [보기](docs/members/홍미경/README.md) |
| 김경철 | 소비 데이터, FastAPI 뼈대 · 소비 API, 누게 오맨 · 뭐에 쓰젠 화면 | `spending/` | [보기](docs/members/김경철/README.md) |
| 강경식 | - | - | [보기](docs/members/강경식/README.md) |
| 강문수 | 결석 (12-11부터 계속, 역할 배분 안 함) | - | [보기](docs/members/강문수/README.md) |

기능(API)별 · 날짜별 담당은 [docs/05_역할_분담표.md](docs/05_역할_분담표.md)에 적습니다.

## 폴더 구조

```
jeju-weather-tourism/
├─ weather/      # 날씨 데이터 수집·정리·DB 업로드 (최글라라)
├─ region/       # 지역 데이터 수집·정리·DB 업로드 (홍미경)
├─ spending/     # 소비 데이터 수집·정리·DB 업로드 (김경철)
├─ backend/      # FastAPI 백엔드 (API 명세: docs/04_API_명세.md)
├─ etl/          # 공용 적재 스크립트 (임시표 → UPSERT, 데이터랩 수집)
├─ db/           # 팀 DB 구조 변경 이력 (Alembic 마이그레이션 0001~0007, 테이블 72개)
├─ frontend/     # 대시보드 화면
│  ├─ jeju-dashboard/   # 팀 대시보드 (메인 + 언제 왐서 · 누게 오맨 · 뭐에 쓰젠 · 어디 감나)
│  ├─ tools/            # 서버가 꺼졌을 때 쓰는 저장본(api_example.js) 만드는 도구
│  └─ index.html        # 처음 만든 와이어프레임 (기록용, 지금 화면은 jeju-dashboard)
├─ data/         # 내 PC에만 두는 데이터 파일 (GitHub에 안 올라감)
├─ docs/         # 제출용 문서
│  ├─ README.md                 # 문서 목차·제출 체크리스트
│  ├─ 01_프로젝트_기획서.md      # 주제, 분석 기간, 데이터 목록
│  ├─ 02_ERD.md                 # 팀 DB 테이블과 연결 관계
│  ├─ 03_아키텍처.md             # 데이터 흐름, DB 서버 구성
│  ├─ 04_API_명세.md             # 대시보드 API
│  ├─ 05_역할_분담표.md          # 기능(API)별 담당자
│  ├─ 06_문서관리_로테이션.md     # 날짜별 병합·문서 관리 담당자
│  ├─ 07_이슈_관리.md            # 예상 리스크, 트러블슈팅
│  ├─ 08_데이터_검증.md          # 대시보드 숫자 ↔ 원본 대조
│  ├─ 09_백엔드_층구조_ORM.md    # 층 구조 · ORM 전환
│  ├─ 10_팀원_작업_가이드.md     # Git 순서 · 전환 순서
│  ├─ 11_데이터_점검표.md        # 탭별 API · 테이블
│  ├─ 12_구축_운영_가이드.md     # 실행 · 점검 · 장애 대응 (제출용)
│  ├─ 13_트러블슈팅_보고서.md    # 문제 3건 자세히 (제출용)
│  ├─ architecture.md           # 기획 및 아키텍처 설계서 (제출용)
│  ├─ presentation/             # 발표자료 (제출용)
│  ├─ images/                   # README 화면 캡처
│  ├─ meetings/                 # 회의록 (날짜별)
│  ├─ members/<이름>/           # 팀원별 진행 상황
│  └─ prompt-retro/<이름>.md    # 프롬프트 회고 (각자 작성)
├─ .github/ISSUE_TEMPLATE/  # GitHub Issues 양식 (문제 · 리스크)
├─ .env.example  # DB 접속 정보 양식 (.env 는 올리지 않음)
└─ .gitignore
```

## 협업 규칙

### 작업 시작하기 (팀원)

저장소 받기와 `.env` 만들기는 위 [실행 방법](#실행-방법) 1 · 2번과 같습니다. 그다음 최신 `main`에서 작업할 브랜치를 만듭니다.

```powershell
git switch main
git pull origin main
git switch -c <브랜치 이름>      # 예: choi-main-cleanup (이름-주제)
```

이미 만든 브랜치에서 이어 할 때는 먼저 `main`의 최신 내용을 가져옵니다.

```powershell
git switch <브랜치 이름>
git pull origin main
```

### 브랜치·커밋
- **main에서 직접 작업하지 않습니다.** 각자 브랜치에서 작업하고 PR로 올리면, 다른 사람 1명이 보고 main에 합칩니다 ([작업 가이드](docs/10_팀원_작업_가이드.md)).
- **충돌은 main이 아니라 PR 브랜치에서 풉니다.** main 가져오기 → 충돌 풀기 → 테스트 · 네 메뉴 확인 → 푸시 → 합치기 순서입니다.
- 커밋 메시지 앞에 종류를 붙입니다: `docs:` 문서, `weather:` `region:` `spending:` 담당 코드, `fix:` 수정
- 다른 사람 폴더(`docs/members/<다른 이름>/`, 다른 사람 회고, 다른 담당 코드 폴더)는 수정하지 않습니다. 고칠 게 있으면 본인에게 알려 주세요.

### GitHub에 올리지 않는 것
- `.env` (DB 비밀번호)
- 데이터 파일: CSV, 엑셀, zip 등 (`data/` 폴더는 통째로 제외됨)
- 올리기 전에 `git status`로 확인하세요.

### 팀 DB (`jeju_db`)
- 접속: 강의실 네트워크에서만, 최글라라 님 PC가 켜져 있어야 함. 접속 정보는 `.env.example` 참고, 비밀번호는 DM
- 테이블 이름 앞에 데이터 종류를 붙입니다 (예: `weather_`, `visitor_island_`, `beach_`, `marine_`)
- 컬럼 이름은 영어, 한국어 설명은 `COMMENT`로 답니다
- 공통 키를 꼭 맞춥니다
  - `year_month`: 연월, `YYYY-MM` 문자열 (예: `2025-08`)
  - `region_name`: 행정 읍면동 이름만 (예: `노형동`, 제주 43개)
- 테이블을 올리거나 고치면 `data_update_log`에 기록하고, 디스코드에 "무슨 테이블을 왜" 한 줄 남깁니다
