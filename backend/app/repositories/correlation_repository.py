"""날씨 × 입도객 상관분석 조회 (2026-12-22 최글라라). 달마다 값 하나씩 {연월: 값} 으로 읽기만 합니다. 계산은 services/correlation_service.py"""
from calendar import monthrange
from datetime import date

from sqlalchemy import case, func, inspect, select
from sqlalchemy.orm import Session

from app.models import VisitorIslandMonthly as Visitor, WeatherColdwaveDaily as Cold, WeatherMonsoon
from app.models import WeatherStationDaily as WxDay, WeatherStationMonthly as Wx

Monthly = dict[str, float]


def _monthly(db: Session, ym, value, start: str, end: str) -> Monthly:
    rows = db.execute(select(ym, value).where(ym.between(start, end)).group_by(ym))
    return {k: float(v) for k, v in rows if v is not None}


def visitors(db: Session, start: str, end: str) -> Monthly:
    """입도객 전체 (내국인 + 외국인)"""
    return _monthly(db, Visitor.year_month, func.sum(Visitor.domestic_visitors + Visitor.foreign_visitors), start, end)


def monsoon_days(db: Session, start: str, end: str) -> Monthly:
    """달마다 장마였던 날 수 (시작~종료일이 그 달과 겹친 날, 관측소 평균). 장마 자료가 있는 해의 6~8월만"""
    by: dict[int, list[WeatherMonsoon]] = {}
    for r in db.scalars(select(WeatherMonsoon).where(WeatherMonsoon.year.between(int(start[:4]), int(end[:4])))):
        by.setdefault(r.year, []).append(r)
    out: Monthly = {}
    for y, rs in by.items():
        for m in (6, 7, 8):
            a, b = date(y, m, 1), date(y, m, monthrange(y, m)[1])
            if start <= f"{y}-{m:02d}" <= end:
                out[f"{y}-{m:02d}"] = sum(max(0, (min(b, r.end_date) - max(a, r.start_date)).days + 1) for r in rs) / len(rs)
    return out


def chill_days(db: Session, start: str, end: str) -> Monthly | None:
    """달마다 하루 최저체감온도가 0℃ 아래인 날 수 (제주 184, 빈칸 = 따뜻한 날). 팀 DB 에 0006 을 적용하기 전이면 None"""
    if not inspect(db.connection()).has_table(Cold.__tablename__):
        return None
    return _monthly(db, Cold.year_month, func.sum(case((Cold.min_windchill_c < 0, 1), else_=0)), start, end)


def freezing_days(db: Session, start: str, end: str) -> Monthly:
    """달마다 하루 최저기온이 0℃ 아래인 날 수 (관측소마다 센 뒤 평균)"""
    n = func.sum(case((WxDay.min_temp_c < 0, 1), else_=0)) * 1.0 / func.count(func.distinct(WxDay.station_id))
    return _monthly(db, WxDay.year_month, n, start, end)


def station_monthly(db: Session, keys: list[str], start: str, end: str) -> dict[str, Monthly]:
    """관측소 월별 날씨 표에 있는 항목들의 4곳 평균. 항목마다 따로 읽지 않고 한 번에 읽음 (2026-12-23, 전에는 같은 표를 11번 읽었음)"""
    cols = [Wx.avg_max_temp_c - Wx.avg_min_temp_c if k == "temp_range_c" else getattr(Wx, k) for k in keys]
    rows = db.execute(select(Wx.year_month, *map(func.avg, cols)).where(Wx.year_month.between(start, end)).group_by(Wx.year_month)).all()
    return {k: {r[0]: float(r[i]) for r in rows if r[i] is not None} for i, k in enumerate(keys, 1)}


OTHER_TABLES = {"freezing_days": freezing_days, "chill_days": chill_days, "monsoon_days": monsoon_days}   # 월별 날씨 표에 없어 따로 읽는 항목


def weather(db: Session, keys: list[str], start: str, end: str) -> dict[str, Monthly | None]:
    """날씨 항목마다 {연월: 값}. 관측소 4곳 평균 (체감온도만 제주 한 곳). 표가 아직 없는 항목은 None"""
    out: dict[str, Monthly | None] = dict(station_monthly(db, [k for k in keys if k not in OTHER_TABLES], start, end))
    for k in keys:
        if k in OTHER_TABLES:
            out[k] = OTHER_TABLES[k](db, start, end)
    return out
