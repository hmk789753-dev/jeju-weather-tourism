"""관광지 테이블 ORM 모델 (2026-12-22 최글라라). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음.
(datalab_center_spot_monthly 는 팀 DB 에 있지만 0001 기록에는 빠져 있어 DB 의 실제 열을 보고 적음)"""
from sqlalchemy import CHAR, VARCHAR, Double, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PopularSpot(Base):
    """인기관광지 검색 Top 30 에 한 번이라도 든 관광지 목록 (이름 → 읍면동·좌표)."""

    __tablename__ = "popular_spot"

    spot_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="관광지 표준명")
    category: Mapped[str | None] = mapped_column(Text)
    sigungu: Mapped[str | None] = mapped_column(Text)
    region_name: Mapped[str | None] = mapped_column(Text, comment="읍면동")
    adm_cd: Mapped[str | None] = mapped_column(VARCHAR(10))
    lat: Mapped[float | None] = mapped_column(Double)
    lon: Mapped[float | None] = mapped_column(Double)


class PopularSpotMonthly(Base):
    """달마다 연령대별 인기관광지 검색 Top 30 (검색 수 = 관심이며 방문객 수가 아님)."""

    __tablename__ = "popular_spot_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    age_group: Mapped[str] = mapped_column(Text, primary_key=True, comment="전체 / 20대 … 60대이상")
    spot_name_raw: Mapped[str] = mapped_column(Text, primary_key=True)
    spot_name: Mapped[str | None] = mapped_column(Text, comment="관광지 표준명")
    rank: Mapped[int | None] = mapped_column(Integer)
    search_count: Mapped[int | None] = mapped_column(Integer)


class DatalabCenterSpotMonthly(Base):
    """한국관광 데이터랩: 달마다 내비 동선 중심 관광지 상위 100곳 (숙박 분류 포함)."""

    __tablename__ = "datalab_center_spot_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    poi_id: Mapped[str] = mapped_column(Text, primary_key=True)
    rank: Mapped[int | None] = mapped_column(Integer)
    spot_name: Mapped[str | None] = mapped_column(Text)
    sigungu: Mapped[str | None] = mapped_column(Text)
    category_large: Mapped[str | None] = mapped_column(Text, comment="관광지 / 숙박")
    category_mid: Mapped[str | None] = mapped_column(Text, comment="자연관광 · 문화관광 · 쇼핑 …")
    centrality: Mapped[float | None] = mapped_column(Double)
    lat: Mapped[float | None] = mapped_column(Double)
    lon: Mapped[float | None] = mapped_column(Double)


class VisitjejuPlace(Base):
    """비짓제주에 소개된 장소 (식당·숙소 포함). 좌표 → 읍면동 찾기와 /api/region/places 에 씀."""

    __tablename__ = "visitjeju_place"

    place_name: Mapped[str] = mapped_column(Text, primary_key=True)
    mention_count: Mapped[int | None] = mapped_column(Integer)
    sigungu: Mapped[str | None] = mapped_column(Text)
    region_name: Mapped[str | None] = mapped_column(Text)
    adm_cd: Mapped[str | None] = mapped_column(VARCHAR(10))
    region_method: Mapped[str | None] = mapped_column(Text, comment="경계 안 / 가까운 경계")
    lat: Mapped[float | None] = mapped_column(Double)
    lon: Mapped[float | None] = mapped_column(Double)
    road_address: Mapped[str | None] = mapped_column(Text)
