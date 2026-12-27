"""날씨 × 관광 결합 조회 (2026-12-22 최글라라, routers/analysis.py 에서 옮김). routers/analysis.py 와 routers/insights.py 가 함께 씁니다.

2026-12-23 ORM 전환: SQL 문장 대신 select()로 씁니다. 같은 달 평균(창 함수 OVER)과 상관계수(corr)는 전처럼 DB가 계산합니다.
"""
from sqlalchemy import BigInteger, Float, Integer, Numeric, cast, func, select
from sqlalchemy.orm import Session

from app.models import BccardIndustrySpendingMonthly as Bccard
from app.models import CardRegionIndustrySales as Card
from app.models import DatalabTourSpendingMonthly as TourSpend
from app.models import DimMonth
from app.models import NightSpendingRatioMonthly as NightRatio
from app.models import VisitorIslandMonthly as Visitor
from app.models import WeatherRegionMonthly as RegionWx
from app.models import WeatherStationMonthly as Wx

WEATHER_KEYS = ["avg_temp_c", "rain_mm", "rain_days", "heatwave_days", "tropical_night_days", "max_gust_ms", "discomfort_index"]


def _r1(col):
    return cast(func.round(cast(col, Numeric), 1), Float)


def _pct(col):
    return cast(func.round(cast(100 * col, Numeric), 2), Float)


def _jeju_weather(start: str, end: str):
    """제주 전체 날씨 = 관측소 4곳 평균 (/api/weather/jeju/monthly 와 같은 방식)"""
    return (
        select(Wx.year_month, *[func.avg(getattr(Wx, k)).label(k) for k in WEATHER_KEYS])
        .where(Wx.year_month.between(start, end)).group_by(Wx.year_month).cte("jeju_weather")
    )


def _card_sales(start: str, end: str, region_name: str | None, consumer_type: str | None = None):
    """읍면동 × 달 카드 매출 (업종 합계). 합계는 Decimal 로 나와서 정수로 바꿈 (AI 해설이 소수와 함께 계산함)"""
    q = (
        select(Card.year_month, Card.region_name, cast(func.sum(Card.sales_krw), BigInteger).label("sales_krw"))
        .where(Card.year_month.between(start, end))
    )
    if region_name is not None:
        q = q.where(Card.region_name == region_name)
    if consumer_type is not None:
        q = q.where(Card.consumer_type == consumer_type)
    return q.group_by(Card.year_month, Card.region_name).cte("s")


