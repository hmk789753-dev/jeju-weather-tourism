"""ORM 모델 — DB 테이블 하나 = 클래스 하나. 테이블 구조의 원본은 db/migrations (Alembic)."""
from app.models.card import CardRegionIndustrySales
from app.models.demand import DatalabDemandIndexMonthly, DatalabDemandIndicatorMonthly
from app.models.marine import BeachInfo, BeachVisitorYearly, MarineVisitorMonthly, MarineVisitorRegionYearly
from app.models.month import DimMonth
from app.models.night import NightPoiRank, NightSpendingRatioMonthly, NightVisitorMonthly, NightVisitorRegion
from app.models.region import DimRegion, MarineRegionCoastalType, NavigationArrivalRegionMonthly, RegionWeatherStation, WeatherRegionMonthly
from app.models.spending import (
    BccardIndustrySpendingMonthly,
    DatalabForeignSpendingCountryShareMonthly,
    DatalabIndustryGenderAgeSpendingShare,
    DatalabRegionGenderAgeSpendingShare,
    DatalabTourSpendingIndustryDaily,
    DatalabTourSpendingIndustryMonthly,
    DatalabTourSpendingMonthly,
    IjtoDiningPriceMonthly,
    IjtoForeignSpendingCountryMonthly,
)
from app.models.spending_yearly import NightPoiCategoryRank, NightSpendingRegion, TourSpendingIndustryShare, TourSpendingSigunguShare
from app.models.spot import DatalabCenterSpotMonthly, PopularSpot, PopularSpotMonthly, VisitjejuPlace
from app.models.spot_popular import DatalabPopularSpotMonthly
from app.models.visitor import VisitorIslandDaily, VisitorIslandMonthly
from app.models.visitor_segment import (
    CruiseForeignCountryMonthly,
    CruiseShipMonthly,
    DomesticVisitorPurposeMonthly,
    DomesticVisitorTypeMonthly,
    ForeignVisitorCountryMonthly,
    VisitorGenderAgeMonthly,
    VisitorOriginSigunguMonthly,
)
from app.models.weather import WeatherColdwaveDaily, WeatherMonsoon, WeatherStation, WeatherStationDaily, WeatherStationMonthly

__all__ = [
    "BccardIndustrySpendingMonthly", "CardRegionIndustrySales", "CruiseForeignCountryMonthly", "CruiseShipMonthly", "DatalabDemandIndexMonthly", "DatalabDemandIndicatorMonthly",
    "DatalabForeignSpendingCountryShareMonthly", "DatalabIndustryGenderAgeSpendingShare", "DatalabRegionGenderAgeSpendingShare",
    "DatalabTourSpendingIndustryDaily", "DatalabTourSpendingIndustryMonthly", "DatalabTourSpendingMonthly", "DimMonth",
    "DomesticVisitorPurposeMonthly", "DomesticVisitorTypeMonthly", "ForeignVisitorCountryMonthly",
    "IjtoDiningPriceMonthly", "IjtoForeignSpendingCountryMonthly", "MarineRegionCoastalType", "RegionWeatherStation",
    "VisitorGenderAgeMonthly", "VisitorIslandMonthly", "VisitorOriginSigunguMonthly",
    # 2026-12-22 최글라라: 관광지 창 · 지역 창 보강
    "DatalabCenterSpotMonthly", "DimRegion", "NavigationArrivalRegionMonthly", "PopularSpot", "PopularSpotMonthly",
    "VisitjejuPlace", "WeatherRegionMonthly",
    # 2026-12-22 최글라라: 날씨 × 입도객 상관분석
    "WeatherColdwaveDaily", "WeatherMonsoon", "WeatherStation", "WeatherStationDaily", "WeatherStationMonthly",
    # 2026-12-23 홍미경: 기관 브리핑 (야간 · 일별 입도객 · 데이터랩 인기관광지)
    "DatalabPopularSpotMonthly", "NightPoiRank", "NightSpendingRatioMonthly", "NightVisitorMonthly", "NightVisitorRegion",
    "VisitorIslandDaily",
    # 2026-12-23 김경철: /api/spending 의 연 단위 집계
    "NightPoiCategoryRank", "NightSpendingRegion", "TourSpendingIndustryShare", "TourSpendingSigunguShare",
    # 2026-12-23 최글라라: /api/region 전환 (해수욕장 · 연안)
    "BeachInfo", "BeachVisitorYearly", "MarineVisitorMonthly", "MarineVisitorRegionYearly",
]
