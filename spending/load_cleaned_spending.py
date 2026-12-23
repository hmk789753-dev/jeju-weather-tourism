"""
정제된 데이터랩 관광소비(data/processed/spending/*.csv, 2018-01~2026-10) → 팀 PostgreSQL 적재

먼저 python spending/clean_datalab_spending.py 로 data/processed/spending/ 를 만든 뒤 실행합니다.
  python spending/load_cleaned_spending.py --dry-run   # DB 접속 없이 파싱/검증만
  python spending/load_cleaned_spending.py             # 적재 (임시표→UPSERT, 테이블은 마이그레이션으로 먼저)
  python spending/load_cleaned_spending.py --migration # 새 테이블이면 마이그레이션 초안 (팀 DB 규칙, README 참고)

접속·적재 방식은 load_to_postgres.py 와 같습니다 (.env, 팀 DB 규칙: 마이그레이션 먼저 · 임시표→UPSERT · 기간 점검 · data_update_log).
"""
import os

import load_to_postgres as L

from paths import CLEANED
L.TABLES.clear()  # 기존 9개 테이블은 빼고 아래 3개만 적재


def cleaned_rows(name):
    return L.read_rows(os.path.join(CLEANED, name))


@L.table(
    "datalab_tour_spending_industry_monthly",
    "제주 관광 소비액 월별·업종(중분류)별 (한국관광 데이터랩, 내국인/외국인, 2018-01~2026-10). "
    "원본 천원 단위를 원으로 환산. industry_mid='관광총소비' 행은 총합",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM)"),
        ("visitor_type", "TEXT NOT NULL", "내외국인 구분 (내국인/외국인)"),
        ("industry_large", "TEXT NOT NULL", "업종 대분류 (총합 행은 '전체')"),
        ("industry_mid", "TEXT NOT NULL", "업종 중분류 ('관광총소비'는 총합 행)"),
        ("spending_krw", "BIGINT", "관광 지출액 (원, 원본 천원×1000)"),
    ],
    unique=("year_month", "visitor_type", "industry_mid"),
)
def _():
    for r in cleaned_rows("datalab_tour_spending_industry_monthly.csv"):
        yield (r[0], r[1], r[2], r[3], L.to_int(r[4]))


@L.table(
    "datalab_tour_spending_industry_share",
    "제주 관광 지출 업종별 비율 (한국관광 데이터랩, 내국인/외국인, 연 단위 집계, 2026년은 01~10월). "
    "대분류 비율이 중분류 행마다 반복됨",
    [
        ("year_month_start", "CHAR(7) NOT NULL", "집계 시작 연월 (YYYY-MM)"),
        ("year_month_end", "CHAR(7) NOT NULL", "집계 종료 연월 (YYYY-MM)"),
        ("visitor_type", "TEXT NOT NULL", "내외국인 구분 (내국인/외국인)"),
        ("industry_large", "TEXT NOT NULL", "업종 대분류"),
        ("industry_mid", "TEXT NOT NULL", "업종 중분류"),
        ("large_share_pct", "NUMERIC(6,2)", "전체 대비 대분류 지출 비율 (%)"),
        ("mid_share_pct", "NUMERIC(6,2)", "대분류 안에서 중분류 지출 비율 (%)"),
    ],
    unique=("year_month_start", "visitor_type", "industry_mid"),
)
def _():
    for r in cleaned_rows("datalab_tour_spending_industry_share.csv"):
        yield (r[0], r[1], r[2], r[3], r[4], L.num(r[5]), L.num(r[6]))


@L.table(
    "datalab_tour_spending_sigungu_share",
    "제주 관광 지출 시군구별(제주시/서귀포시) 비율 (한국관광 데이터랩, 내국인/외국인, 연 단위 집계, 2026년은 01~10월)",
    [
        ("year_month_start", "CHAR(7) NOT NULL", "집계 시작 연월 (YYYY-MM)"),
        ("year_month_end", "CHAR(7) NOT NULL", "집계 종료 연월 (YYYY-MM)"),
        ("visitor_type", "TEXT NOT NULL", "내외국인 구분 (내국인/외국인)"),
        ("sigungu_name", "TEXT NOT NULL", "시군구명 (제주시/서귀포시)"),
        ("share_pct", "NUMERIC(6,2)", "지출액 비율 (%)"),
    ],
    unique=("year_month_start", "visitor_type", "sigungu_name"),
)
def _():
    for r in cleaned_rows("datalab_tour_spending_sigungu_share.csv"):
        yield (r[0], r[1], r[2], r[3], L.num(r[4]))


if __name__ == "__main__":
    L.main()
