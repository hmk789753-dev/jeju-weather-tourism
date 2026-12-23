"""한국관광 데이터랩 인기관광지 ORM 모델 (2026-12-23 홍미경, 기관 브리핑 '몰릴 곳'에서 읽기만).
출처: 한국관광 데이터랩 인기관광지 (내비게이션 목적지 검색 Top 100, 적재 최글라라 etl/load_datalab_popular.py). 구조 변경은 Alembic 으로만."""
from sqlalchemy import CHAR, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DatalabPopularSpotMonthly(Base):
    """달 · 구분(전체 · 현지인 · 외지인)별 인기관광지 검색 수 Top 100 (검색 수 = 관심, 방문객 수 아님)."""

    __tablename__ = "datalab_popular_spot_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="전체 · 현지인 · 외지인")
    poi_id: Mapped[str] = mapped_column(Text, primary_key=True)
    rank: Mapped[int | None] = mapped_column(Integer)
    spot_name: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    search_count: Mapped[int | None] = mapped_column(Integer)
