"""ORM 모델 — DB 테이블 하나 = 클래스 하나. 테이블 구조의 원본은 db/migrations (Alembic)."""
from app.models.card import CardRegionIndustrySales
from app.models.month import DimMonth
from app.models.region import MarineRegionCoastalType, RegionWeatherStation
from app.models.visitor import VisitorIslandMonthly
from app.models.visitor_segment import (
    DomesticVisitorPurposeMonthly,
    DomesticVisitorTypeMonthly,
    ForeignVisitorCountryMonthly,
    VisitorGenderAgeMonthly,
    VisitorOriginSigunguMonthly,
)
from app.models.weather import WeatherStationMonthly

__all__ = [
    "CardRegionIndustrySales", "DimMonth", "DomesticVisitorPurposeMonthly", "DomesticVisitorTypeMonthly",
    "ForeignVisitorCountryMonthly", "MarineRegionCoastalType", "RegionWeatherStation", "VisitorGenderAgeMonthly",
    "VisitorIslandMonthly", "VisitorOriginSigunguMonthly", "WeatherStationMonthly",
]
