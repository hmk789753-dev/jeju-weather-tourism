"""AI 인사이트 서비스 (2026-12-21 최글라라).

라우터가 모아 준 숫자(분석 결과 · 리포지토리 조회값)로
  ① 화면에 줄 집계값(data) ② 근거 문장(facts) ③ 프롬프트를 만들고, ④ AI를 부릅니다(answer).
- DB를 모릅니다. 원본 행은 AI에게 보내지 않고 집계값만 넣습니다.
- preview=true 면 AI를 부르지 않습니다 (테스트 · 프롬프트 점검은 늘 이쪽).
"""

import re

from app import ai_client

ROLE = "너는 제주 관광 데이터 분석가야. 날씨가 제주 관광(입도객, 소비)에 주는 영향을 관광업계 실무자에게 쉽게 설명해."
CAUTION = (
    "주의: 상관계수는 함께 움직이는 정도일 뿐 원인이 아니다. 2020~2023년은 코로나 구간이라 연도별 수준 차이가 섞여 있다. "
    "아래 숫자에 없는 내용은 지어내지 마."
)
CORR_METRICS = ["rain_mm", "rain_days", "avg_temp_c", "heatwave_days", "max_gust_ms"]   # 기간 전체 해설의 상관계수
REGION_CORR_METRICS = ["rain_days", "rain_mm", "avg_temp_c", "heatwave_days"]          # 읍면동 해설의 상관계수
MONTH_WEATHER = ["avg_temp_c", "rain_mm", "rain_days", "heatwave_days", "max_gust_ms"]


# ── 공통 ──
def build_prompt(task: str, facts: list[str]) -> str:
    return "\n".join([ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *[f"- {f}" for f in facts], "", CAUTION, "", ai_client.OUTPUT_RULE])


def answer(topic: str, params: dict, data: dict, prompt: str, preview: bool) -> dict:
    """preview 면 프롬프트까지만, 아니면 AI 서버를 불러 답을 정리합니다."""
    if preview:
        return {"topic": topic, "params": params, "data": data, "prompt": prompt, "result": None, "is_mock": None}
    text = ai_client.generate(prompt)
    result = ai_client.parse_ai_result(text)
    result["unverified"] = ai_client.unverified(result, [line for line in prompt.splitlines() if line.startswith("- ")])   # 근거 문장 줄
    return {"topic": topic, "params": params, "data": data, "prompt": prompt, "result": result, "is_mock": text.startswith("[MOCK]")}


def numbered_prompt(role: str, task: str, facts: list[str], caution: str, output_rule: str) -> str:
    """근거마다 [번호]를 붙인 프롬프트. facts[0] 은 기간 안내라 번호가 없고 나머지는 [1]부터."""
    lines = [f"- {facts[0]}"] + [f"- [{n}] {f}" for n, f in enumerate(facts[1:], 1)]
    return "\n".join([role, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *lines, "", caution, "", output_rule])


def basis_of(text: str) -> list[int]:
    """AI 답 원문의 "basis": [1, 3] → [1, 3] (답이 잘려도 앞쪽에 있어 대개 남음)."""
    m = re.search(r'"basis"\s*:\s*\[([\d,\s]*)', text or "")
    return [int(x) for x in re.findall(r"\d+", m.group(1))][:6] if m else []


def answer_with_evidence(topic: str, params: dict, data: dict, prompt: str, facts: list[str], preview: bool, rule: str | None = None,
                         again: bool = False) -> dict:
    """answer() 와 같은 모양 + AI가 쓴 근거 번호(basis, 범위 안의 것만)와 근거 문장(facts).
    AI를 기다리는 동안 DB 연결을 잡고 있지 않게, 부르기 전에 라우터가 세션을 먼저 닫습니다. rule = 답 길이 규칙 (없으면 ai_client 의 짧은 규칙).
    again = 기억한 답 대신 새로 물음"""
    if preview:
        return {**answer(topic, params, data, prompt, True), "facts": facts}
    text = ai_client.generate(prompt, rule or ai_client.SHORT_RULE, again)
    result = ai_client.parse_ai_result(text)
    result["basis"] = [n for n in basis_of(text) if 1 <= n < len(facts)]
    result["unverified"] = ai_client.unverified(result, facts)
    return {"topic": topic, "params": params, "data": data, "prompt": prompt, "result": result, "is_mock": text.startswith("[MOCK]"), "facts": facts}


def signed(x: float | None, unit: str = "%") -> str:
    return "자료 없음" if x is None else f"{x:+.1f}{unit}"


# ── 1. 기간 전체: 날씨가 입도객에 주는 영향 (월 단위만, 2026-12-21 일 단위 조건 비교 삭제) ──
def weather_visitors(start: str, end: str, corrs: list[dict]) -> tuple[dict, str]:
    """corrs: {weather, r_seasonal_adjusted, n} — 월 날씨 ↔ 월 입도객."""
    data = {"correlations": corrs}
    facts = [f"기간: {start} ~ {end}, 월별 자료(날씨는 관측소 4곳 평균), 같은 달 평균과의 차이끼리 비교해 계절 효과를 뺌"]
    facts += [f"월 단위 상관계수(계절 효과 제거) {c['weather']} ↔ 입도객: r={c['r_seasonal_adjusted']} ({c['n']}개월)" for c in corrs]
    prompt = build_prompt("어떤 날씨일 때 제주 입도객이 늘거나 주는 경향이 있는지 해설하고, 관광업계가 대비할 점을 제안해.", facts)
    return data, prompt


# ── 2. 한 달 해설 ──
def sales_vs_avg_pct(sales: dict) -> float | None:
    """그달 카드 매출이 같은 월 평균보다 몇 % 많았나."""
    if sales["this"] is None or not sales["avg"]:
        return None
    return round(float(100 * (sales["this"] / sales["avg"] - 1)), 2)


def month(year_month: str, start: str, end: str, rows: list[dict], sales: dict) -> tuple[dict, str] | None:
    """rows: analysis.visitors_monthly 결과 (기간 전체). 그달이 없으면 None (라우터가 404)."""
    row = next((r for r in rows if r["year_month"] == year_month), None)
    if row is None:
        return None
    m = int(year_month[5:])
    same = [r for r in rows if int(r["year_month"][5:]) == m]
    avg = lambda k: sum(r[k] or 0 for r in same) / len(same)  # noqa: E731
    sales_pct = sales_vs_avg_pct(sales)
    data = {
        "year_month": year_month, "compared_years": len(same),
        "visitors": {"daily_avg": row["daily_avg_visitors"], "vs_month_avg_pct": row["visitors_vs_month_avg_pct"]},
        "weather": {k: {"value": row[k], "month_avg": round(avg(k), 1)} for k in MONTH_WEATHER},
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
    return data, prompt


# ── 3. 읍면동 해설 ──
def region(region_name: str, start: str, end: str, rows: list[dict], info: dict, corrs: list[dict]) -> tuple[dict, str]:
    """rows: analysis.region_spending_monthly 결과 / info: 시·읍면동 유형·연안 구분."""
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
    return data, prompt
