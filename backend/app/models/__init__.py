"""ORM 모델 — DB 테이블 하나 = 클래스 하나. 테이블 구조의 원본은 db/migrations (Alembic)."""
from app.models.card import CardRegionIndustrySales
from app.models.demand import DatalabDemandIndexMonthly, DatalabDemandIndicatorMonthly
from app.models.month import DimMonth
from app.models.region import MarineRegionCoastalType, RegionWeatherStation
from app.models.spending import (
    BccardIndustrySpendingMonthly,
    DatalabIndustryGenderAgeSpendingShare,
    DatalabRegionGenderAgeSpendingShare,
    DatalabTourSpendingIndustryMonthly,
    IjtoDiningPriceMonthly,
    IjtoForeignSpendingCountryMonthly,
)
from app.models.visitor import VisitorIslandMonthly
from app.models.visitor_segment import (
    DomesticVisitorPurposeMonthly,
    DomesticVisitorTypeMonthly,
    ForeignVisitorCountryMonthly,
    VisitorGenderAgeMonthly,
    VisitorOriginSigunguMonthly,
)

__all__ = [
    "BccardIndustrySpendingMonthly", "CardRegionIndustrySales", "DatalabDemandIndexMonthly", "DatalabDemandIndicatorMonthly",
    "DatalabIndustryGenderAgeSpendingShare", "DatalabRegionGenderAgeSpendingShare",
    "DatalabTourSpendingIndustryMonthly", "DimMonth",
    "DomesticVisitorPurposeMonthly", "DomesticVisitorTypeMonthly", "ForeignVisitorCountryMonthly",
    "IjtoDiningPriceMonthly", "IjtoForeignSpendingCountryMonthly", "MarineRegionCoastalType", "RegionWeatherStation",
    "VisitorGenderAgeMonthly", "VisitorIslandMonthly", "VisitorOriginSigunguMonthly",
]
