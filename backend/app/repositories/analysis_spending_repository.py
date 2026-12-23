"""날씨 × 일별 관광 소비 읽기 (2026-12-23 김경철, routers/analysis_spending.py 에서 옮김).

기대값 = 같은 연월·같은 요일의 '다른 날' 평균. 합계까지만 DB에서 구하고, 비율(%)은 services/analysis_spending_service.py 가 계산합니다.
원본에 없어 0원으로 채운 행(is_filled)은 뺍니다.
"""
from datetime import date

from sqlalchemy import BigInteger, Numeric, and_, case, cast, extract, func, not_, or_, select
from sqlalchemy.orm import Session

from app.models import DatalabTourSpendingIndustryDaily as Spend
from app.models import WeatherStationDaily as Weather

RAIN_MM = 1   # 하루 1mm 이상이면 '비 온 날'

CONDITIONS = {
    "rain": Weather.rain_mm >= RAIN_MM,
    "heavy_rain": Weather.rain_mm >= 30,
    "strong_wind": Weather.max_gust_ms >= 20,
    "heat": Weather.max_temp_c >= 33,
}


def _expected(v, *same):
    """자기 날을 뺀 평균 = (묶음 합 − 그날) ÷ (날 수 − 1). 하루뿐이면 NULL."""
    return (func.sum(v).over(partition_by=same) - v) / func.nullif(func.count().over(partition_by=same) - 1, 0)


def condition_sums(db: Session, condition: str, visitor_type: str, industry_large: str | None,
                   start: date, end: date, station_id: int) -> list[dict]:
    """업종마다 조건에 해당하는 날 · 아닌 날의 날 수, 실제 합, 기대값 합. 대분류로 좁혀도 총합('전체') 행은 함께."""
    q = (
        select(Spend.industry_large, Spend.industry_mid, Spend.year_month, extract("isodow", Spend.base_date).label("wd"),
               cast(Spend.spending_krw, Numeric).label("v"), func.coalesce(CONDITIONS[condition], False).label("hit"))
        .join(Weather, and_(Weather.obs_date == Spend.base_date, Weather.station_id == station_id))
        .where(Spend.visitor_type == visitor_type, Spend.base_date.between(start, end), not_(Spend.is_filled))
    )
    if industry_large is not None:
        q = q.where(Spend.industry_large.in_([industry_large, "전체"]))
    d = q.cte("d")
    b = select(d, _expected(d.c.v, d.c.industry_mid, d.c.year_month, d.c.wd).label("expected")).cte("b")
    hit, other = b.c.hit, not_(b.c.hit)
    stmt = (
        select(b.c.industry_large, b.c.industry_mid,
               func.count().filter(hit).label("hit_days"), func.count().filter(other).label("other_days"),
               cast(func.round(func.avg(b.c.v)), BigInteger).label("avg_daily_krw"),
               func.sum(b.c.v).filter(hit).label("hit_sum"), func.sum(b.c.expected).filter(hit).label("hit_expected"),
               func.sum(b.c.v).filter(other).label("other_sum"), func.sum(b.c.expected).filter(other).label("other_expected"))
        .where(b.c.expected > 0)
        .group_by(b.c.industry_large, b.c.industry_mid)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def rain_level_sums(db: Session, by: str, visitor_type: str, groups: dict[str, list[str]],
                    start: date, end: date, station_id: int) -> list[dict]:
    """비 단계 × 업종 묶음('total' = 관광총소비)마다 날 수, 실제 합, 기대값 합. by = streak 이어진 일수 / amount 강수량."""
    rainy = Weather.rain_mm >= RAIN_MM
    # 비가 안 온 날을 만날 때마다 번호가 커짐 → 같은 번호 = 이어서 비 온 날들. 조회 시작 전 날씨까지 보고 셈
    w0 = (
        select(Weather.obs_date, Weather.rain_mm, rainy.label("r"),
               func.count().filter(or_(Weather.rain_mm.is_(None), Weather.rain_mm < RAIN_MM)).over(order_by=Weather.obs_date).label("run_id"))
        .where(Weather.station_id == station_id)
        .cte("w0")
    )
    w = select(w0.c.obs_date, w0.c.rain_mm, w0.c.r,
               func.count().filter(w0.c.r).over(partition_by=w0.c.run_id, order_by=w0.c.obs_date).label("streak")).cte("w")

    grp = case((Spend.industry_mid == "관광총소비", "total"), *[(Spend.industry_mid.in_(mids), key) for key, mids in groups.items()])
    g = (
        select(Spend.base_date.label("d"), Spend.year_month, grp.label("grp"), Spend.spending_krw)
        .where(Spend.visitor_type == visitor_type, Spend.base_date.between(start, end), not_(Spend.is_filled))
        .cte("g")
    )
    s = (
        select(g.c.d, g.c.year_month, g.c.grp, cast(func.sum(g.c.spending_krw), Numeric).label("v"))
        .where(g.c.grp.is_not(None)).group_by(g.c.d, g.c.year_month, g.c.grp).cte("s")
    )
    b = select(s, _expected(s.c.v, s.c.grp, s.c.year_month, extract("isodow", s.c.d)).label("expected")).cte("b")

    mm, days = w.c.rain_mm, w.c.streak
    level = {
        "streak": case((not_(w.c.r), "0"), (days == 1, "1"), (days == 2, "2"), (days >= 3, "3+")),
        "amount": case((mm < 1, "0"), (mm < 10, "1-10"), (mm < 30, "10-30"), (mm < 80, "30-80"), else_="80+"),
    }[by]
    x = (
        select(level.label("level"), b.c.grp, b.c.v, b.c.expected)
        .join(w, w.c.obs_date == b.c.d).where(b.c.expected > 0, mm.is_not(None)).cte("x")
    )
    stmt = (
        select(x.c.level, x.c.grp, func.count().label("day_count"),
               func.sum(x.c.v).label("actual"), func.sum(x.c.expected).label("expected"))
        .group_by(x.c.level, x.c.grp)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]
