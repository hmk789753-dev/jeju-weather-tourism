"""입도객 테이블 ORM 모델 (2026-12-21 홍미경). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from datetime import date
from decimal import Decimal

from sqlalchemy import CHAR, Boolean, Date, Integer, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class VisitorIslandMonthly(Base):
    """제주 월별 입도 관광객 (2016-01 ~). 출처: 제주 월간 입도 관광객 통계."""

    __tablename__ = "visitor_island_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월 YYYY-MM")
    year: Mapped[int | None] = mapped_column(Integer)
    month: Mapped[int | None] = mapped_column(Integer)
    season: Mapped[str | None] = mapped_column(Text)
    domestic_visitors: Mapped[int | None] = mapped_column(Integer, comment="내국인 (명)")
    foreign_visitors: Mapped[int | None] = mapped_column(Integer, comment="외국인 (명)")
    total_visitors: Mapped[int | None] = mapped_column(Integer, comment="전체 (명)")
    days_in_month: Mapped[int | None] = mapped_column(Integer)
    daily_avg_visitors: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    foreign_ratio: Mapped[Decimal | None] = mapped_column(Numeric(6, 4))
    yoy_change_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))


class VisitorIslandDaily(Base):
    """제주 일별 입도 관광객 (2016-01-01 ~). 빈 날은 앞뒤로 보간(is_interpolated). 기관 브리핑 요일별 붐빔에 씀 (2026-12-23)."""

    __tablename__ = "visitor_island_daily"

    visit_date: Mapped[date] = mapped_column(Date, primary_key=True)
    year_month: Mapped[str | None] = mapped_column(CHAR(7))
    weekday: Mapped[str | None] = mapped_column(Text, comment="월 ~ 일")
    domestic_visitors: Mapped[int | None] = mapped_column(Integer)
    foreign_visitors: Mapped[int | None] = mapped_column(Integer)
    total_visitors: Mapped[int | None] = mapped_column(Integer)
    is_interpolated: Mapped[bool | None] = mapped_column(Boolean, comment="자료가 없어 앞뒤로 채운 날")
    total_fixed: Mapped[bool | None] = mapped_column(Boolean)
