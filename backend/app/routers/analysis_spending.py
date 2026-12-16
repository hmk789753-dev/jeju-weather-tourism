"""날씨 × 소비 결합 분석 API (담당: 김경철). 명세: docs/04_API_명세.md

/api/analysis/visitors/daily-condition (최글라라)과 같은 방법을 일별 관광 소비에 씁니다.
  그날 소비를 '같은 연월·같은 요일의 다른 날 평균'(기대값)과 비교하고,
  날씨 조건에 해당하는 날과 아닌 날의 차이를 업종별로 냅니다.
  입도객 API와 달리 날마다 비율을 평균하지 않고 '실제 합 ÷ 기대값 합 - 1'로 계산합니다.
  금액이 작은 업종은 기대값이 0에 가까운 날 하나에 비율이 수백 %씩 튀기 때문입니다.

데이터: datalab_tour_spending_industry_daily (한국관광 데이터랩, 2018-01-01 ~ 2026-10-31, 내국인·외국인)
  원본에 없어 0원으로 채운 행(is_filled)은 뺍니다.
"""
from datetime import date, timedelta
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.db import get_conn
from app.routers.analysis import CONDITIONS, pct

router = APIRouter(prefix="/api/analysis", tags=["분석 (날씨 × 관광)"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

TOTAL = "관광총소비"  # 업종 합계 행 (industry_large = '전체')
MIN_HIT_DAYS = 10             # 해당 날이 이보다 적으면 결과가 흔들려서 reliable=false
MIN_DAILY_KRW = 10_000_000    # 하루 평균 1천만 원 미만 업종도 reliable=false (작은 금액 하나에 크게 흔들림)


class IndustryEffect(BaseModel):
    industry_large: str
    industry_mid: str
    hit_days: int
    other_days: int
    avg_daily_krw: int
    hit_vs_expected_pct: float | None
    other_vs_expected_pct: float | None
    difference_pct: float | None
    reliable: bool


class SpendingConditionEffect(BaseModel):
    condition: str
    description: str
    visitor_type: str
    station_id: int
    start_date: date
    end_date: date
    total: IndustryEffect | None
    industries: list[IndustryEffect]


@router.get(
    "/spending/daily-condition",
    response_model=SpendingConditionEffect,
    summary="날씨 조건별 일 관광 소비 비교 (업종별)",
    description=(
        "그날 업종별 관광 소비를 '같은 연월·같은 요일의 다른 날 평균'(기대값)과 비교해서, 조건에 해당하는 날과 "
        "아닌 날의 평균 차이(`difference_pct`, %p)를 보여 줍니다. 주말·계절·연도(코로나) 효과는 빠지고 공휴일 효과는 남습니다. "
        "`total`은 관광 총소비, `industries`는 업종(중분류)별이며 차이가 작은(많이 줄어든) 순서입니다. "
        "차이는 '실제 소비 합 ÷ 기대값 합 - 1'로 계산합니다. 해당 날이 10일 미만이거나 하루 평균 1천만 원 미만인 업종은 "
        "`reliable=false`입니다 (외국인 업종에 많음). "
        "0원으로 채운 행(is_filled)은 뺍니다. 날씨는 `station_id` 관측소 기준(기본 184 제주시)."
    ),
)
def spending_daily_condition(
    conn: Conn,
    condition: Annotated[Literal["rain", "heavy_rain", "strong_wind", "heat"], Query(description="날씨 조건")] = "rain",
    visitor_type: Annotated[Literal["내국인", "외국인"], Query(description="방문자 구분")] = "내국인",
    industry_large: Annotated[str | None, Query(description="업종 대분류로 좁히기 (예: 여가서비스업)")] = None,
    start_date: Annotated[date, Query(description="시작 날짜 (데이터는 2018-01-01부터)")] = date(2021, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜 (데이터는 2026-10-31까지)")] = date(2025, 12, 31),
    station_id: Annotated[int, Query(description="날씨 관측소 (184 제주시 / 185 고산 / 188 성산 / 189 서귀포)")] = 184,
):
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if end_date - start_date < timedelta(days=27):
        raise HTTPException(status_code=422, detail="기간은 28일 이상이어야 합니다.")
    desc, cond_sql = CONDITIONS[condition]
    rows = conn.execute(
        f"""
        WITH d AS (
            SELECT s.industry_large, s.industry_mid, s.year_month,
                   EXTRACT(ISODOW FROM s.base_date) AS wd,
                   s.spending_krw::numeric AS v,
                   COALESCE({cond_sql}, false) AS hit
            FROM datalab_tour_spending_industry_daily s
            JOIN weather_station_daily w ON w.obs_date = s.base_date AND w.station_id = %(station)s
            WHERE s.visitor_type = %(vt)s
              AND s.base_date BETWEEN %(s)s AND %(e)s
              AND NOT s.is_filled
              AND (%(large)s::text IS NULL OR s.industry_large IN (%(large)s, '전체'))
        ),
        b AS (
            SELECT *, (SUM(v) OVER x - v) / NULLIF(COUNT(*) OVER x - 1, 0) AS expected
            FROM d WINDOW x AS (PARTITION BY industry_mid, year_month, wd)
        )
        SELECT industry_large, industry_mid,
               COUNT(*) FILTER (WHERE hit)::int     AS hit_days,
               COUNT(*) FILTER (WHERE NOT hit)::int AS other_days,
               ROUND(AVG(v))::bigint                AS avg_daily_krw,
               {pct("SUM(v) FILTER (WHERE hit) / NULLIF(SUM(expected) FILTER (WHERE hit), 0) - 1")}         AS hit_vs_expected_pct,
               {pct("SUM(v) FILTER (WHERE NOT hit) / NULLIF(SUM(expected) FILTER (WHERE NOT hit), 0) - 1")} AS other_vs_expected_pct
        FROM b
        WHERE expected > 0
        GROUP BY industry_large, industry_mid
        """,
        {"station": station_id, "vt": visitor_type, "s": start_date, "e": end_date, "large": industry_large},
    ).fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="해당 기간·조건의 데이터가 없습니다.")

    for r in rows:
        h, o = r["hit_vs_expected_pct"], r["other_vs_expected_pct"]
        r["difference_pct"] = None if h is None or o is None else round(h - o, 2)
        r["reliable"] = (
            r["hit_days"] >= MIN_HIT_DAYS and r["avg_daily_krw"] >= MIN_DAILY_KRW and r["difference_pct"] is not None
        )
    total = next((r for r in rows if r["industry_mid"] == TOTAL), None)
    industries = sorted(
        (r for r in rows if r["industry_mid"] != TOTAL),
        key=lambda r: (r["difference_pct"] is None, r["difference_pct"] if r["difference_pct"] is not None else 0),
    )
    if industry_large and not industries:
        raise HTTPException(status_code=404, detail=f"업종 대분류 '{industry_large}' 데이터가 없습니다.")
    return {
        "condition": condition, "description": desc, "visitor_type": visitor_type, "station_id": station_id,
        "start_date": start_date, "end_date": end_date, "total": total, "industries": industries,
    }


# ---------------------------------------------------------------------------
# 비의 양·연속 일수별 소비 변화 (업종 묶음: 야외·실내·숙박)
# ---------------------------------------------------------------------------
# 업종 묶음 (중분류 기준). 고정 목록이라 SQL에 넣어도 안전
INDUSTRY_GROUPS = {
    "outdoor": ("야외", ["수상운송", "골프장", "관광유원시설", "레저용품쇼핑", "캠핑장/펜션"]),
    "indoor": ("실내", ["문화서비스", "대형쇼핑몰", "면세점"]),
    "lodging": ("숙박", ["호텔", "콘도", "기타숙박"]),
}

# 단계: (값, 이름, SQL 조건). rain_mm 은 그날 강수량, streak 는 오늘까지 이어진 비 온 날 수
RAIN_LEVELS = {
    "streak": [
        ("0", "비 없음", "NOT r"),
        ("1", "비 1일째", "streak = 1"),
        ("2", "비 2일째", "streak = 2"),
        ("3+", "비 3일째 이상", "streak >= 3"),
    ],
    "amount": [
        ("0", "비 없음 (1mm 미만)", "rain_mm < 1"),
        ("1-10", "1~10mm", "rain_mm >= 1 AND rain_mm < 10"),
        ("10-30", "10~30mm", "rain_mm >= 10 AND rain_mm < 30"),
        ("30-80", "30~80mm", "rain_mm >= 30 AND rain_mm < 80"),
        ("80+", "80mm 이상", "rain_mm >= 80"),
    ],
}


class RainLevel(BaseModel):
    level: str
    label: str
    day_count: int
    total_pct: float | None
    outdoor_pct: float | None
    indoor_pct: float | None
    lodging_pct: float | None
    reliable: bool


class RainProfile(BaseModel):
    by: str
    visitor_type: str
    station_id: int
    start_date: date
    end_date: date
    groups: dict[str, list[str]]
    levels: list[RainLevel]


@router.get(
    "/spending/rain-profile",
    response_model=RainProfile,
    summary="비의 양·연속 일수별 관광 소비 변화 (총소비·야외·실내·숙박)",
    description=(
        "`by=streak`: 비가 며칠째 이어지는 날인지(1일째, 2일째, 3일째 이상), `by=amount`: 그날 강수량 단계별로 "
        "관광 소비가 기대값(같은 연월·같은 요일의 다른 날 평균)보다 몇 % 많은지/적은지 보여 줍니다. "
        "값은 '실제 합 ÷ 기대값 합 - 1'. 업종은 야외·실내·숙박으로 묶고(`groups`에 목록), 총소비는 관광총소비 행입니다. "
        "해당 날이 30일 미만인 단계는 `reliable=false`. 비는 1mm 이상, 날씨는 `station_id` 관측소 기준(기본 184 제주시)."
    ),
)
def spending_rain_profile(
    conn: Conn,
    by: Annotated[Literal["streak", "amount"], Query(description="streak: 연속 일수 / amount: 강수량 단계")] = "streak",
    visitor_type: Annotated[Literal["내국인", "외국인"], Query(description="방문자 구분")] = "내국인",
    start_date: Annotated[date, Query(description="시작 날짜 (데이터는 2018-01-01부터)")] = date(2021, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜 (데이터는 2026-10-31까지)")] = date(2025, 12, 31),
    station_id: Annotated[int, Query(description="날씨 관측소 (184 제주시 / 185 고산 / 188 성산 / 189 서귀포)")] = 184,
):
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if end_date - start_date < timedelta(days=89):
        raise HTTPException(status_code=422, detail="기간은 90일 이상이어야 합니다.")
    levels = RAIN_LEVELS[by]
    level_case = "CASE " + " ".join(f"WHEN {cond} THEN '{key}'" for key, _, cond in levels) + " END"
    group_case = "CASE WHEN s.industry_mid = '관광총소비' THEN 'total' " + " ".join(
        f"WHEN s.industry_mid IN ({', '.join(repr(m) for m in mids)}) THEN '{key}'"
        for key, (_, mids) in INDUSTRY_GROUPS.items()
    ) + " END"
    rows = conn.execute(
        f"""
        WITH w0 AS (
            -- 연속 일수는 조회 시작 전 날씨까지 보고 셉니다
            SELECT obs_date, rain_mm, rain_mm >= 1 AS r,
                   COUNT(*) FILTER (WHERE rain_mm IS NULL OR rain_mm < 1) OVER (ORDER BY obs_date) AS run_id
            FROM weather_station_daily WHERE station_id = %(station)s
        ),
        w AS (
            SELECT obs_date, rain_mm, r,
                   COUNT(*) FILTER (WHERE r) OVER (PARTITION BY run_id ORDER BY obs_date) AS streak
            FROM w0
        ),
        s AS (
            SELECT s.base_date AS d, s.year_month, {group_case} AS grp, SUM(s.spending_krw)::numeric AS v
            FROM datalab_tour_spending_industry_daily s
            WHERE s.visitor_type = %(vt)s AND s.base_date BETWEEN %(s)s AND %(e)s AND NOT s.is_filled
            GROUP BY 1, 2, 3
        ),
        b AS (
            SELECT *, (SUM(v) OVER x - v) / NULLIF(COUNT(*) OVER x - 1, 0) AS expected
            FROM s WHERE grp IS NOT NULL
            WINDOW x AS (PARTITION BY grp, year_month, EXTRACT(ISODOW FROM d))
        )
        SELECT {level_case} AS level, b.grp,
               COUNT(*)::int AS day_count,
               {pct("SUM(b.v) / NULLIF(SUM(b.expected), 0) - 1")} AS dev_pct
        FROM b JOIN w ON w.obs_date = b.d
        WHERE b.expected > 0 AND w.rain_mm IS NOT NULL
        GROUP BY 1, 2
        """,
        {"station": station_id, "vt": visitor_type, "s": start_date, "e": end_date},
    ).fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="해당 기간·관측소의 데이터가 없습니다.")

    cell = {(r["level"], r["grp"]): r for r in rows}
    out = []
    for key, label, _ in levels:
        days = cell.get((key, "total"), {}).get("day_count", 0)
        out.append({
            "level": key, "label": label, "day_count": days,
            **{f"{g}_pct": cell.get((key, g), {}).get("dev_pct") for g in ("total", *INDUSTRY_GROUPS)},
            "reliable": days >= 30,
        })
    return {
        "by": by, "visitor_type": visitor_type, "station_id": station_id,
        "start_date": start_date, "end_date": end_date,
        "groups": {name: mids for name, mids in INDUSTRY_GROUPS.values()},
        "levels": out,
    }
