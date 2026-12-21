"""렌터카 표(rentcar_operation_monthly) 삭제 — 프로젝트에서 렌터카 데이터를 더 이상 쓰지 않음

Revision ID: 0002_drop_rentcar
Revises: 0001_baseline
Create Date: 2026-12-21

- 2026-12-21 팀 결정(최글라라 동의): 렌터카 데이터는 화면에서 쓰지 않으므로 API(/api/rentcar)와 함께 정리
- 지우기 전 데이터 34줄(2023-01~2025-10)은 data/backup/rentcar_operation_monthly_20261221.csv 에 백업
  (data/ 의 csv 는 GitHub에 올라가지 않음 → 홍미경 PC에 있음)
- downgrade() 는 표 구조만 다시 만듦. 데이터는 위 CSV로 다시 넣어야 함
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_drop_rentcar"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("rentcar_operation_monthly")


def downgrade() -> None:
    # 0001_baseline 의 정의를 그대로 옮김
    op.create_table(
        "rentcar_operation_monthly",
        sa.Column("year_month", sa.CHAR(length=7), nullable=False, comment="연월, 팀 공통 키 (2025-08 형식)"),
        sa.Column("registered_cars", sa.BIGINT(), nullable=True, comment="렌터카 등록 대수 (대)"),
        sa.Column("total_rental_hours", sa.BIGINT(), nullable=True, comment="총 대여 시간 (승용+승합)"),
        sa.Column("car_rental_hours", sa.BIGINT(), nullable=True, comment="승용차 대여 시간"),
        sa.Column("van_rental_hours", sa.BIGINT(), nullable=True, comment="승합차 대여 시간"),
        sa.Column("utilization_rate", sa.DOUBLE_PRECISION(precision=53), nullable=True, comment="가동률 (%)"),
        sa.ForeignKeyConstraint(["year_month"], ["dim_month.year_month"], name="rentcar_operation_monthly_year_month_fkey"),
        sa.PrimaryKeyConstraint("year_month", name="rentcar_operation_monthly_pkey"),
        comment="제주 렌터카 월별 운영 현황 (2023-01~2025-10, 제주 전체 합계 · 읍면동 구분 없음)",
    )
