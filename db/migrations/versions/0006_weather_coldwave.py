"""한파 날짜별 표 추가 (기상청 한파 데이터셋, 겨울 달 2020-12~2026-02)

Revision ID: 0006_weather_coldwave
Revises: 0005_industry_demand
Create Date: 2026-12-22

- 출처: 기상자료개방포털 날씨 이슈별 데이터 › 한파 (제주에서는 제주(184) 한 지점만 제공, 2020-11 부터)
- 적재: weather/etl_coldwave.py (최글라라) — 겨울 달(12·1·2월) 18개월, 541행
- 언제 왐서 겨울 탭의 '체감 영하인 날' 에 씀. 화면에는 달로 센 값만 나감
- upgrade 후 데이터는 적재 스크립트(임시표 → UPSERT)로 채움. downgrade 는 표를 지움 (데이터는 다시 적재)
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_weather_coldwave"
down_revision = "0005_industry_demand"
branch_labels = None
depends_on = None

T = "weather_coldwave_daily"


def upgrade() -> None:
    op.create_table(
        T,
        sa.Column("station_id", sa.INTEGER(), nullable=False, comment="기상청 지점번호 (제주 184)"),
        sa.Column("obs_date", sa.DATE(), nullable=False, comment="날짜"),
        sa.Column("year_month", sa.CHAR(length=7), nullable=False, comment="기준연월 (YYYY-MM), 팀 공통 키"),
        sa.Column("min_windchill_c", sa.NUMERIC(precision=4, scale=1), nullable=True,
                  comment="일 최저체감온도 (℃). 따뜻한 날은 기상청이 값을 내지 않아 빈칸"),
        sa.Column("advisory", sa.TEXT(), nullable=False, comment="한파특보 (없음/주의보/경보)"),
        sa.Column("impact_level", sa.TEXT(), nullable=True,
                  comment="한파 영향예보 (없음/관심/주의/경고/심각). 원본에 그 달 전국 값이 하나도 없으면 빈칸"),
        sa.ForeignKeyConstraint(["station_id"], ["weather_station.station_id"], name=f"{T}_station_id_fkey"),
        sa.ForeignKeyConstraint(["year_month"], ["dim_month.year_month"], name=f"{T}_year_month_fkey"),
        sa.PrimaryKeyConstraint("station_id", "obs_date", name=f"{T}_pkey"),
        comment="제주 겨울 날짜별 체감온도·한파특보·한파 영향예보 (기상청 기상자료개방포털 한파 데이터셋, 2020-12~2026-02 겨울 달)",
    )


def downgrade() -> None:
    op.drop_table(T)
