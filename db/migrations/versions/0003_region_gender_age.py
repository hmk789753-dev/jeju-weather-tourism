"""읍면동 성·연령 구성비 표 2개 추가 (관광소비 · 방문자수, 데이터랩 2020-01~2026-10)

Revision ID: 0003_region_gender_age
Revises: 0002_drop_rentcar
Create Date: 2026-12-22

- 출처: 한국관광 데이터랩 지역별 관광소비/방문자 성·연령 구성비 (제주특별자치도 읍면동 43곳, 월별 82개월)
- 정제: spending/clean_datalab_region_gender_age.py, 적재: spending/load_cleaned_region_gender_age.py (김경철)
  - 표마다 35,260행 = 82개월 × 43동 × (성별 2 + 연령 8)
  - 긴 형식 한 표: 성별 행은 age_group='전체', 연령 행은 gender='전체'. 읍면동·월마다 성별 합 100, 연령 합 100
  - 원본에 없는 연령 구간(소규모 동의 10대·80대, 관광소비 103행)은 0 으로 채우고 is_filled=true
- 팀 규칙: 기본키, year_month → dim_month, region_name·adm_cd → dim_region 외래키
- upgrade 후 데이터는 적재 스크립트(임시표 → UPSERT)로 채움. downgrade 는 표를 지움 (데이터는 다시 적재)
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_region_gender_age"
down_revision = "0002_drop_rentcar"
branch_labels = None
depends_on = None

SRC = "한국관광 데이터랩 지역별 관광소비/방문자 성·연령 구성비(제주특별자치도 읍면동)"
TABLES = {
    # 표 이름: (테이블 설명, 연령 구간)
    "datalab_region_gender_age_spending_share": (
        f"제주 읍면동별 관광소비 금액의 성별·연령별 구성비 월별 ({SRC}, 2020-01~2026-10). 금액이 아닌 비율(%)이고, 연령은 10대~80대",
        "10대~80대",
    ),
    "datalab_region_gender_age_visitor_share": (
        f"제주 읍면동별 방문자 수의 성별·연령별 구성비 월별 ({SRC}, 2020-01~2026-10). 인원이 아닌 비율(%)이고, 연령은 10대 미만~70대",
        "10대 미만~70대",
    ),
}


def upgrade() -> None:
    for name, (comment, ages) in TABLES.items():
        op.create_table(
            name,
            sa.Column("year_month", sa.CHAR(length=7), nullable=False, comment="기준연월 (YYYY-MM), 팀 공통 키"),
            sa.Column("sigungu_name", sa.TEXT(), nullable=False, comment="시군구명 (제주시/서귀포시)"),
            sa.Column("region_name", sa.TEXT(), nullable=False, comment="읍면동(행정동) 이름, 팀 공통 키"),
            sa.Column("adm_cd", sa.CHAR(length=10), nullable=False, comment="행정동 코드 (행정안전부 10자리)"),
            sa.Column("gender", sa.TEXT(), nullable=False, comment="성별 (남성/여성, 연령 구성비 행은 '전체')"),
            sa.Column("age_group", sa.TEXT(), nullable=False, comment=f"연령대 ({ages}, 성별 구성비 행은 '전체')"),
            sa.Column("share_pct", sa.NUMERIC(precision=5, scale=2), nullable=False,
                      comment="구성비 (%) — 읍면동·월마다 성별 합 100, 연령 합 100"),
            sa.Column("is_filled", sa.BOOLEAN(), nullable=False, comment="원본에 없는 연령 구간을 0으로 채운 행이면 true"),
            sa.ForeignKeyConstraint(["year_month"], ["dim_month.year_month"], name=f"{name}_year_month_fkey"),
            sa.ForeignKeyConstraint(["region_name"], ["dim_region.region_name"], name=f"{name}_region_name_fkey"),
            sa.ForeignKeyConstraint(["adm_cd"], ["dim_region.adm_cd"], name=f"{name}_adm_cd_fkey"),
            sa.PrimaryKeyConstraint("year_month", "region_name", "gender", "age_group", name=f"{name}_pkey"),
            comment=comment,
        )


def downgrade() -> None:
    for name in reversed(TABLES):
        op.drop_table(name)
