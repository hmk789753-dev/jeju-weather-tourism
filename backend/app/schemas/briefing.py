"""기관 브리핑 응답 모양 (2026-12-23 홍미경)."""
from pydantic import BaseModel, Field


class Risk(BaseModel):
    kind: str = Field(description="wind(강풍) · rain(비 잦음) · heat(폭염) · cold(추위)")
    label: str


class Festival(BaseModel):
    kind: str = Field(description="outdoor(야외 행사 추천) · indoor(실내 · 야간 행사 추천) · busy(이미 붐빔)")
    label: str


class BriefMonth(BaseModel):
    year_month: str
    season: str
    predicted: int = Field(description="예측 입도객 (전체, 명)")
    low: int
    high: int
    daily_avg: int = Field(description="예측 하루 평균 입도객")
    yoy_pct: float | None = Field(description="작년 같은 달 대비 (%)")
    accuracy_pct: float
    vs_usual_pct: float | None = Field(description="평소(최근 3년 하루 평균) 대비 붐빔 (%) — 예측 하루 평균으로 비교")
    level: str | None = Field(description="붐빔(+5% 이상) · 보통 · 한산(−5% 이하)")
    risks: list[Risk] = Field(description="그 달 평년 날씨 위험")
    festival: Festival | None


class MonthProfile(BaseModel):
    month: int
    crowd_pct: float = Field(description="최근 3년 그 달 하루 평균 입도객이 1년 하루 평균보다 몇 % 많은지")
    rain_days: float | None
    temp_c: float | None
    heatwave_days: float | None
    kind: str
    label: str


class FestivalPick(MonthProfile):
    year_month: str


class Peak(BaseModel):
    year_month: str = Field(description="예측 기간 뒤 처음 오는 성수기 달")
    crowd_pct: float
    prepare_by: str = Field(description="분산 안내(덜 붐비는 곳 · 평일 상품) 준비를 마칠 달 (성수기 2개월 전)")


class CountryShare(BaseModel):
    country: str
    share_pct: float = Field(description="같은 달(최근 3년) 외국인 중 비중 (%)")
    language: str


class ForeignMonth(BaseModel):
    year_month: str
    predicted: int = Field(description="외국인 예측 (명)")
    daily_avg: int
    share_of_total_pct: float | None = Field(description="전체 입도객 중 외국인 (%)")
    yoy_pct: float | None
    top_countries: list[CountryShare]


class LanguageShare(BaseModel):
    language: str
    share_pct: float = Field(description="다음 3개월 외국인 중 이 언어로 안내할 비중 (%) — 예측 인원 가중")


class Foreign(BaseModel):
    months: list[ForeignMonth]
    languages: list[LanguageShare]


class WeekdayPct(BaseModel):
    weekday: str
    avg: int = Field(description="하루 평균 입도객")
    pct: float = Field(description="그 기간 하루 평균 대비 (%)")
    days: int


class WeekdayMonth(BaseModel):
    year_month: str
    busiest: str
    busiest_pct: float
    quietest: str
    quietest_pct: float


class Weekdays(BaseModel):
    overall: list[WeekdayPct] = Field(description="다음 3개월과 같은 달(최근 3년) 모두의 요일 모양")
    months: list[WeekdayMonth]
    weekend_gap_pct: float | None = Field(description="금 · 토 · 일 평균 − 월 ~ 목 평균 (%p)")
    days: int


class NightMonth(BaseModel):
    year_month: str
    vs_year_pct: float | None = Field(description="그 달 야간 방문객(하루 평균)이 1년 평균보다 몇 %")
    spending_ratio_pct: float | None = Field(description="관광객(외지인) 소비 중 야간 비율 (%)")


class NightRegion(BaseModel):
    region_name: str
    sigungu_name: str | None
    night_ratio_pct: float | None


class NightPlace(BaseModel):
    name: str | None
    category: str | None
    sigungu_name: str | None


class Night(BaseModel):
    months: list[NightMonth]
    spending_ratio_year_pct: float | None
    regions: dict[str, list[NightRegion]] = Field(description="내국인 · 외국인별 야간 방문 비율 상위 동네")
    regions_period: str | None
    places: list[NightPlace] = Field(description="최근 기간 야간 인기 관광지 (숙박 제외)")


