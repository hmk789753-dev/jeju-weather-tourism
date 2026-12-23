"""날씨 × 관광 상관계수를 말로 풀기 (2026-12-22 최글라라, routers/analysis.py 에서 옮김). DB를 모릅니다."""
# 날씨 지표: (이름, "평소보다 ___수록")
WEATHER_LABEL = {
    "rain_mm": ("강수량", "많을"), "rain_days": ("강수일수", "많을"), "avg_temp_c": ("평균기온", "높을"),
    "heatwave_days": ("폭염일수", "많을"), "tropical_night_days": ("열대야일수", "많을"),
    "max_gust_ms": ("최대 순간풍속", "강할"), "discomfort_index": ("불쾌지수", "높을"),
}
TARGET_LABEL = {
    "visitors": "입도객", "domestic_visitors": "내국인 입도객", "foreign_visitors": "외국인 입도객",
    "card_sales": "카드 매출",
    "night_spending_ratio": "내국인 야간 소비 비율",
    "bccard_leisure": "내국인 관광객 여가업(예술·스포츠) 소비",
    "bccard_lodging": "내국인 관광객 숙박업 소비",
    "bccard_food": "내국인 관광객 음식점업 소비",
    "bccard_resident": "도민 소비",
    "tour_spending_domestic": "내국인 관광 소비",
    "tour_spending_foreign": "외국인 관광 소비",
}


def josa(word: str, with_batchim: str, without: str) -> str:
    """한글 받침에 따라 조사 고르기 (예: 강수량이 / 불쾌지수가)."""
    last = word[-1]
    has = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return word + (with_batchim if has else without)


def describe(r: float | None, weather: str, target: str) -> str:
    if r is None:
        return "계산할 수 없습니다 (데이터 부족)."
    w_name, w_more = WEATHER_LABEL[weather]
    t_name = TARGET_LABEL[target]
    size = abs(r)
    if size < 0.1:
        return f"{josa(w_name, '과', '와')} {t_name} 사이에 뚜렷한 관계가 없습니다 (r={r:.2f})."
    level = "약하게" if size < 0.3 else "어느 정도" if size < 0.5 else "뚜렷하게"
    move = "늘어나는" if r > 0 else "줄어드는"
    return (
        f"계절 효과를 빼고 보면, {josa(w_name, '이', '가')} 평소보다 {w_more}수록 {josa(t_name, '이', '가')} {level} {move} 경향입니다 "
        f"(r={r:.2f}). 함께 움직인다는 뜻이지 원인이라는 뜻은 아닙니다."
    )
