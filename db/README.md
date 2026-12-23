# db/ — 팀 DB 구조 변경 이력 (Alembic 마이그레이션)

> 2026-12-21 홍미경. 팀 DB(`jeju_db`)의 **테이블 구조**(열 · 기본키 · 외래키 · 인덱스 · 설명)를 코드로 남기고, 바뀔 때마다 순서대로 기록하는 폴더입니다.
> 데이터(행)는 여기서 다루지 않습니다. 데이터는 지금처럼 적재 스크립트(`etl/`, `weather/`, `region/` …)가 채웁니다.

## 마이그레이션이 뭔가요?

**DB 구조를 바꾸는 작업을 순서가 있는 파일로 남겨 두는 것**입니다. 코드의 변경 기록은 Git이 남기고, DB 구조의 변경 기록은 마이그레이션이 남깁니다.

| 마이그레이션이 없을 때 | 마이그레이션이 있을 때 |
|---|---|
| 테이블 구조가 choi PC의 DB 안에만 있음 | 구조가 `migrations/versions/` 파일로 GitHub에 있음 |
| 새 PC에 DB를 만들려면 적재 스크립트를 하나씩 찾아 실행 | `alembic upgrade head` 한 줄로 같은 구조가 생김 |
| 누가 열을 추가하면 다른 사람은 모름 | 새 파일(예: `0002_...py`)이 PR로 올라와서 리뷰할 수 있음 |
| 지금 DB가 어느 상태인지 알 수 없음 | DB 안 `alembic_version` 표에 "몇 번까지 적용됐는지"가 남음 |

파일 하나가 변경 하나이고, 각 파일은 앞 파일 번호를 가리킵니다 (`0001_baseline` → `0002_...` → …).
- `upgrade()`: 바꾸는 방법 (예: 열 추가)
- `downgrade()`: 되돌리는 방법 (예: 그 열 삭제)

## 무엇을 썼나

- **Alembic**: Python에서 가장 많이 쓰는 마이그레이션 도구. 내부적으로 SQLAlchemy를 씁니다.
- **ORM 모델은 백엔드 `backend/app/models/`에 라우터를 옮기는 대로 하나씩 생깁니다** (2026-12-21~, [09_백엔드_층구조_ORM](../docs/09_백엔드_층구조_ORM.md)).
  - 아직 테이블 72개를 다 갖추지 않아서 `alembic revision --autogenerate`(모델과 DB를 비교해서 파일 자동 생성)는 쓰지 않습니다. 모델에 없는 테이블을 "지울 테이블"로 보기 때문입니다.
  - 마이그레이션은 `op.add_column` 같은 명령이나 SQL(`op.execute`)로 직접 씁니다.

## 지금 들어 있는 것

| 번호 | 내용 |
|---|---|
| `0001_baseline` | **기준점.** 2026-12-21 팀 DB에 있는 테이블 61개(열 453개 · 제약조건 127개 · 인덱스 80개 · 테이블/열 설명)를 그대로 옮김 |
| `0002_drop_rentcar` | 렌터카 표 `rentcar_operation_monthly` 삭제 (2026-12-21, 렌터카 데이터 사용 안 함). 지우기 전 34줄은 `data/backup/`에 CSV로 백업 · `downgrade()`는 표 구조만 되살림 |
| `0003_region_gender_age` | 읍면동 성·연령 구성비 표 2개 추가 (2026-12-22 김경철): `datalab_region_gender_age_spending_share` · `_visitor_share` (데이터랩, 2020-01~2026-10, 기본키 + `dim_month`·`dim_region` 외래키). 데이터는 upgrade 후 `spending/load_cleaned_region_gender_age.py`로 적재 |
| `0004_existing_tables` | **기록 맞추기** (2026-12-22 최글라라): 0001 뒤에 적재 스크립트가 만든 표 6개(`datalab_center_spot_monthly`, `datalab_foreign_*` 5개)를 팀 DB 구조 그대로 기록 (`IF NOT EXISTS` → 팀 DB 는 그대로), 2026-12-21에 지운 `datalab_paid_attraction_monthly`를 기록에서도 지움. `check_baseline.py` 차이 0 · downgrade 막음 |
| `0005_industry_demand` | 데이터랩 표 3개 추가 (2026-12-22 김경철): `datalab_industry_gender_age_spending_share`(업종별 성·연령 소비 구성비) · `datalab_demand_index_monthly`(관광수요 지수) · `datalab_demand_indicator_monthly`(세부지표 43개) (2020-01~2026-10, 기본키 + `dim_month` 외래키). 데이터는 upgrade 후 `spending/load_cleaned_industry_gender_age.py` · `load_cleaned_demand_index.py`로 적재 |
| `0006_weather_coldwave` | 한파 날짜별 표 `weather_coldwave_daily` 추가 (2026-12-22 최글라라): 체감온도 · 한파특보 · 영향예보 (기상청, 제주 지점, 2020-12~2026-02 겨울 달, 기본키 + `weather_station`·`dim_month` 외래키). 데이터는 upgrade 후 `weather/etl_coldwave.py`로 적재 (541행) |
| `0007_foreign_country_monthly` | 외국인 관광소비 국가별 비율 월별 표 `datalab_foreign_spending_country_share_monthly` 추가 (2026-12-23 김경철): 한국관광 데이터랩, 2020-01~2026-10, 2,733행, 기본키 `year_month, country`. 연 단위 표는 그대로 둠 |

