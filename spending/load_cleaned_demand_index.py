"""
정제된 데이터랩 제주 관광수요 지수 → 팀 PostgreSQL 적재

먼저 python spending/clean_datalab_demand_index.py 로 data/processed/spending/ 를 만든 뒤 실행합니다.
  python spending/load_cleaned_demand_index.py --dry-run     # DB 접속 없이 파싱/검증만
  python spending/load_cleaned_demand_index.py --migration   # 테이블 생성 마이그레이션 초안 (data/migration_drafts/)
  python spending/load_cleaned_demand_index.py --by kkc --note "..."   # 적재 (마이그레이션 반영 후, 임시표→UPSERT)
"""
import os

import load_to_postgres as L

from paths import CLEANED
L.TABLES.clear()  # 이미 올린 테이블은 빼고 아래 2개만 적재


def rows(name):
    return L.read_rows(os.path.join(CLEANED, name))


@L.table(
    "datalab_demand_index_monthly",
    "제주 관광수요 지수 월별 — 종합과 대분류 4개, 대분류는 전국평균 포함 (한국관광 데이터랩, 2020-01~2026-10). "
    "사람 수·금액이 아닌 지수",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("category_large", "TEXT NOT NULL", "대분류 (관광자원수요/관광 수요 강도/관광 다양성/관광 이동거리, 종합 지수는 '종합')"),
        ("index_value", "NUMERIC(6,2) NOT NULL", "제주 지수 값"),
        ("national_avg", "NUMERIC(6,2)", "전국평균 (종합은 원본에 없어 NULL)"),
    ],
    unique=("year_month", "category_large"),
)
def _():
    for r in rows("datalab_demand_index_monthly.csv"):
        yield (r[0], r[1], L.num(r[2]), L.num(r[3]))


@L.table(
    "datalab_demand_indicator_monthly",
    "제주 관광수요 지수의 세부지표 43개 월별 (한국관광 데이터랩, 2020-01~2026-10). "
    "이름이 '소비액·방문자수'여도 금액·인원이 아닌 지수",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("category_large", "TEXT NOT NULL", "대분류"),
        ("category_mid", "TEXT NOT NULL", "중분류 (관광체류강도, 국제적 다양성 등)"),
        ("indicator_name", "TEXT NOT NULL", "세부지표 이름"),
        ("index_value", "NUMERIC(6,2) NOT NULL", "제주 지수 값"),
    ],
    unique=("year_month", "indicator_name"),
)
def _():
    for r in rows("datalab_demand_indicator_monthly.csv"):
        yield (*r[:4], L.num(r[4]))


if __name__ == "__main__":
    L.main()
