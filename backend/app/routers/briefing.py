"""기관 브리핑 API (담당: 홍미경, 2026-12-23). 명세: docs/04_API_명세.md

제주관광공사 · 도 관광 부서용 '다음 3개월 홍보 · 분산 계획' 요약 — 홍보 시기(붐빔 · 날씨 위험), 축제 · 행사 적기, 성수기 분산 안내 시점,
④ 외국인 수요 · 안내 언어 ⑤ 요일별 붐빔 ⑥ 야간 관광 (services/briefing_extra.py, repositories/briefing_repository.py).
층 구조: 라우터(여기, URL만) → 서비스(services/briefing_service.py, 계산) → 리포지토리(visitor · weather, ORM 읽기)
예측은 services/forecast_service.py 를 그대로 씀. DB 오류는 logging_setup.py 가 한 곳에서 503/500 으로 바꿈.
기상청 API 는 부르지 않음 (평년 날씨만 → 빠름). 몰릴 곳은 관광공사 집중률 API(tour_client, 3초 · 6시간 캐시, 실패하면 crowd = null).
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import tour_client
from app.database import get_db
from app.repositories import briefing_repository, visitor_repository, weather_repository
from app.schemas.briefing import Briefing, BriefingMonths
from app.services import briefing_extra, briefing_service, forecast_service

router = APIRouter(prefix="/api/briefing", tags=["기관 브리핑"])

Db = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=Briefing,
    summary="기관 브리핑: 다음 3개월 붐빔 · 날씨 위험 · 행사 적기 · 홍보 · 분산 안내 시점",
    description=(
        "오늘 기준 다음 3개월 입도객 예측을 **평소(최근 3년 월평균)** 와 비교해 붐빔(%)·단계를 주고, 그 달 평년 날씨 위험(강풍 · 비 · 폭염 · 추위)을 붙입니다. "
        "`festival_calendar`: 1~12월을 관광객이 적은가(분산 효과) + 야외 날씨로 야외 · 실내 · 이미 붐빔으로 나눔. "
        "`festival_pick`: 다음 3개월 중 행사 추천 달. `peak`: 그 뒤 처음 오는 성수기와 분산 안내 준비를 마칠 달. "
        "`foreign`: 달별 외국인 예측 + 같은 달(최근 3년) 국적 비중 → 안내 언어. `weekdays`: 같은 달 요일별 하루 평균 대비 %. "
        "`crowd`: 한국관광공사 관광지 집중률 예측(앞으로 30일) 중 관광객이 많이 찾는 인기관광지만 — 붐빌 곳 · 날짜, 다음 3개월 중 겹치는 달의 몰릴 곳 (API 실패 시 null). "
        "`night`: 야간 방문객 계절 차이 · 관광객 소비 중 야간 비율 · 야간 방문이 많은 동네 · 야간 인기 장소."
    ),
)
def briefing(db: Db):
    rows = visitor_repository.list_monthly(db)
    try:
        fc = forecast_service.visitors_forecast(rows)
    except forecast_service.NotEnoughData as e:
        # 자료 부족은 422. 503 은 DB 꺼짐에만 — 화면 api.js 가 503 이면 30초 동안 모든 메뉴를 예시값으로 바꿈 (12-23)
        raise HTTPException(status_code=422, detail=str(e)) from e
    out = briefing_service.build(rows, weather_repository.list_monthly(db), fc)
    years = briefing_service.recent_years(rows)
    targets = fc["target_months"]
    out["foreign"] = briefing_extra.foreign(fc, years, lambda yms: briefing_repository.country_totals(db, yms))
    out["weekdays"] = briefing_extra.weekdays(targets, years, lambda yms: briefing_repository.weekday_avg(db, yms))
    out["night"] = briefing_extra.night(targets, years, briefing_repository.night_visitors(db), briefing_repository.night_spending_ratio(db),
                                        briefing_repository.latest_night_regions(db), briefing_repository.latest_night_pois(db))
    same = [ym for t in targets for ym in briefing_extra.same_months(t, years)]   # 최근 3년 같은 달에 관광객이 많이 찾은 곳
    out["crowd"] = briefing_extra.crowd(tour_client.concentration(), briefing_repository.popular_spot_names(db, same), targets)
    return out


@router.get(
    "/months",
    response_model=BriefingMonths,
    summary="기관 브리핑 ② 선택한 달 살펴보기: 1~12월 누가 오나 · 뜨는 관광지 · 날씨 달력",
    description=(
        "브리핑 ①에서 달을 고르면 오른쪽에 보여 줄 달별 자세한 자료 (한 번에 12달). "
        "`who`: 최근 3년 같은 달 내국인 목적 · 형태, 연령대, 거주 시도 비중과 1년 비중과의 차이(%p), 외국인 국적 비중. "
        "`spots`: 관광객(외지인) 내비 검색 상위 10곳과 1년 평균 대비 그 달에 더 찾는 정도. "
        "`weather`: 최근 10년 상순 · 중순 · 하순별 비 · 강풍 · 폭염 날 비율과 평균기온, `weather_best` = 행사 날짜 후보."
    ),
)
def briefing_months(db: Db):
    years = briefing_service.recent_years(visitor_repository.list_monthly(db))
    if not years:
        raise HTTPException(status_code=422, detail="입도객 자료가 12달 다 있는 해가 없습니다.")   # 자료 부족 = 422 (503 은 DB 꺼짐)
    months = [f"{y}-{m:02d}" for y in years for m in range(1, 13)]
    wy = (years[-1] - 9, years[-1])   # 날씨 평년 = 최근 10년 (forecast_weather 와 같은 길이)
    r = briefing_repository
    return briefing_extra.month_details(
        years, wy, r.purpose_by_month(db, months), r.travel_type_by_month(db, months), r.age_by_month(db, months),
        r.origin_by_month(db, months), r.country_by_month(db, months),
        r.popular_by_month(db, months), r.weather_tendays(db, *wy))
