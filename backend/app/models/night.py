"""야간 관광 테이블 ORM 모델 (2026-12-23 홍미경, 기관 브리핑에서 읽기만). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음.
출처: 한국관광 데이터랩 야간관광 (적재 최글라라). 구조 변경은 Alembic 으로만."""
from decimal import Decimal

from sqlalchemy import CHAR, BigInteger, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NightVisitorMonthly(Base):
    """월별 야간 방문객 수 (내국인 2020-01~ · 외국인 2021-01~)."""

    __tablename__ = "datalab_night_visitor_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="내국인 · 외국인")
    night_visitor_cnt: Mapped[int | None] = mapped_column(BigInteger)


class NightSpendingRatioMonthly(Base):
    """월별 전체 소비 중 야간 소비 비율 (%)."""

    __tablename__ = "datalab_night_spending_ratio_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="내국인 · 외국인 · 외지인 · 현지인")
    night_spending_ratio: Mapped[Decimal | None] = mapped_column(Numeric)


class NightVisitorRegion(Base):
    """기간별 야간 방문 비율이 높은 읍면동 순위."""

    __tablename__ = "datalab_night_visitor_region"

    year_month_start: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    year_month_end: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True)
    region_name: Mapped[str] = mapped_column(Text, primary_key=True)
    sigungu_name: Mapped[str | None] = mapped_column(Text)
    adm_cd: Mapped[str | None] = mapped_column(String)
    night_visitor_ratio: Mapped[Decimal | None] = mapped_column(Numeric, comment="그 동네 방문 중 야간 비율 (%)")
    rank: Mapped[int | None] = mapped_column(Integer)


class NightPoiRank(Base):
    """기간별 야간 인기 관광지 순위 (상위 500)."""

    __tablename__ = "datalab_night_poi_rank"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    year_month_start: Mapped[str | None] = mapped_column(CHAR(7))
    year_month_end: Mapped[str | None] = mapped_column(CHAR(7))
    rank: Mapped[int | None] = mapped_column(Integer)
    sigungu_name: Mapped[str | None] = mapped_column(Text)
    poi_name: Mapped[str | None] = mapped_column(Text)
    road_address: Mapped[str | None] = mapped_column(Text)
    category_mid: Mapped[str | None] = mapped_column(Text)
    category_sub: Mapped[str | None] = mapped_column(Text)
