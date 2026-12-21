"""AI 인사이트 API (담당: 최글라라). 명세: docs/04_API_명세.md

흐름: DB 조회 → 집계값(요약 숫자) 계산 → 프롬프트 → 교육용 AI 서버 → JSON 정리 → 응답
- 원본 행은 AI에게 보내지 않고, 분석 API(app/routers/analysis.py)가 계산한 집계값만 넣습니다.
- preview=true 면 AI를 부르지 않고 집계값과 프롬프트만 돌려줍니다 (프롬프트 점검, AI 서버가 꺼져 있을 때).
"""
import calendar
from datetime import date
from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app import ai_client
from app.common import DEFAULT_END, DEFAULT_START, EndMonth, StartMonth, YearMonth, check_range
from app.db import get_conn
from app.routers import analysis

router = APIRouter(prefix="/api/insights", tags=["AI 인사이트"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
Preview = Annotated[bool, Query(description="true 면 AI를 부르지 않고 집계값과 프롬프트만 돌려줌")]

ROLE = "너는 제주 관광 데이터 분석가야. 날씨가 제주 관광(입도객, 소비)에 주는 영향을 관광업계 실무자에게 쉽게 설명해."
CAUTION = (
    "주의: 상관계수는 함께 움직이는 정도일 뿐 원인이 아니다. 2021~2022년은 코로나 회복기라 연도별 수준 차이가 섞여 있다. "
    "아래 숫자에 없는 내용은 지어내지 마."
)


class InsightResult(BaseModel):
    summary: str
    risks: list[str]
    actions: list[str]
    parsed: bool
    truncated: bool = False   # #13 AI 답이 잘려 끝난 문장·항목만 살렸는지


class Insight(BaseModel):
    topic: str
    params: dict[str, Any]
    data: dict[str, Any]
    prompt: str
    result: InsightResult | None
    is_mock: bool | None
    facts: list[str] | None = None   # 프롬프트에 넣은 근거 숫자 (화면에 함께 표시)


def build_prompt(task: str, facts: list[str]) -> str:
    return "\n".join([ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *[f"- {f}" for f in facts], "", CAUTION, "", ai_client.OUTPUT_RULE])


def answer(topic: str, params: dict, data: dict, prompt: str, preview: bool) -> dict:
    if preview:
        return {"topic": topic, "params": params, "data": data, "prompt": prompt, "result": None, "is_mock": None}
    text = ai_client.generate(prompt)
    return {
        "topic": topic, "params": params, "data": data, "prompt": prompt,
        "result": ai_client.parse_ai_result(text), "is_mock": text.startswith("[MOCK]"),
    }


def month_bounds(start: str, end: str) -> tuple[date, date]:
    y1, m1 = map(int, start.split("-"))
    y2, m2 = map(int, end.split("-"))
    return date(y1, m1, 1), date(y2, m2, calendar.monthrange(y2, m2)[1])


def signed(x: float | None, unit: str = "%") -> str:
    return "자료 없음" if x is None else f"{x:+.1f}{unit}"


@router.get("/ai-health", summary="AI 서버 연결·토큰 설정 확인")
def ai_health() -> dict:
    import os

    return {
        "ai_server": ai_client.AI_BASE_URL,
        "reachable": ai_client.health(),
        "token_set": bool(os.getenv("AI_TEAM_TOKEN", "").strip()),
    }


# ---------------------------------------------------------------------------
# 1. 기간 전체: 날씨가 입도객에 주는 영향
# ---------------------------------------------------------------------------
CORR_METRICS = ["rain_mm", "rain_days", "avg_temp_c", "heatwave_days", "max_gust_ms"]


@router.get(
    "/weather-visitors",
    response_model=Insight,
    summary="날씨가 입도객에 주는 영향 해설 (기간 전체)",
    description="날씨 조건별 일 입도객 차이(비·폭우·강풍·폭염)와 계절 효과를 뺀 상관계수를 AI에게 해설시킵니다. 기간 24개월 이상.",
)
def weather_visitors(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END, preview: Preview = False):
    check_range(start, end)
    s_date, e_date = month_bounds(start, end)
    conditions = []
    for cond in analysis.CONDITIONS:
        r = analysis.visitors_daily_condition(conn, condition=cond, start_date=s_date, end_date=e_date, station_id=184)
        hit = next((g for g in r["groups"] if g["group"] == "해당"), None)
        conditions.append({
            "condition": r["description"], "days": hit["day_count"] if hit else 0,
            "vs_expected_pct": hit["vs_expected_pct"] if hit else None, "difference_pct": r["difference_pct"],
        })
    corrs = []
    for w in CORR_METRICS:
        r = analysis.correlation(conn, weather=w, target="visitors", start=start, end=end, region_name=None)
        corrs.append({"weather": analysis.WEATHER_LABEL[w][0], "r_seasonal_adjusted": r["r_seasonal_adjusted"], "n": r["n"]})
    data = {"conditions": conditions, "correlations": corrs}

    facts = [f"기간: {start} ~ {end}, 날씨는 제주시 관측소 기준, 입도객은 그날 평소(같은 연월·같은 요일 평균) 대비"]
    facts += [
        f"{c['condition']}: {c['days']}일, 평소 대비 {signed(c['vs_expected_pct'])} (해당 안 되는 날과의 차이 {signed(c['difference_pct'], '%p')})"
        for c in conditions
    ]
    facts += [f"월 단위 상관계수(계절 효과 제거) {c['weather']} ↔ 입도객: r={c['r_seasonal_adjusted']}" for c in corrs]
    prompt = build_prompt("어떤 날씨에서 제주 입도객이 얼마나 줄거나 느는지 해설하고, 관광업계가 대비할 점을 제안해.", facts)
    return answer("weather-visitors", {"start": start, "end": end}, data, prompt, preview)


# ---------------------------------------------------------------------------
# 2. 한 달 해설: 그달 날씨와 입도객이 평년(같은 월 평균)과 얼마나 달랐나
# ---------------------------------------------------------------------------
@router.get(
    "/month",
    response_model=Insight,
    summary="한 달 해설 (그달 날씨·입도객·카드 매출이 같은 월 평균과 얼마나 달랐나)",
)
def month(conn: Conn, year_month: YearMonth, preview: Preview = False):
    start = min(DEFAULT_START, year_month)
    end = max(DEFAULT_END, year_month)
    rows = analysis.visitors_monthly(conn, start=start, end=end)
    row = next((r for r in rows if r["year_month"] == year_month), None)
    if row is None:
        raise HTTPException(status_code=404, detail=f"{year_month} 의 입도객·날씨 데이터가 없습니다.")
    m = int(year_month[5:])
    same = [r for r in rows if int(r["year_month"][5:]) == m]
    avg = lambda k: sum(r[k] or 0 for r in same) / len(same)  # noqa: E731
    sales = conn.execute(
        """
        WITH t AS (
            SELECT year_month, SUM(sales_krw)::numeric AS s FROM card_region_industry_sales
            WHERE year_month BETWEEN %(start)s AND %(end)s AND substr(year_month, 6, 2) = %(mm)s
            GROUP BY year_month
        )
        SELECT (SELECT s FROM t WHERE year_month = %(ym)s) AS this, AVG(s) AS avg, COUNT(*) AS n FROM t
        """,
        {"start": start, "end": end, "mm": year_month[5:], "ym": year_month},
    ).fetchone()
    sales_pct = None
    if sales["this"] is not None and sales["avg"]:
        sales_pct = round(float(100 * (sales["this"] / sales["avg"] - 1)), 2)
    data = {
        "year_month": year_month, "compared_years": len(same),
        "visitors": {"daily_avg": row["daily_avg_visitors"], "vs_month_avg_pct": row["visitors_vs_month_avg_pct"]},
        "weather": {
            k: {"value": row[k], "month_avg": round(avg(k), 1)}
            for k in ["avg_temp_c", "rain_mm", "rain_days", "heatwave_days", "max_gust_ms"]
        },
        "card_sales_vs_month_avg_pct": sales_pct,
    }
    w = data["weather"]
    facts = [
        f"{year_month} 제주 (같은 {m}월 {len(same)}개 연도 평균과 비교, 기간 {start} ~ {end})",
        f"일평균 입도객 {row['daily_avg_visitors']:,.0f}명, 같은 월 평균 대비 {signed(row['visitors_vs_month_avg_pct'])}",
        f"카드 매출(43개 읍면동 합계) 같은 월 평균 대비 {signed(sales_pct)}",
        f"평균기온 {w['avg_temp_c']['value']}℃ (평균 {w['avg_temp_c']['month_avg']}℃)",
        f"강수량 {w['rain_mm']['value']}mm (평균 {w['rain_mm']['month_avg']}mm), 강수일수 {w['rain_days']['value']}일 (평균 {w['rain_days']['month_avg']}일)",
        f"폭염일수 {w['heatwave_days']['value']}일 (평균 {w['heatwave_days']['month_avg']}일), 최대 순간풍속 {w['max_gust_ms']['value']}m/s (평균 {w['max_gust_ms']['month_avg']}m/s)",
    ]
    prompt = build_prompt(f"{year_month} 제주 관광이 평년 같은 달보다 어땠는지, 날씨와 함께 해설해.", facts)
    return answer("month", {"year_month": year_month}, data, prompt, preview)


# ---------------------------------------------------------------------------
# 3. 읍면동 해설: 날씨에 따른 그 지역 카드 매출
# ---------------------------------------------------------------------------
@router.get(
    "/region",
    response_model=Insight,
    summary="읍면동 해설 (날씨에 따른 카드 매출 변화)",
)
def region(
    conn: Conn,
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["애월읍"])],
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    preview: Preview = False,
):
    rows = analysis.region_spending_monthly(conn, start=start, end=end, region_name=region_name, consumer_type=None)
    info = conn.execute(
        """
        SELECT r.sigungu, r.region_type, m.coastal_type FROM region_weather_station r
        LEFT JOIN marine_region_coastal_type m USING (region_name) WHERE r.region_name = %(r)s
        """,
        {"r": region_name},
    ).fetchone()
    corrs = []
    for w in ["rain_days", "rain_mm", "avg_temp_c", "heatwave_days"]:
        r = analysis.correlation(conn, weather=w, target="card_sales", start=start, end=end, region_name=region_name)
        corrs.append({"weather": analysis.WEATHER_LABEL[w][0], "r_seasonal_adjusted": r["r_seasonal_adjusted"], "n": r["n"]})
    ranked = sorted((r for r in rows if r["sales_vs_month_avg_pct"] is not None), key=lambda r: r["sales_vs_month_avg_pct"])
    pick = lambda r: {k: r[k] for k in ["year_month", "sales_vs_month_avg_pct", "avg_temp_c", "rain_mm", "rain_days", "heatwave_days"]}  # noqa: E731
    data = {
        "region": {"region_name": region_name, **info},
        "months": len(rows),
        "total_sales_krw": sum(r["sales_krw"] for r in rows),
        "correlations": corrs,
        "worst_months": [pick(r) for r in ranked[:3]],
        "best_months": [pick(r) for r in ranked[-3:][::-1]],
    }
    fmt = lambda r: (  # noqa: E731
        f"{r['year_month']}: 매출 {signed(r['sales_vs_month_avg_pct'])}, 기온 {r['avg_temp_c']}℃, "
        f"강수 {r['rain_mm']}mm·{r['rain_days']}일, 폭염 {r['heatwave_days']}일"
    )
    facts = [
        f"{info['sigungu']} {region_name} ({info['region_type']}, {info['coastal_type'] or '연안 유형 미상'}), 기간 {start} ~ {end}, {len(rows)}개월",
        f"카드 매출 합계 {data['total_sales_krw'] / 1e8:,.1f}억 원",
        *[f"상관계수(계절 효과 제거) {c['weather']} ↔ 카드 매출: r={c['r_seasonal_adjusted']}" for c in corrs],
        "같은 월 평균보다 매출이 가장 적었던 달: " + " / ".join(fmt(r) for r in data["worst_months"]),
        "같은 월 평균보다 매출이 가장 많았던 달: " + " / ".join(fmt(r) for r in data["best_months"]),
    ]
    prompt = build_prompt(f"{region_name}의 카드 매출이 날씨에 따라 어떻게 달라지는지 해설하고, 지역 상인에게 제안해.", facts)
    return answer("region", {"region_name": region_name, "start": start, "end": end}, data, prompt, preview)
