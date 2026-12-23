"""
정제된 데이터랩 제주 업종별 성·연령 소비 구성비 → 팀 PostgreSQL 적재

먼저 python spending/clean_datalab_industry_gender_age.py 로 data/processed/spending/ 를 만든 뒤 실행합니다.
  python spending/load_cleaned_industry_gender_age.py --dry-run     # DB 접속 없이 파싱/검증만
  python spending/load_cleaned_industry_gender_age.py --migration   # 테이블 생성 마이그레이션 초안 (data/migration_drafts/)
  python spending/load_cleaned_industry_gender_age.py --by kkc --note "..."   # 적재 (마이그레이션 반영 후, 임시표→UPSERT)
"""
import os

import load_to_postgres as L

from paths import CLEANED
L.TABLES.clear()  # 이미 올린 테이블은 빼고 아래 1개만 적재


@L.table(
    "datalab_industry_gender_age_spending_share",
    "제주시·서귀포시 업종별 관광소비 금액의 성별·연령별 구성비 월별 (한국관광 데이터랩, 2020-01~2026-10). "
    "금액이 아닌 비율(%). 서귀포시 렌터카는 원본에 없음",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("sigungu_name", "TEXT NOT NULL", "시군구명 (제주시/서귀포시)"),
        ("industry_mid", "TEXT NOT NULL", "업종 중분류 ('관광총소비'는 총합 행)"),
        ("gender", "TEXT NOT NULL", "성별 (남성/여성, 연령 구성비 행은 '전체')"),
        ("age_group", "TEXT NOT NULL", "연령대 (10대~80대, 성별 구성비 행은 '전체')"),
        ("share_pct", "NUMERIC(5,2) NOT NULL", "구성비 (%) — 시군구·업종·월마다 성별 합 100, 연령 합 100"),
        ("is_filled", "BOOLEAN NOT NULL", "원본에 없는 연령 구간을 0으로 채운 행이면 true"),
    ],
    unique=("year_month", "sigungu_name", "industry_mid", "gender", "age_group"),
)
def _():
    for r in L.read_rows(os.path.join(CLEANED, "datalab_industry_gender_age_spending_share.csv")):
        yield (*r[:5], L.num(r[5]), r[6] == "True")


if __name__ == "__main__":
    L.main()
