"""날씨 × 일별 관광 소비 계산 (2026-12-23 김경철, routers/analysis_spending.py 에서 옮김). DB를 모릅니다.

날마다 비율을 평균하지 않고 '실제 합 ÷ 기대값 합 - 1'로 계산합니다.
금액이 작은 업종은 기대값이 0에 가까운 날 하나에 비율이 수백 %씩 튀기 때문입니다.
"""
from decimal import ROUND_HALF_UP, Decimal

TOTAL = "관광총소비"          # 업종 합계 행 (industry_large = '전체')
MIN_HIT_DAYS = 10             # 해당 날이 이보다 적으면 결과가 흔들려서 reliable=false
MIN_DAILY_KRW = 10_000_000    # 하루 평균 1천만 원 미만 업종도 reliable=false (작은 금액 하나에 크게 흔들림)
MIN_LEVEL_DAYS = 30           # 비 단계마다 필요한 날 수

CONDITION_LABEL = {
    "rain": "비 온 날 (강수 1mm 이상)",
    "heavy_rain": "많은 비 (강수 30mm 이상)",
    "strong_wind": "강풍 (최대 순간풍속 20m/s 이상)",
    "heat": "폭염 (최고기온 33℃ 이상)",
}
# 업종 묶음 (중분류 기준): 열쇠 → (이름, 업종들)
INDUSTRY_GROUPS = {
    "outdoor": ("야외", ["수상운송", "골프장", "관광유원시설", "레저용품쇼핑", "캠핑장/펜션"]),
    "indoor": ("실내", ["문화서비스", "대형쇼핑몰", "면세점"]),
    "lodging": ("숙박", ["호텔", "콘도", "기타숙박"]),
}
# 비 단계: (값, 이름). 값은 리포지토리가 돌려주는 level 과 같음
RAIN_LEVELS = {
    "streak": [("0", "비 없음"), ("1", "비 1일째"), ("2", "비 2일째"), ("3+", "비 3일째 이상")],
    "amount": [("0", "비 없음 (1mm 미만)"), ("1-10", "1~10mm"), ("10-30", "10~30mm"), ("30-80", "30~80mm"), ("80+", "80mm 이상")],
}


def vs_expected_pct(actual: Decimal | None, expected: Decimal | None) -> float | None:
    """실제 합이 기대값 합보다 몇 % 많은지/적은지 (소수 둘째 자리, 반올림은 DB의 ROUND 와 같은 방식)."""
    if actual is None or not expected:
        return None
    return float((100 * (actual / expected - 1)).quantize(Decimal("0.01"), ROUND_HALF_UP))


def condition_effect(rows: list[dict]) -> tuple[dict | None, list[dict]]:
    """업종별 (해당 날 − 아닌 날) 차이. (총소비, 많이 줄어든 순서의 업종들)"""
    out = []
    for r in rows:
        h, o = vs_expected_pct(r["hit_sum"], r["hit_expected"]), vs_expected_pct(r["other_sum"], r["other_expected"])
        diff = None if h is None or o is None else round(h - o, 2)
        out.append({
            **{k: r[k] for k in ("industry_large", "industry_mid", "hit_days", "other_days", "avg_daily_krw")},
            "hit_vs_expected_pct": h, "other_vs_expected_pct": o, "difference_pct": diff,
            "reliable": r["hit_days"] >= MIN_HIT_DAYS and r["avg_daily_krw"] >= MIN_DAILY_KRW and diff is not None,
        })
    total = next((r for r in out if r["industry_mid"] == TOTAL), None)
    industries = sorted((r for r in out if r["industry_mid"] != TOTAL),
                        key=lambda r: (r["difference_pct"] is None, r["difference_pct"] or 0, r["industry_mid"]))
    return total, industries


def rain_levels(by: str, rows: list[dict]) -> list[dict]:
    """비 단계마다 총소비·야외·실내·숙박이 기대값보다 몇 % 다른지. 자료가 없는 단계도 빈칸으로 넣음."""
    cell = {(r["level"], r["grp"]): r for r in rows}
    out = []
    for key, label in RAIN_LEVELS[by]:
        days = cell.get((key, "total"), {}).get("day_count", 0)
        pcts = {}
        for g in ("total", *INDUSTRY_GROUPS):
            c = cell.get((key, g))
            pcts[f"{g}_pct"] = vs_expected_pct(c["actual"], c["expected"]) if c else None
        out.append({"level": key, "label": label, "day_count": days, **pcts, "reliable": days >= MIN_LEVEL_DAYS})
    return out
