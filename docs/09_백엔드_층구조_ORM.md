# 백엔드 층 구조 · ORM 전환 가이드

> 2026-12-21 홍미경. 강사님 피드백: **SQL을 라우터에 직접 쓰지 말고 ORM(SQLAlchemy)으로 DB를 다루고, 코드를 여러 층으로 잘게 나눌 것.**
> 본보기로 `/api/forecast/visitors`(홍미경)를 먼저 바꿨습니다. 다른 라우터는 **각 담당자가** 이 문서를 보고 바꿉니다.

## 1. 왜 나누나

지금 라우터 파일 하나에 URL 처리, SQL, 계산, 응답 모양이 모두 들어 있습니다(예: `season.py` 1,064줄. `season_trend.py`도 1,131줄이었는데 2026-12-22에 나눔).

| 문제 | 층으로 나누면 |
|---|---|
| 계산 하나 고치려 해도 SQL·URL 코드 사이를 뒤져야 함 | 계산은 `services/`만 보면 됨 |
| 테스트하려면 항상 DB가 켜져 있어야 함 | 서비스는 가짜 값으로 DB 없이 시험 가능 |
| 같은 테이블을 여러 파일이 각자 SQL로 읽음 | 테이블 읽기는 `repositories/` 한 곳 |
| 열 이름을 문자열로 씀 → 오타가 실행 때 터짐 | ORM 모델 속성(`VisitorIslandMonthly.total_visitors`)이라 편집기가 잡아 줌 |

## 2. 층과 폴더

```
요청 → routers/      URL · 요청 값 · 응답 · 오류 코드만         (얇게)
         ↓
       services/     계산 · 판단. SQL도 HTTP도 모름               (순수 함수)
         ↓
       repositories/ DB 읽기. ORM select 로만                     (계산 X)
         ↓
       models/       테이블 하나 = 클래스 하나 (SQLAlchemy)
       database.py   엔진 · 세션 · get_db
                     ↓
                   PostgreSQL (jeju_db)

       schemas/      API 응답 모양 (Pydantic) — 라우터의 response_model
```

서비스 가운데 `spot_service` · `correlation_service` · `season_analysis_service` 3개는 DB 세션을 받아 리포지토리 함수에 넘깁니다. 이때도 SQL은 쓰지 않습니다.

| 층 | 해도 되는 것 | 하면 안 되는 것 |
|---|---|---|
| 라우터 | `Depends(get_db)`, 리포지토리·서비스 부르기, `HTTPException` | SQL, 계산 |
| 서비스 | 계산, 판단, 자체 예외(`NotEnoughData`) | `db.`·SQL, `HTTPException` |
| 리포지토리 | `select(...)`, `func.sum`, `group_by`, `join` | 비율·예측 같은 계산 |
| 모델 | 열 정의 | 테이블 만들기·바꾸기 (그건 `db/` Alembic) |

## 3. 본보기: 다음 3개월 입도객 예측

| 파일 | 줄 수 | 하는 일 |
|---|---|---|
| [`app/routers/forecast.py`](../backend/app/routers/forecast.py) | 45 | URL만 (DB 오류는 `logging_setup.py` 한 곳에서 503/500) |
| [`app/services/forecast_service.py`](../backend/app/services/forecast_service.py) | 50 | 전체·내국인·외국인 예측 묶기 |
| [`app/services/forecast_methods.py`](../backend/app/services/forecast_methods.py) | 80 | Holt-Winters · 증가율 계산 |
| [`app/repositories/visitor_repository.py`](../backend/app/repositories/visitor_repository.py) | 10 | 월별 입도객 읽기 |
| [`app/models/visitor.py`](../backend/app/models/visitor.py) | 25 | `visitor_island_monthly` 모델 |
| [`app/schemas/forecast.py`](../backend/app/schemas/forecast.py) | 30 | 응답 모양 |
| [`app/database.py`](../backend/app/database.py) | 40 | 엔진 · 세션 |
| [`tests/test_forecast.py`](../backend/tests/test_forecast.py) | 층마다 | 계산·서비스는 DB 없이, 리포지토리·API는 팀 DB |

바꾸기 전과 바꾼 뒤 API 결과가 **숫자 하나까지 같음**을 확인했습니다 (2026-12-21).

```python
# 전 (라우터 안에 SQL 문자열)
rows = conn.execute("SELECT year_month, total_visitors ... FROM visitor_island_monthly ORDER BY year_month").fetchall()

# 후 (리포지토리, ORM)
stmt = select(VisitorIslandMonthly).order_by(VisitorIslandMonthly.year_month)
return list(db.scalars(stmt))
```

## 4. 내 라우터 바꾸는 순서

