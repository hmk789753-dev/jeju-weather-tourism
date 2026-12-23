"""해수욕장 · 연안 방문자 테이블 ORM 모델 (2026-12-23 최글라라). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from decimal import Decimal

from sqlalchemy import CHAR, BigInteger, Boolean, Integer, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BeachInfo(Base):
    """해수욕장 12곳 시설."""

    __tablename__ = "beach_info"

    beach_name: Mapped[str] = mapped_column(Text, primary_key=True)
    sigungu: Mapped[str | None] = mapped_column(Text)
    region_name: Mapped[str | None] = mapped_column(Text)
    sand_area_m2: Mapped[int | None] = mapped_column(Integer)
    sand_length_m: Mapped[int | None] = mapped_column(Integer)
    toilet_count: Mapped[int | None] = mapped_column(Integer)
    shower_count: Mapped[int | None] = mapped_column(Integer)
    water_fountain_count: Mapped[int | None] = mapped_column(Integer)
    parking_spaces: Mapped[int | None] = mapped_column(Integer)


class BeachVisitorYearly(Base):
    """해수욕장마다 한 해 이용객."""

    __tablename__ = "beach_visitor_yearly"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    beach_name: Mapped[str] = mapped_column(Text, primary_key=True)
    region_name: Mapped[str | None] = mapped_column(Text)
    visitors: Mapped[int | None] = mapped_column(Integer)
    is_missing: Mapped[bool | None] = mapped_column(Boolean)
    is_approx: Mapped[bool | None] = mapped_column(Boolean)


class MarineVisitorMonthly(Base):
    """연안 유형(연안 도시 · 연안 어촌 · 비연안 등)마다 달 방문자."""

    __tablename__ = "marine_visitor_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_group: Mapped[str] = mapped_column(Text, primary_key=True)
    region_count: Mapped[int | None] = mapped_column(Integer)
    avg_visitors: Mapped[Decimal | None] = mapped_column(Numeric(12, 1))
    total_visitors: Mapped[int | None] = mapped_column(BigInteger)


class MarineVisitorRegionYearly(Base):
    """읍면동마다 한 해 방문자 (기준연도: 전년 12월 ~ 그해 11월)."""

    __tablename__ = "marine_visitor_region_yearly"

    base_year: Mapped[int] = mapped_column(Integer, primary_key=True)
    region_name: Mapped[str] = mapped_column(Text, primary_key=True)
    period_start: Mapped[str | None] = mapped_column(Text)
    period_end: Mapped[str | None] = mapped_column(Text)
    sigungu: Mapped[str | None] = mapped_column(Text)
    coastal_type: Mapped[str | None] = mapped_column(Text)
    visitors: Mapped[int | None] = mapped_column(BigInteger)
