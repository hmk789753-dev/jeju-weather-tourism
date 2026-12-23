"""
spending/ 수집·정제·적재 코드가 쓰는 경로 (한 곳에서만 정함).

코드는 git 에 올리고, 데이터는 올리지 않습니다 (.gitignore 의 data/*, *.csv, *.zip).

  spending/                   코드 (git)
  data/raw/spending/<종류>/    원본 — 데이터랩·카드사에서 받은 폴더·CSV 를 종류별로 그대로 둠 (git 제외)
  data/processed/spending/    정제 결과 CSV (git 제외)
  data/migration_drafts/      새 테이블 마이그레이션 초안 (git 제외, db/migrations 로 옮겨 PR)

원본을 다른 곳에 두었다면 레포 루트 .env 에 SPENDING_RAW=경로 를 적습니다.
"""
import os

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(CODE_DIR)  # 레포 루트 (spending/ 의 부모)


def _load_env():
    """레포 루트 .env (PGHOST·PGPORT·PGDATABASE·PGUSER·PGPASSWORD, 선택: DATABASE_URL·SPENDING_RAW)"""
    path = os.path.join(REPO, ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()

RAW = os.environ.get("SPENDING_RAW") or os.path.join(REPO, "data", "raw", "spending")
CLEANED = os.path.join(REPO, "data", "processed", "spending")
DRAFTS = os.path.join(REPO, "data", "migration_drafts")


def raw(kind):
    """원본 종류별 폴더: night_tour · card · spending_yearly · spending_daily · foreign · region_gender_age
    · industry_gender_age · demand_index · foreign_monthly"""
    return os.path.join(RAW, kind)
