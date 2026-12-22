"""
정제된 데이터랩 외래객 방한현황(제주, 2020-01~2026-10) → 팀 PostgreSQL 적재

먼저 python spending/clean_datalab_foreign.py 로 data/processed/spending/ 를 만든 뒤 실행합니다.
  python spending/load_cleaned_foreign.py --dry-run   # DB 접속 없이 파싱/검증만
  python spending/load_cleaned_foreign.py             # 적재 (임시표→UPSERT, 테이블은 마이그레이션으로 먼저)

접속·적재 방식은 load_to_postgres.py 와 같습니다 (.env, 팀 DB 규칙: 마이그레이션 먼저 · 임시표→UPSERT · 기간 점검 · data_update_log).
"""
import os

import load_to_postgres as L

from paths import CLEANED
L.TABLES.clear()  # 이미 올린 테이블은 빼고 아래 5개만 적재
SRC = "한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도)"
PERIOD_COLS = [
    ("year_month_start", "CHAR(7) NOT NULL", "집계 시작 연월 (YYYY-MM)"),
    ("year_month_end", "CHAR(7) NOT NULL", "집계 종료 연월 (YYYY-MM)"),
]
COUNTRY_COL = ("country", "TEXT NOT NULL", "국가 (팀 ijto_* 테이블 표기: 싱가폴, 호주)")


def cleaned_rows(name):
    return L.read_rows(os.path.join(CLEANED, name))


@L.table(
    "datalab_foreign_visitor_monthly",
    f"제주 외국인 방문자 수 월별 ({SRC}, 2020-01~2026-10). "
    "데이터랩 방문자 집계라 입도객 수(visitor_island_monthly.foreign_visitors)와 정의가 달라 값이 더 큼",
    [
        ("year_month", "CHAR(7) PRIMARY KEY", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("visitor_cnt", "BIGINT NOT NULL", "외국인 방문자 수 (명)"),
    ],
    unique=("year_month",),
)
def _():
    for r in cleaned_rows("datalab_foreign_visitor_monthly.csv"):
        yield (r[0], L.to_int(r[1]))


@L.table(
    "datalab_foreign_visitor_country_share",
    f"제주 외국인 방문자 국가별 비율 ({SRC}, 연 단위 집계, 2026년은 01~10월). 원본에 없는 국가는 행 없음",
    PERIOD_COLS + [COUNTRY_COL, ("visitor_share_pct", "NUMERIC(5,1)", "전체 외국인 방문자 중 비율 (%)")],
    unique=("year_month_start", "country"),
)
def _():
    for r in cleaned_rows("datalab_foreign_visitor_country_share.csv"):
        yield (r[0], r[1], r[2], L.num(r[3]))


@L.table(
    "datalab_foreign_spending_country_share",
    f"제주 외국인 관광소비 국가별 비율 ({SRC}, 연 단위 집계, 2026년은 01~10월). 원본에 없는 국가는 행 없음",
    PERIOD_COLS + [COUNTRY_COL, ("spending_share_pct", "NUMERIC(5,1)", "전체 외국인 관광소비 중 비율 (%)")],
    unique=("year_month_start", "country"),
)
def _():
    for r in cleaned_rows("datalab_foreign_spending_country_share.csv"):
        yield (r[0], r[1], r[2], L.num(r[3]))


@L.table(
    "datalab_foreign_easypay_country_share",
    f"제주 외국인 간편결제 관광소비 국적별 비율 ({SRC}, 연 단위 집계, 2024-01~2026-10). 원본에 없는 국가는 행 없음",
    PERIOD_COLS + [COUNTRY_COL, ("spending_share_pct", "NUMERIC(5,1)", "외국인 간편결제 소비 중 비율 (%)")],
    unique=("year_month_start", "country"),
)
def _():
    for r in cleaned_rows("datalab_foreign_easypay_country_share.csv"):
        yield (r[0], r[1], r[2], L.num(r[3]))


@L.table(
    "datalab_foreign_easypay_industry_monthly",
    f"제주 외국인 간편결제 관광소비 업종(대분류)별 월별 ({SRC}, 2024-01~2026-10). "
    "원본 천원 단위를 원으로 환산. industry_large='전체' 행은 총합. 원본에 없던 행은 0원으로 채우고 is_filled=true",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("industry_large", "TEXT NOT NULL", "업종 대분류 ('전체'는 총합 행)"),
        ("spending_krw", "BIGINT NOT NULL", "간편결제 소비금액 (원, 원본 천원×1000)"),
        ("is_filled", "BOOLEAN NOT NULL", "원본에 행이 없어 0원으로 채운 행이면 true"),
    ],
    unique=("year_month", "industry_large"),
)
def _():
    for r in cleaned_rows("datalab_foreign_easypay_industry_monthly.csv"):
        yield (r[0], r[1], L.to_int(r[2]), r[3] == "True")


if __name__ == "__main__":
    L.main()
