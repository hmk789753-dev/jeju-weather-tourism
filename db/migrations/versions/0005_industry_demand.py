"""데이터랩 표 3개 추가: 업종별 성·연령 소비 구성비 · 관광수요 지수 · 관광수요 세부지표 (2020-01~2026-10)

Revision ID: 0005_industry_demand
Revises: 0004_existing_tables
Create Date: 2026-12-22

- 출처: 한국관광 데이터랩에서 내려받은 CSV (김경철). 월별 82개월
- datalab_industry_gender_age_spending_share  33,620행 = (제주시 21업종 + 서귀포시 20업종) × 82개월 × (성별 2 + 연령 8)
  - 긴 형식 한 표: 성별 행은 age_group='전체', 연령 행은 gender='전체'. 서귀포시 렌터카는 원본에 없음
  - 원본에 없는 연령 구간 587행은 0 으로 채우고 is_filled=true
- datalab_demand_index_monthly                   410행 = 82개월 × (종합 + 대분류 4)
- datalab_demand_indicator_monthly             3,526행 = 82개월 × 세부지표 43
- 정제·적재: spending/clean_datalab_*.py · load_cleaned_*.py 의 industry_gender_age, demand_index
- 팀 규칙: 기본키, year_month → dim_month 외래키 (읍면동 자료가 아니라 dim_region 외래키는 없음)
- upgrade 후 데이터는 적재 스크립트(임시표 → UPSERT)로 채움. downgrade 는 표를 지움 (데이터는 다시 적재)
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_industry_demand"
down_revision = "0004_existing_tables"
branch_labels = None
depends_on = None

SHARE = "datalab_industry_gender_age_spending_share"
INDEX = "datalab_demand_index_monthly"
INDICATOR = "datalab_demand_indicator_monthly"


def year_month():
    return sa.Column("year_month", sa.CHAR(length=7), nullable=False, comment="기준연월 (YYYY-MM), 팀 공통 키")


def month_fk(table):
    return sa.ForeignKeyConstraint(["year_month"], ["dim_month.year_month"], name=f"{table}_year_month_fkey")


def upgrade() -> None:
    op.create_table(
        SHARE,
        year_month(),
        sa.Column("sigungu_name", sa.TEXT(), nullable=False, comment="시군구명 (제주시/서귀포시)"),
        sa.Column("industry_mid", sa.TEXT(), nullable=False, comment="업종 중분류 ('관광총소비'는 총합 행)"),
        sa.Column("gender", sa.TEXT(), nullable=False, comment="성별 (남성/여성, 연령 구성비 행은 '전체')"),
        sa.Column("age_group", sa.TEXT(), nullable=False, comment="연령대 (10대~80대, 성별 구성비 행은 '전체')"),
        sa.Column("share_pct", sa.NUMERIC(precision=5, scale=2), nullable=False,
                  comment="구성비 (%) — 시군구·업종·월마다 성별 합 100, 연령 합 100"),
        sa.Column("is_filled", sa.BOOLEAN(), nullable=False, comment="원본에 없는 연령 구간을 0으로 채운 행이면 true"),
        month_fk(SHARE),
        sa.PrimaryKeyConstraint("year_month", "sigungu_name", "industry_mid", "gender", "age_group", name=f"{SHARE}_pkey"),
        comment="제주시·서귀포시 업종별 관광소비 금액의 성별·연령별 구성비 월별 (한국관광 데이터랩, 2020-01~2026-10). "
                "금액이 아닌 비율(%), 내국인·외국인 구분 없음. 서귀포시 렌터카는 원본에 없음",
    )
    op.create_table(
        INDEX,
        year_month(),
        sa.Column("category_large", sa.TEXT(), nullable=False,
                  comment="대분류 (관광자원수요/관광 수요 강도/관광 다양성/관광 이동거리, 종합 지수는 '종합')"),
        sa.Column("index_value", sa.NUMERIC(precision=6, scale=2), nullable=False, comment="제주 지수 값"),
        sa.Column("national_avg", sa.NUMERIC(precision=6, scale=2), nullable=True, comment="전국평균 (종합은 원본에 없어 NULL)"),
        month_fk(INDEX),
        sa.PrimaryKeyConstraint("year_month", "category_large", name=f"{INDEX}_pkey"),
        comment="제주 관광수요 지수 월별 — 종합과 대분류 4개, 대분류는 전국평균 포함 (한국관광 데이터랩, 2020-01~2026-10). "
                "사람 수·금액이 아닌 지수",
    )
    op.create_table(
        INDICATOR,
        year_month(),
        sa.Column("category_large", sa.TEXT(), nullable=False, comment="대분류"),
        sa.Column("category_mid", sa.TEXT(), nullable=False, comment="중분류 (관광체류강도, 국제적 다양성 등)"),
        sa.Column("indicator_name", sa.TEXT(), nullable=False, comment="세부지표 이름"),
        sa.Column("index_value", sa.NUMERIC(precision=6, scale=2), nullable=False, comment="제주 지수 값"),
        month_fk(INDICATOR),
        sa.PrimaryKeyConstraint("year_month", "indicator_name", name=f"{INDICATOR}_pkey"),
        comment="제주 관광수요 지수의 세부지표 43개 월별 (한국관광 데이터랩, 2020-01~2026-10). "
                "이름이 '소비액·방문자수'여도 금액·인원이 아닌 지수",
    )


def downgrade() -> None:
    for name in (INDICATOR, INDEX, SHARE):
        op.drop_table(name)