class CrowdSpot(BaseModel):
    name: str = Field(description="인기관광지 이름")
    api_name: str = Field(description="집중률 API 이름")
    city: str
    avg_rate: float = Field(description="앞으로 30일 평균 집중률 (가장 붐빌 때 = 100)")
    peak_date: str
    peak_rate: float
    busy_days: int = Field(description="집중률 80 이상인 날 수")
    rates: list[float | None] = Field(description="dates 순서의 날짜별 집중률")


class CrowdTop(BaseModel):
    name: str
    avg_rate: float


class CrowdMonth(BaseModel):
    year_month: str
    days: int = Field(description="그 달 중 예측이 있는 날 수")
    until: str
    top: list[CrowdTop]


class Crowd(BaseModel):
    start: str = Field(description="예측 첫날 (오늘)")
    end: str = Field(description="예측 마지막 날 (약 30일 뒤)")
    dates: list[str]
    matched: int = Field(description="집중률 API 와 이름이 맞은 인기관광지 수")
    spots: list[CrowdSpot]
    months: list[CrowdMonth] = Field(description="다음 3개월 중 예측 기간과 겹치는 달의 몰릴 곳")
    note: str


class Briefing(BaseModel):
    today: str
    base_month: str = Field(description="입도객 자료 마지막 달")
    usual_years: str | None = Field(description="평소 기준 해 (예: 2023–2025)")
    usual_daily: int | None = Field(description="평소(최근 3년) 하루 평균 입도객")
    months: list[BriefMonth] = Field(description="다음 3개월 (오늘 기준)")
    festival_pick: FestivalPick | None = Field(description="다음 3개월 중 행사 추천 달")
    festival_calendar: list[MonthProfile] = Field(description="1~12월 행사 적합도")
    peak: Peak | None
    foreign: Foreign | None = Field(None, description="④ 외국인 수요 · 안내 언어")
    weekdays: Weekdays | None = Field(None, description="⑤ 요일별 붐빔")
    night: Night | None = Field(None, description="⑥ 야간 관광")
    crowd: Crowd | None = Field(None, description="몰릴 곳: 관광지 집중률 예측 (앞으로 30일, API 실패 시 null)")
    note: str


# ── /api/briefing/months: 선택한 달 살펴보기 (2026-12-23) ──
class Share(BaseModel):
    name: str
    share_pct: float = Field(description="그 달 비중 (%)")
    vs_year_pp: float = Field(description="그 달 비중 − 1년 비중 (%p). + 면 그 달에 특히 많음")


class CountryPct(BaseModel):   # 위 CountryShare(① 안내 언어용)와 이름이 겹쳐 API 문서에 __1 · __2 로 보이던 것 (2026-12-23 강사 피드백)
    name: str
    share_pct: float = Field(description="그 달 외국인 중 비중 (%)")


class Who(BaseModel):
    purposes: list[Share] = Field(description="내국인 방문 목적 상위 5")
    types: list[Share] = Field(description="내국인 방문 형태 (개별여행 · 패키지 · 부분패키지)")
    ages: list[Share] = Field(description="연령대 (10대 → 70대+)")
    origins: list[Share] = Field(description="거주 시도 상위 5 (통신 기반 방문 건수)")
    countries: list[CountryPct] = Field(description="외국인 국적 상위 5 ('기타' 제외)")


class MonthSpot(BaseModel):
    name: str
    category: str | None
    share_pct: float = Field(description="그 달 관광객 검색 중 비중 (%)")
    vs_year_pct: int | None = Field(description="1년 평균 대비 그 달에 더 찾는 정도 (%)")


class TenDays(BaseModel):
    part: str = Field(description="상순 (1~10일) · 중순 (11~20일) · 하순 (21일~)")
    days: int = Field(description="센 날 수 (10년 × 관측소 4곳)")
    rain_pct: int = Field(description="비 0.1mm 이상 온 날 비율 (%)")
    wind_pct: int = Field(description="순간풍속 20m/s 이상 (강풍주의보 기준) 날 비율 (%)")
    heat_pct: int = Field(description="최고 33℃ 이상 날 비율 (%)")
    temp_c: float | None


class MonthDetail(BaseModel):
    month: int
    who: Who
    spots: list[MonthSpot] = Field(description="관광객 검색 상위 10곳")
    weather: list[TenDays]
    weather_best: str | None = Field(description="비 + 강풍 + 폭염 비율이 가장 낮은 순 (행사 날짜 후보)")


class BriefingMonths(BaseModel):
    years: str | None = Field(description="누가 오나 · 관광지 기준 해 (최근 3년)")
    weather_years: str = Field(description="날씨 기준 해 (최근 10년)")
    months: list[MonthDetail]
    note: str
