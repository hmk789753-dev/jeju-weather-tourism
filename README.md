# jeju-weather-tourism

**제주 관광은 날씨에 따라 어떻게 달라지는가**
비, 폭염, 강풍, 장마·태풍 같은 날씨 조건이 입도객, 관광지 방문, 지역별 소비에 어떤 영향을 주는지 분석하는 대시보드 프로젝트입니다.
자세한 기획은 [docs/01_프로젝트_기획서.md](docs/01_프로젝트_기획서.md)를 보세요.

## 팀원과 역할

| 이름 | 담당 | 코드 폴더 | 진행 상황 |
|---|---|---|---|
| 최글라라 | 날씨 데이터·팀 DB 관리, pgAdmin 그룹 생성·관리 | `weather/` | [보기](docs/members/최글라라/README.md) |
| 홍미경 | 지역 관련 데이터 모음 관리 | `region/` | [보기](docs/members/홍미경/README.md) |
| 김경철 | 소비 관련 데이터 모음 관리 | `spending/` | [보기](docs/members/김경철/README.md) |
| 강경식 | 렌트카 관련 데이터 모음 관리 | `rentcar/` | [보기](docs/members/강경식/README.md) |
| 강문수 | 미정 | - | [보기](docs/members/강문수/README.md) |

기능(API)별 담당은 [docs/05_역할_분담표.md](docs/05_역할_분담표.md)에 적습니다.

## 폴더 구조

```
jeju-weather-tourism/
├─ weather/      # 날씨 데이터 수집·정리·DB 업로드 (최글라라)
├─ region/       # 지역 데이터 수집·정리·DB 업로드 (홍미경)
├─ spending/     # 소비 데이터 수집·정리·DB 업로드 (김경철)
├─ rentcar/      # 렌트카 데이터 수집·정리·DB 업로드 (강경식)
├─ backend/      # FastAPI 백엔드 (API 명세: docs/04_API_명세.md)
├─ etl/          # 공용 적재 스크립트 (임시표 → UPSERT, 데이터랩 수집)
├─ frontend/     # 대시보드 화면
│  ├─ jeju-dashboard/   # 팀 대시보드 (메인 + 언제 왐서 · 누게 오맨 · 뭐에 쓰젠 · 어디 감나)
│  ├─ who_what/         # 김경철 '누가 오나'·'무엇에 쓰나' 단독 화면
│  ├─ tools/            # 한 파일 묶음(build_all_in_one.py) 등 도구
│  └─ index.html        # 처음 만든 메인 와이어프레임
├─ data/         # 내 PC에만 두는 데이터 파일 (GitHub에 안 올라감)
├─ docs/         # 제출용 문서
│  ├─ README.md                 # 문서 목차·제출 체크리스트
│  ├─ 01_프로젝트_기획서.md      # 주제, 분석 기간, 데이터 목록
│  ├─ 02_ERD.md                 # 팀 DB 테이블과 연결 관계
│  ├─ 03_아키텍처.md             # 데이터 흐름, DB 서버 구성
│  ├─ 04_API_명세.md             # 대시보드 API
│  ├─ 05_역할_분담표.md          # 기능(API)별 담당자
│  ├─ 06_문서관리_로테이션.md     # 날짜별 병합·문서 관리 담당자
│  ├─ meetings/                 # 회의록 (날짜별)
│  ├─ members/<이름>/           # 팀원별 진행 상황
│  └─ prompt-retro/<이름>.md    # 프롬프트 회고 (각자 작성)
├─ .env.example  # DB 접속 정보 양식 (.env 는 올리지 않음)
└─ .gitignore
```

> 2026-12-17 choi·hong·kkc 브랜치를 main에 병합했습니다 ([문서관리_로테이션](docs/06_문서관리_로테이션.md)).
> 대시보드는 백엔드를 켠 뒤(`backend/README.md`) `frontend/jeju-dashboard/index.html` 을 브라우저로 엽니다.

## 시작하기 (각자 내 PC에서)

```powershell
# 1. 처음 한 번: 저장소 받기
git clone https://github.com/hmk789753-dev/jeju-weather-tourism.git
cd jeju-weather-tourism

# 2. 내 브랜치 만들기 (이미 있으면 git switch <내 브랜치>)
git switch -c <내 브랜치>      # 예: choi, hong, kkc

# 3. DB 접속 정보: .env.example 을 복사해 .env 를 만들고 비밀번호 채우기 (비밀번호는 디스코드 DM)
copy .env.example .env
```

작업을 시작하기 전에 main의 최신 내용을 내 브랜치로 가져옵니다.

```powershell
git switch <내 브랜치>
git pull origin main
```

## 협업 규칙

### 브랜치·커밋
- **main에서 직접 작업하지 않습니다.** 각자 이름 브랜치에서 작업하고, 그날의 문서관리 담당자가 main에 병합합니다 ([문서관리_로테이션](docs/06_문서관리_로테이션.md)).
- 커밋 메시지 앞에 종류를 붙입니다: `docs:` 문서, `weather:` `region:` `spending:` `rentcar:` 담당 코드, `fix:` 수정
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
