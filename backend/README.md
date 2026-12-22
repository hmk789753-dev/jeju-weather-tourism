# backend — FastAPI 서버

팀 공용 DB(`jeju_db`)를 조회하는 API 서버입니다. 엔드포인트 목록은 [API 명세](../docs/04_API_명세.md)에 적습니다.

## 실행 방법
```bash
# 1. 레포 루트에 .env 만들기 (.env.example 복사 후 디스코드의 IP, DM으로 받은 비밀번호 입력)
# 2. 패키지 설치
cd backend
pip install -r requirements.txt
# 3. 서버 실행 (backend/ 폴더 안에서)
uvicorn app.main:app --reload
```
레포 루트에서 실행할 때는 `--app-dir backend`를 붙입니다. 안 붙이면 `No module named 'app'` 오류가 납니다.
```bash
uvicorn app.main:app --reload --app-dir backend
```
- API 문서(Swagger): http://127.0.0.1:8000/docs
- 연결 확인: http://127.0.0.1:8000/health → DB 서버(choi PC)가 꺼져 있으면 `503`

## 폴더 구조
```
backend/
├─ requirements.txt
├─ logs/               # 서버 로그 app.log (자동 생성, GitHub에 안 올림)
├─ app/
│  ├─ main.py          # 서버 시작, 라우터 등록, CORS, /health
│  ├─ db.py            # DB 연결 (.env 읽기)
│  ├─ common.py        # 공통 파라미터 규칙 (year_month, region_name, 기본 기간)
│  ├─ logging_setup.py # 공통: 요청 로그, 오류 처리 (422·500)
│  ├─ ai_client.py     # 교육용 AI 서버 호출, 응답 JSON 정리
│  ├─ models/        # DB 표 하나 = 클래스 하나 (ORM)
│  ├─ repositories/  # DB 읽기만
│  ├─ services/      # 계산만 (DB를 모름)
│  ├─ schemas/       # 응답 모양
│  └─ routers/       # 주소 · 요청 검사만 (층 규칙: docs/09)
│     ├─ spending.py   # 소비 (김경철)
│     ├─ weather.py    # 날씨 (최글라라)
│     ├─ analysis.py   # 날씨 × 관광 결합 분석 (최글라라)
│     ├─ season_trend.py  # 언제 왐서 · 어디 감나 (최글라라)
│     ├─ visitors.py   # 입도객 (데이터 홍미경)
│     ├─ region.py     # 읍면동·해수욕장·장소·연안 (데이터 홍미경)
│     └─ insights.py   # AI 인사이트 (최글라라)
└─ tests/
   ├─ test_weather.py    # 날씨 API
   ├─ test_analysis.py   # 결합 분석 API
   ├─ test_data_apis.py  # 입도객·지역·인사이트 API
   └─ test_ai_client.py  # AI 호출·응답 정리 (DB·AI 서버 없이 실행)
```

## AI 인사이트 설정
레포 루트 `.env`에 아래를 추가합니다 (`.env.example` 참고).
```
AI_TEAM_TOKEN=team?                      # 강사님이 준 팀 토큰
AI_BASE_URL=                             # AI 서버 주소 (디스코드에서 확인 · 공개 저장소라 적지 않음)
```
- AI 서버는 강의실 유선망에서만 닿습니다. 확인: http://127.0.0.1:8000/api/insights/ai-health
- 둘 중 하나라도 비어 있으면 AI 해설만 안내 문구로 바뀌고 나머지 화면은 정상입니다.
- 같은 질문의 온전한 답은 백엔드가 켜져 있는 동안 기억해 다시 묻지 않습니다. 답 속 숫자가 근거에 없으면 화면에 '확인 필요'로 나옵니다.
- AI 서버가 꺼져 있어도 `?preview=true`를 붙이면 AI에게 보낼 집계값과 프롬프트를 볼 수 있습니다.

## 점검 방법
| 확인 | 방법 | 정상 |
|---|---|---|
| 서버·DB | http://127.0.0.1:8000/health | `{"status": "ok"}` (DB가 꺼져 있으면 `503`) |
| AI 서버 | http://127.0.0.1:8000/api/insights/ai-health | `reachable: true`, `token_set: true` |
| 전체 기능 | `python -m pytest tests -q` (backend/에서) | 모두 passed |
| 오류 원인 | `backend/logs/app.log` | 상태 코드 400 이상은 WARNING, 500은 traceback |

## 테스트
```bash
# backend/ 폴더에서. 팀 DB를 읽기만 하고, DB에 연결이 안 되면 건너뜁니다.
pip install pytest httpx   # 처음 한 번
python -m pytest tests -q
```

## 내 API 추가하는 법
1. `app/routers/<기능>.py`를 만들고 `router = APIRouter(prefix="/api/<기능>", tags=["<기능>"])`
2. `app/main.py`에 `app.include_router(<기능>.router)` 한 줄 추가
3. [API 명세](../docs/04_API_명세.md)에 양식대로 적기

## 규칙
- 파라미터 이름은 팀 공통 키를 씁니다: `year_month`(`YYYY-MM`), `region_name`(읍면동), 기간은 `start`·`end`
- 기간을 안 주면 분석 기간 `2021-01 ~ 2025-12`가 기본값입니다 (`common.py`)
- SQL에 값을 직접 이어 붙이지 말고 `%(이름)s` 파라미터로 넘깁니다
