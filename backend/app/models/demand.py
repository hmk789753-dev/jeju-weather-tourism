"""관광수요 지수 테이블 ORM 모델 (2026-12-23 김경철). 열 정의는 db/migrations/versions/0005_industry_demand.py 와 같음.
출처: 한국관광 데이터랩 (월 단위). 누게 오맨 '전국과 비교한 제주'에 씁니다."""
from sqlalchemy import CHAR, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DatalabDemandIndexMonthly(Base):
    """제주 관광수요 지수 (월) — 종합 + 대분류 4개. 사람 수·금액이 아닌 지수."""

    __tablename__ = "datalab_demand_index_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    category_large: Mapped[str] = mapped_column(Text, primary_key=True, comment="대분류 (종합 지수는 '종합')")
    index_value: Mapped[float] = mapped_column(Numeric(6, 2), comment="제주 지수 값")
    national_avg: Mapped[float | None] = mapped_column(Numeric(6, 2), comment="전국평균 (종합은 원본에 없어 NULL)")


class DatalabDemandIndicatorMonthly(Base):
    """제주 관광수요 지수 세부지표 43개 (월). 이름이 '소비액·방문자수'여도 금액·사람 수가 아닌 지수, 전국평균 없음."""

    __tablename__ = "datalab_demand_indicator_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    category_large: Mapped[str] = mapped_column(Text, comment="대분류")
    category_mid: Mapped[str] = mapped_column(Text, comment="중분류")
    indicator_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="세부지표")
    index_value: Mapped[float] = mapped_column(Numeric(6, 2), comment="지수 값")