1. **모델:** 쓰는 테이블을 `app/models/<주제>.py`에 클래스로 만듭니다. 열 이름·타입은 [`db/migrations/versions/0001_baseline.py`](../db/migrations/versions/0001_baseline.py)에서 복사합니다. 만든 뒤 `app/models/__init__.py`에 한 줄 추가합니다.
2. **리포지토리:** `app/repositories/<주제>_repository.py`에 "무엇을 읽는지" 이름 붙은 함수를 만듭니다. 예: `list_monthly(db, start, end)`.
3. **서비스:** 라우터에 있던 계산을 `app/services/<주제>_service.py`로 옮깁니다. ORM 객체나 숫자 목록을 받아 dict를 돌려줍니다.
4. **스키마:** 라우터 안 `class ...(BaseModel)`을 `app/schemas/<주제>.py`로 옮깁니다.
5. **라우터:** `conn: Conn` → `db: Db`(`Depends(get_db)`)로 바꾸고, 리포지토리 → 서비스 순서로 부르기만 남깁니다.
6. **테스트:** `python tools/api_snapshot.py save api/<내 API> --out snapshots/before.json`으로 바꾸기 전 응답을 저장하고, 바꾼 뒤 `compare`로 같은지 비교합니다 ([10_팀원_작업_가이드 §3-2](10_팀원_작업_가이드.md#3-2-파일-하나-바꾸는-순서-예-visitorspy)). 서비스 테스트는 DB 없이 추가합니다.
7. **한 라우터씩** PR로 올립니다. 한꺼번에 바꾸지 않습니다.

## 5. SQL → ORM 바꾸기 표

| SQL | SQLAlchemy 2.0 |
|---|---|
| `SELECT * FROM t ORDER BY ym` | `select(T).order_by(T.ym)` |
| `WHERE ym BETWEEN :s AND :e` | `.where(T.ym.between(s, e))` |
| `SUM(x) ... GROUP BY season` | `select(T.season, func.sum(T.x)).group_by(T.season)` |
| `AVG(x) OVER (PARTITION BY month)` | `func.avg(T.x).over(partition_by=T.month)` |
| `JOIN w USING (ym)` | `.join(W, W.ym == T.ym)` |
| `WITH cte AS (...)` | `cte = select(...).cte("cte")` |
| `ROUND(x::numeric, 1)` | 서비스에서 `visitor_service.rounded(x, 1)`. 파이썬 `round()`는 0.25 → 0.2, DB는 0.3이라 값이 달라질 수 있음 |

- 집계(SUM·AVG·GROUP BY)는 DB에서 하는 게 빠르므로 **리포지토리에 그대로** 둡니다. 다만 비율·편차·예측처럼 "읽은 뒤의 계산"은 서비스로 옮깁니다.
- 결과 행: 모델 전체를 읽으면 `db.scalars(stmt)`(객체 목록), 고른 열만 읽으면 `db.execute(stmt).mappings().all()`(dict 목록).

## 6. 주의

- **DB 구조는 ORM으로 바꾸지 않습니다.** `Base.metadata.create_all()`은 쓰지 않습니다. 테이블 추가·변경은 지금처럼 [`db/`](../db/README.md) Alembic 마이그레이션으로 합니다.
- Alembic의 `target_metadata`는 아직 `None`입니다. 모델이 72개 테이블(main 기준, 0001~0007)을 다 갖추기 전에 연결하면 `--autogenerate`가 "모델에 없는 테이블 = 지울 테이블"로 봅니다.
- 기존 `app/db.py`(psycopg)는 분석 SQL 3곳(`analysis_repository`, `analysis` · `insights`가 씀)과 `/api/health` 때문에 남아 있습니다.
- 접속 정보는 둘 다 레포 루트 `.env`의 `PG*` 값입니다. 코드에 비밀번호를 쓰지 않습니다.
- **DB 오류는 라우터에서 잡지 않습니다** (2026-12-22 강사 피드백). [`app/logging_setup.py`](../backend/app/logging_setup.py)가 한 곳에서 ORM 연결 실패 → 503, 그 밖의 DB 오류 → 500으로 바꾸고, 응답에는 짧은 문구만 넣습니다 (DB 주소·포트·SQL 원문은 로그에만). 라우터에 `try / except OperationalError`를 쓰지 마세요.
- **503은 'DB 꺼짐'에만 씁니다** (2026-12-23). 화면(`api.js`)은 'DB 꺼짐' 문구가 온 503을 받으면 30초 동안 모든 메뉴를 예시값으로 바꿉니다. 그래서 **자료가 없으면 404, 계산할 자료가 모자라면 422**로 돌려줍니다 (예: `/api/forecast/visitors`의 `NotEnoughData` → 422, PR #56).

## 7. 진행 현황

2026-12-23 PR #82까지 기준 (라우터 안 `execute(` 수). **라우터 11개 모두 0**입니다. SQL을 전부 없앤 것은 아니고, 분석용 SQL 3곳이 `repositories/analysis_repository.py`에 남아 있습니다.

| 라우터 | 담당 | ORM · 층 구조 | 남은 SQL |
|---|---|---|---|
| `forecast.py` | 홍미경 | ✅ 전환 (2026-12-21, 팀 본보기) | 0 |
| `insights.py` | 최글라라 | ✅ 전환 (리포지토리 `insight_repository`, 서비스 `insight_service`). 다른 라우터 함수를 부르지 않음 | 0 |
| `season.py` | 김경철 | ✅ 전환: 방문객(12-21) · 소비(PR #34) · 크루즈(12-23, PR #80). 리포지토리 `visitor_season_repository` · `spending_season_repository` · `cruise_repository`, 서비스 `visitor_season_service` · `spending_season_service` · `cruise_service`, `schemas/season` · `schemas/cruise` | 0 |
| `season_trend.py` | 최글라라 | ✅ 전환 (2026-12-22): 얇은 라우터 + 서비스 6개(`season_period` · `season_when` · `season_where` · `season_place` · `season_weather` · `season_insight`) + `season_trend_repository` + `schemas/season_trend`. 12-23에 새 기능을 같은 구조로 더함: 서비스 `season_view`(AI 창의 핵심 숫자) · `season_part`('그래서' 인사이트) · `correlation`(날씨 × 입도객) · `spot`(관광지 창), 리포지토리 `correlation_repository` · `spot_repository` | 0 |
| `analysis.py` | 최글라라 | 🔶 층만 나눔: SQL은 `analysis_repository`, 해석 문장은 `analysis_service`. 창 함수·`corr()`이라 SQL 문장은 그대로 | 0 (리포지토리에 3) |
| `visitors.py` | 최글라라 | ✅ 전환 (2026-12-23): 리포지토리 `visitor_repository`, 서비스 `visitor_service`, `schemas/visitors` | 0 |
| `briefing.py` | 홍미경 | ✅ 처음부터 층 구조로 만듦 (PR #42): 리포지토리 `briefing_repository`, 서비스 `briefing_service` · `briefing_extra`, `schemas/briefing` | 0 |
| `weather.py` | 최글라라 | ✅ 전환 (2026-12-23, PR #75): 리포지토리 `weather_repository`, 서비스 `weather_service`(제주 평균 반올림), `schemas/weather` | 0 |
| `region.py` | 최글라라 | ✅ 전환 (2026-12-23, PR #76): 리포지토리 `region_repository`, `schemas/region`, 모델 `marine`. 계산이 없어 서비스는 만들지 않음 | 0 |
| `analysis_spending.py` | 김경철 | ✅ 전환 (2026-12-23, PR #78): 리포지토리 `analysis_spending_repository`, 서비스 `analysis_spending_service`, `schemas/analysis_spending` | 0 |
| `spending.py` | 김경철 | ✅ 전환 (2026-12-23, PR #82): 리포지토리 `spending_repository`, `schemas/spending`, 모델 `spending_yearly`. 계산이 거의 없어 서비스는 만들지 않음 | 0 |

## 8. 남은 전환 계획

2026-12-22에 `season_trend.py`와 AI 공통 코드, `insights.py` → `analysis.py` 의존을 정리했습니다(옮기기만 하고 계산은 바꾸지 않음, API 응답 714개를 전후 비교해 같음). 남은 순서는 아래와 같습니다.

| 순서 | 할 일 | 왜 이 순서인가 |
|---|---|---|
| 1 | `season.py`의 AI 해설 코드(근거 번호 붙이기 · 프롬프트 · `basis` 읽기)를 지우고 `services/insight_service.py`의 `numbered_prompt` · `answer_with_evidence`를 쓰기 (`season_trend.py`는 2026-12-22에 바꿈) | 두 벌이라 한쪽만 고치면 답 형식이 달라짐 (이슈 T6과 같은 종류) |
| 2 | ~~AI 해설에서 숫자 모으기(DB)와 AI 부르기를 나눠, DB 연결을 먼저 돌려주기~~ ✅ `insights.py` · `season_trend.py` 2026-12-22, `season.py`도 AI를 부르기 직전에 연결을 닫음 | AI를 기다리는 최대 60초 동안 DB 연결을 잡고 있음 |
| 3 | ~~`insights.py`가 부르는 `analysis.visitors_monthly`·`correlation`을 `repositories/analysis_repository.py`로 옮기기~~ ✅ 2026-12-22 | 라우터가 다른 라우터 함수를 부르면 URL 파라미터 변경이 AI 해설까지 깨뜨림 |
| 4 | ~~남은 라우터를 하나씩 전환 (`api_snapshot.py`로 전후 비교)~~ ✅ 2026-12-23: `weather` · `region` · `analysis_spending` · `season` 크루즈 · `spending` | 강사 피드백 ⑤. SQL이 적은 파일부터 라우터 하나에 PR 하나로 옮김 |
| 5 | `analysis_repository.py`의 SQL 3곳은 **그대로 둠** | 같은 달 평균과의 비교(창 함수)와 상관계수(`corr()`)를 DB가 계산해서 SQL이 더 읽기 쉬움. 바꾸게 되면 §5 표 방법으로 |

