"""읍면동 정보 테이블 ORM 모델 (2026-12-21 최글라라). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from sqlalchemy import Integer, Text, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RegionWeatherStation(Base):
    """제주 43개 읍면동과 가장 가까운 기상 관측소 연결표."""

    __tablename__ = "region_weather_station"

    adm_cd: Mapped[str] = mapped_column(VARCHAR(10), primary_key=True, comment="행정동 코드")
    sigungu: Mapped[str | None] = mapped_column(Text, comment="시 (제주시 / 서귀포시)")
    region_name: Mapped[str | None] = mapped_column(Text, comment="읍면동 이름")
    region_type: Mapped[str | None] = mapped_column(Text, comment="읍면 / 동")
    station_id: Mapped[int | None] = mapped_column(Integer, comment="기상청 관측소 번호")


class MarineRegionCoastalType(Base):
    """제주 43개 읍면동의 연안 구분 (연안 도시 / 연안 어촌 / 비연안)."""

    __tablename__ = "marine_region_coastal_type"

    region_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="읍면동 이름")
    sigungu: Mapped[str | None] = mapped_column(Text, comment="행정시")
    coastal_type: Mapped[str | None] = mapped_column(Text, comment="연안 구분")
