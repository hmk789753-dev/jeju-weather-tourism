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
├─ app/
│  ├─ main.py          # 서버 시작, 라우터 등록, /health
│  ├─ db.py            # DB 연결 (.env 읽기)
│  ├─ common.py        # 공통 파라미터 규칙 (year_month, region_name, 기본 기간)
│  └─ routers/
│     ├─ spending.py   # 소비 (김경철)
│     ├─ weather.py    # 날씨 (최글라라)
│     └─ analysis.py   # 날씨 × 관광 결합 분석 (최글라라)
└─ tests/
   ├─ test_weather.py   # 날씨 API 테스트
   └─ test_analysis.py  # 결합 분석 API 테스트
```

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