- 기준점은 팀 DB 구조를 읽어서 만들었습니다.
- [`check_baseline.py`](check_baseline.py)로 확인한 결과, 이 파일로 만든 구조가 팀 DB와 **차이 0**입니다.
- 기준점의 `downgrade()`는 실행되지 않게 막아 두었습니다. 실행되면 팀 데이터 테이블이 모두 지워지기 때문입니다.

## 설치

백엔드 가상환경을 같이 씁니다.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r ..\db\requirements.txt
cd ..\db
```

- 접속 정보는 레포 루트 `.env`의 `PGHOST` · `PGPORT` · `PGDATABASE` · `PGUSER` · `PGPASSWORD`를 읽습니다. 백엔드와 같은 값입니다.
- 비밀번호를 `alembic.ini`나 코드에 쓰지 마세요.

## 자주 쓰는 명령 (`db/` 폴더에서)

| 하고 싶은 것 | 명령 | DB를 바꾸나 |
|---|---|---|
| 마이그레이션 목록 보기 | `alembic history` | 아니요 |
| DB가 몇 번까지 적용됐는지 보기 | `alembic current` | 아니요 |
| 실행될 SQL만 미리 보기 | `alembic upgrade head --sql` | 아니요 |
| 기준점과 팀 DB가 같은지 확인 | `python check_baseline.py` | 아니요 (임시 스키마에 만들어 보고 ROLLBACK) |
| **빈 DB**에 구조 만들기 | `alembic upgrade head` | 예 |
| **이미 테이블이 있는 팀 DB**에 기준점 표시만 하기 | `alembic stamp 0001_baseline` | `alembic_version` 표 하나만 생김 |
| 새 마이그레이션 만들기 | `alembic revision -m "설명"` | 아니요 (파일만 생김) |

> ⚠️ **팀 DB(choi PC)에는 `alembic upgrade head`를 바로 실행하지 마세요.** 테이블이 이미 있어서 "already exists" 오류가 납니다.
> 처음 한 번은 `alembic stamp 0001_baseline`으로 표시만 합니다.
> **팀 DB는 2026-12-21에 stamp 완료 → 지금은 `0007_foreign_country_monthly`까지 적용됨** (2026-12-23 확인, 테이블 72개 · 외래키 76개). 이제 새 마이그레이션은 `alembic upgrade head`로 적용합니다.

## 구조를 바꿀 때 (예: 열 하나 추가)

1. `alembic revision -m "visitjeju_place에 rating 열 추가"` → `migrations/versions/xxxx_....py` 파일이 생김
2. 파일을 채움

   ```python
   def upgrade() -> None:
       op.add_column("visitjeju_place", sa.Column("rating", sa.Numeric(3, 1), comment="평점"))

   def downgrade() -> None:
       op.drop_column("visitjeju_place", "rating")
   ```

3. `alembic upgrade head --sql`로 SQL을 확인
4. PR로 올려 리뷰받기 → 병합 후 DB 관리자가 팀 DB에 적용
   - 먼저 `alembic current`로 지금 번호를 보고, `pg_dump -Fc jeju_db -f before_<번호>.dump`로 백업 (백업 파일은 GitHub에 올리지 않음)
   - 그다음 `alembic upgrade head`. 이미 적용한 마이그레이션 파일은 고치지 않고 새 번호를 추가
5. 적재 스크립트도 새 열에 맞게 고치기

## 파일

```
db/
├─ alembic.ini            # Alembic 설정 (영문만: Windows가 cp949로 읽어서 한글이 있으면 오류)
├─ requirements.txt       # alembic · sqlalchemy · psycopg · python-dotenv
├─ check_baseline.py      # 기준점 ↔ 팀 DB 구조 비교 (DB는 바꾸지 않음)
└─ migrations/
   ├─ env.py              # .env 읽어서 접속
   ├─ script.py.mako      # 새 마이그레이션 파일 틀
   └─ versions/
      ├─ 0001_baseline.py     # 기준점: 테이블 61개
      ├─ 0002_drop_rentcar.py # 렌터카 표 삭제 → 60개
      ├─ 0003_region_gender_age.py # 읍면동 성·연령 구성비 표 2개 추가 → 62개
      ├─ 0004_existing_tables.py   # 이미 있던 표 6개 기록 · 지운 표 1개 기록에서 지움 → 67개
      ├─ 0005_industry_demand.py   # 업종별 성·연령 구성비 · 관광수요 지수 표 3개 추가 → 70개
      ├─ 0006_weather_coldwave.py  # 한파 날짜별 표 1개 추가 → 71개
      └─ 0007_foreign_country_monthly.py  # 외국인 소비 국가별 비율 월별 표 1개 추가 → 72개
```
