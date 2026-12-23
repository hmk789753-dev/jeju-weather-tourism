"""데이터랩 외국인 관광소비 국가별 비율 월별 표 추가 (2020-01~2026-10)

Revision ID: 0007_foreign_country_monthly
Revises: 0006_weather_coldwave
Create Date: 2026-12-23

- 출처: 한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도) › 국가별 관광소비 유형을 한 달씩 내려받은 CSV (김경철). 82개월, 2,733행
- 이미 있는 datalab_foreign_spending_country_share 는 연 단위라 계절로 나눌 수 없음 → 월별 표를 따로 둠 (연 단위 표는 그대로)
- 정제·적재: spending/clean_datalab_foreign_country_monthly.py · load_cleaned_foreign_country_monthly.py
- 팀 규칙: 기본키, year_month → dim_month 외래키
- upgrade 후 데이터는 적재 스크립트(임시표 → UPSERT)로 채움. downgrade 는 표를 지움 (데이터는 다시 적재)
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_foreign_country_monthly"
down_revision = "0006_weather_coldwave"
branch_labels = None
depends_on = None

T = "datalab_foreign_spending_country_share_monthly"


def upgrade() -> None:
    op.create_table(
        T,
        sa.Column("year_month", sa.CHAR(length=7), nullable=False, comment="기준연월 (YYYY-MM), 팀 공통 키"),
        sa.Column("country", sa.TEXT(), nullable=False, comment="국가 (팀 ijto_* 테이블 표기: 싱가폴, 호주). '기타' 포함"),
        sa.Column("spending_share_pct", sa.NUMERIC(precision=5, scale=1), nullable=False,
                  comment="그 달 외국인 관광소비 중 비율 (%), 달마다 합 100 (반올림 ±0.5)"),
        sa.ForeignKeyConstraint(["year_month"], ["dim_month.year_month"], name=f"{T}_year_month_fkey"),
        sa.PrimaryKeyConstraint("year_month", "country", name=f"{T}_pkey"),
        comment="제주 외국인 관광소비 국가별 비율 월별 (한국관광 데이터랩, 2020-01~2026-10). 금액이 아닌 비율(%). "
                "원본에 없는 국가는 행 없음. 여러 달을 합칠 때는 그 달 외국인 소비 금액으로 가중 평균",
    )


def downgrade() -> None:
    op.drop_table(T)
