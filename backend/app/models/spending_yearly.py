"""연 단위로 집계된 소비·야간관광 테이블 ORM 모델 (2026-12-23 김경철, 한국관광 데이터랩). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음.
year_month_start 는 그 해 1월, 2026은 1~10월 집계."""
from decimal import Decimal

from sqlalchemy import CHAR, VARCHAR, BigInteger, Integer, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NightSpendingRegion(Base):
    """기간별 야간 소비 비율이 높은 읍면동 순위."""

    __tablename__ = "datalab_night_spending_region"

    year_month_start: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    year_month_end: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="내국인/외국인/외지인/현지인")
    region_name: Mapped[str] = mapped_column(Text, primary_key=True)
    sigungu_name: Mapped[str | None] = mapped_column(Text)
    adm_cd: Mapped[str] = mapped_column(VARCHAR(10))
    night_spending_ratio: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), comment="야간관광 소비 비율 (%)")
    rank: Mapped[int | None] = mapped_column(Integer, comment="순위 (기간·구분 내)")


class NightPoiCategoryRank(Base):
    """기간별 야간 인기 관광지의 카테고리(중분류) 안 순위."""

    __tablename__ = "datalab_night_poi_category_rank"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    year_month_start: Mapped[str] = mapped_column(CHAR(7))
    year_month_end: Mapped[str] = mapped_column(CHAR(7))
    rank: Mapped[int | None] = mapped_column(Integer)
    sigungu_name: Mapped[str | None] = mapped_column(Text)
    poi_name: Mapped[str] = mapped_column(Text)
    road_address: Mapped[str | None] = mapped_column(Text)
    category_mid: Mapped[str | None] = mapped_column(Text)
    category_sub: Mapped[str | None] = mapped_column(Text)


class TourSpendingIndustryShare(Base):
    """관광 소비의 업종별 비율 (대분류 비율, 대분류 안에서 중분류 비율)."""

    __tablename__ = "datalab_tour_spending_industry_share"

    year_month_start: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    year_month_end: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True)
    industry_large: Mapped[str] = mapped_column(Text, primary_key=True)
    industry_mid: Mapped[str] = mapped_column(Text, primary_key=True)
    large_share_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), comment="전체 대비 대분류 지출 비율 (%)")
    mid_share_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), comment="대분류 안에서 중분류 지출 비율 (%)")


class TourSpendingSigunguShare(Base):
    """관광 소비의 제주시·서귀포시 비율."""

    __tablename__ = "datalab_tour_spending_sigungu_share"

    year_month_start: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    year_month_end: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True)
    sigungu_name: Mapped[str] = mapped_column(Text, primary_key=True)
    share_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), comment="지출액 비율 (%)")
