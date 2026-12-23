"""
정제된 데이터랩 외국인 관광소비 국가별 비율(제주, 월별) → 팀 PostgreSQL 적재

먼저 python spending/clean_datalab_foreign_country_monthly.py 로 data/processed/spending/ 를 만든 뒤 실행합니다.
  python spending/load_cleaned_foreign_country_monthly.py --dry-run             # DB 접속 없이 파싱/검증만
  python spending/load_cleaned_foreign_country_monthly.py --by kkc --note "..."  # 적재 (마이그레이션 0007 반영 후, 임시표→UPSERT)

기본키가 (year_month, country) 라 다시 실행해도 행이 늘지 않습니다.
"""
import os

import load_to_postgres as L

from paths import CLEANED
L.TABLES.clear()  # 이미 올린 테이블은 빼고 아래 1개만 적재


@L.table(
    "datalab_foreign_spending_country_share_monthly",
    "제주 외국인 관광소비 국가별 비율 월별 (한국관광 데이터랩, 2020-01~2026-10). 금액이 아닌 비율(%). "
    "원본에 없는 국가는 행 없음. 여러 달을 합칠 때는 그 달 외국인 소비 금액으로 가중 평균",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("country", "TEXT NOT NULL", "국가 (팀 ijto_* 테이블 표기: 싱가폴, 호주). '기타' 포함"),
        ("spending_share_pct", "NUMERIC(5,1) NOT NULL", "그 달 외국인 관광소비 중 비율 (%), 달마다 합 100 (반올림 ±0.5)"),
    ],
    unique=("year_month", "country"),
)
def _():
    for r in L.read_rows(os.path.join(CLEANED, "datalab_foreign_spending_country_share_monthly.csv")):
        yield (r[0], r[1], L.num(r[2]))


if __name__ == "__main__":
    L.main()
