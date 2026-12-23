"""소비·야간관광 API 응답 모양 (2026-12-23 김경철, routers/spending.py 에서 옮김)."""
from pydantic import BaseModel


class RegionMonthlySales(BaseModel):
    year_month: str
    region_name: str
    sales_krw: int


class IndustrySales(BaseModel):
    industry_name: str
    sales_krw: int
    share_pct: float


class IndustryMonthly(BaseModel):
    year_month: str
    consumer_type: str
    industry_name: str
    spending_krw: int


class TourMonthly(BaseModel):
    year_month: str
    visitor_type: str
    spending_krw: int


class TourIndustryMonthly(BaseModel):
    year_month: str
    visitor_type: str
    industry_large: str
    industry_mid: str
    spending_krw: int


class NightMonthly(BaseModel):
    year_month: str
    visitor_type: str
    night_visitor_cnt: int | None
    night_spending_ratio: float | None


class NightRegion(BaseModel):
    year_month_start: str
    year_month_end: str
    rank: int
    sigungu_name: str
    region_name: str
    visitor_type: str
    ratio_pct: float


class NightPoi(BaseModel):
    year_month_start: str
    year_month_end: str
    rank: int
    sigungu_name: str
    poi_name: str
    road_address: str | None
    category_mid: str | None
    category_sub: str | None


class TourIndustryShare(BaseModel):
    year_month_start: str
    year_month_end: str
    visitor_type: str
    industry_large: str
    industry_mid: str
    large_share_pct: float
    mid_share_pct: float


class TourSigunguShare(BaseModel):
    year_month_start: str
    year_month_end: str
    visitor_type: str
    sigungu_name: str
    share_pct: float
