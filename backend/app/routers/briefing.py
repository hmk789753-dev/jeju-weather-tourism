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
from app.schemas.briefing import Briefing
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
        raise HTTPException(status_code=503, detail=str(e)) from e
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
