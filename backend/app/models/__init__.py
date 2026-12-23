"""ORM 모델 — DB 테이블 하나 = 클래스 하나. 테이블 구조의 원본은 db/migrations (Alembic)."""
from app.models.card import CardRegionIndustrySales
from app.models.month import DimMonth
from app.models.spot_popular import DatalabPopularSpotMonthly
from app.models.region import MarineRegionCoastalType, RegionWeatherStation
from app.models.night import NightPoiRank, NightSpendingRatioMonthly, NightVisitorMonthly, NightVisitorRegion
from app.models.visitor import VisitorIslandDaily, VisitorIslandMonthly
from app.models.visitor_segment import (
    DomesticVisitorPurposeMonthly,
    DomesticVisitorTypeMonthly,
    ForeignVisitorCountryMonthly,
    VisitorGenderAgeMonthly,
    VisitorOriginSigunguMonthly,
)
from app.models.weather import WeatherStationDaily, WeatherStationMonthly

__all__ = [
    "CardRegionIndustrySales", "DatalabPopularSpotMonthly", "DimMonth", "DomesticVisitorPurposeMonthly", "DomesticVisitorTypeMonthly",
    "ForeignVisitorCountryMonthly", "MarineRegionCoastalType", "RegionWeatherStation", "VisitorGenderAgeMonthly",
    "VisitorIslandMonthly", "VisitorOriginSigunguMonthly", "WeatherStationDaily", "WeatherStationMonthly",
    "NightPoiRank", "NightSpendingRatioMonthly", "NightVisitorMonthly", "NightVisitorRegion", "VisitorIslandDaily",
]