def visitors_monthly(db: Session, start: str, end: str) -> list[dict]:
    """달마다 입도객 · 제주 날씨 · 같은 월 평균과의 차이"""
    w = _jeju_weather(start, end)
    same_month = {"partition_by": Visitor.month}
    stmt = (
        select(
            Visitor.year_month,
            *[_r1(w.c[k]).label(k) for k in ("avg_temp_c", "rain_mm", "rain_days", "heatwave_days", "max_gust_ms")],
            Visitor.total_visitors, Visitor.domestic_visitors, Visitor.foreign_visitors,
            cast(Visitor.daily_avg_visitors, Float).label("daily_avg_visitors"),
            _pct(Visitor.daily_avg_visitors / func.avg(Visitor.daily_avg_visitors).over(**same_month) - 1).label("visitors_vs_month_avg_pct"),
            _r1(w.c.rain_mm - func.avg(w.c.rain_mm).over(**same_month)).label("rain_vs_month_avg_mm"),
        )
        .join(w, w.c.year_month == Visitor.year_month)
        .order_by(Visitor.year_month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def region_spending_monthly(db: Session, start: str, end: str, region_name: str | None, consumer_type: str | None) -> list[dict]:
    """읍면동 × 달 카드 매출과 그 읍면동 날씨"""
    s = _card_sales(start, end, region_name, consumer_type)
    same_month_avg = func.avg(s.c.sales_krw).over(partition_by=[s.c.region_name, RegionWx.month])
    stmt = (
        select(
            s.c.year_month, s.c.region_name, RegionWx.sigungu,
            cast(RegionWx.avg_temp_c, Float).label("avg_temp_c"), cast(RegionWx.rain_mm, Float).label("rain_mm"),
            RegionWx.rain_days, RegionWx.heatwave_days, s.c.sales_krw,
            _pct(cast(s.c.sales_krw, Numeric) / same_month_avg - 1).label("sales_vs_month_avg_pct"),
        )
        .join(RegionWx, (RegionWx.year_month == s.c.year_month) & (RegionWx.region_name == s.c.region_name))
        .order_by(s.c.year_month, RegionWx.sigungu, RegionWx.adm_cd)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


# 제주 전체 지표 (월별). 금액과 사람 수는 달마다 날짜 수가 달라(2월 윤년 등) 하루 평균으로 바꿔 비교하고, 비율은 그대로 씁니다.
def _bccard(consumer_type: str, industry_name: str | None = None):
    q = (
        select(Bccard.year_month, (cast(func.sum(Bccard.spending_krw), Numeric) / DimMonth.days_in_month).label("y"))
        .join(DimMonth, DimMonth.year_month == Bccard.year_month).where(Bccard.consumer_type == consumer_type)
    )
    if industry_name is not None:
        q = q.where(Bccard.industry_name == industry_name)
    return q.group_by(Bccard.year_month, DimMonth.days_in_month)


def _tour_spending(visitor_type: str):
    """데이터랩 관광 총소비 (신용카드 기반, 하루 평균)"""
    return (
        select(TourSpend.year_month, (cast(TourSpend.spending_krw, Numeric) / DimMonth.days_in_month).label("y"))
        .join(DimMonth, DimMonth.year_month == TourSpend.year_month)
        .where(TourSpend.visitor_type == visitor_type, TourSpend.category == "관광총소비")
    )


TARGETS = {
    "visitors": select(Visitor.year_month, Visitor.daily_avg_visitors.label("y")),
    "domestic_visitors": select(Visitor.year_month, (cast(Visitor.domestic_visitors, Numeric) / Visitor.days_in_month).label("y")),
    "foreign_visitors": select(Visitor.year_month, (cast(Visitor.foreign_visitors, Numeric) / Visitor.days_in_month).label("y")),
    # 소비 지표 (담당: 김경철)
    "night_spending_ratio": select(NightRatio.year_month, NightRatio.night_spending_ratio.label("y")).where(NightRatio.visitor_type == "내국인"),
    "bccard_leisure": _bccard("내국인 관광객", "예술스포츠여가업"),
    "bccard_lodging": _bccard("내국인 관광객", "숙박업"),
    "bccard_food": _bccard("내국인 관광객", "음식점업"),
    "bccard_resident": _bccard("도민"),
    "tour_spending_domestic": _tour_spending("내국인"),
    "tour_spending_foreign": _tour_spending("외국인"),
}


def correlation(db: Session, weather: str, target: str, start: str, end: str, region_name: str | None) -> dict:
    """날씨 × 관광 지표 상관계수 {n, r_raw 그대로, r_seasonal_adjusted 같은 월 평균을 뺀 값}"""
    if target == "card_sales":   # 읍면동 × 달
        s = _card_sales(start, end, region_name)
        j = (
            select(cast(s.c.sales_krw, Numeric).label("y"), cast(getattr(RegionWx, weather), Numeric).label("x"), RegionWx.month, s.c.region_name)
            .join(RegionWx, (RegionWx.year_month == s.c.year_month) & (RegionWx.region_name == s.c.region_name)).cte("j")
        )
        group = [j.c.region_name, j.c.month]
    else:                        # 제주 전체 × 달
        t, w = TARGETS[target].cte("t"), _jeju_weather(start, end)
        j = select(t.c.y, w.c[weather].label("x"), func.right(t.c.year_month, 2).label("month")).join(w, w.c.year_month == t.c.year_month).cte("j")
        group = [j.c.month]
    a = select(
        j.c.x, j.c.y,
        (j.c.y / func.nullif(func.avg(j.c.y).over(partition_by=group), 0) - 1).label("y_dev"),
        (j.c.x - func.avg(j.c.x).over(partition_by=group)).label("x_dev"),
    ).cte("a")
    n, r_raw, r_adj = db.execute(
        select(cast(func.count(), Integer), func.corr(a.c.x, a.c.y), func.corr(a.c.x_dev, a.c.y_dev)).select_from(a)
    ).one()
    r3 = lambda v: None if v is None else round(float(v), 3)  # noqa: E731
    return {"n": n, "r_raw": r3(r_raw), "r_seasonal_adjusted": r3(r_adj)}
