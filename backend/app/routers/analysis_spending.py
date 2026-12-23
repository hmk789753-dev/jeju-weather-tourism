"""날씨 × 소비 결합 분석 API (담당: 김경철). 명세: docs/04_API_명세.md

/api/analysis/visitors/daily-condition (최글라라)과 같은 방법을 일별 관광 소비에 씁니다.
  그날 소비를 '같은 연월·같은 요일의 다른 날 평균'(기대값)과 비교하고,
  날씨 조건에 해당하는 날과 아닌 날의 차이를 업종별로 냅니다.
  입도객 API와 달리 날마다 비율을 평균하지 않고 '실제 합 ÷ 기대값 합 - 1'로 계산합니다.
  금액이 작은 업종은 기대값이 0에 가까운 날 하나에 비율이 수백 %씩 튀기 때문입니다.

층: URL·검사는 여기, 읽기는 repositories/analysis_spending_repository.py, 계산은 services/analysis_spending_service.py (2026-12-23 ORM 전환).
데이터: datalab_tour_spending_industry_daily (한국관광 데이터랩, 2018-01-01 ~ 2026-10-31, 내국인·외국인)
  원본에 없어 0원으로 채운 행(is_filled)은 뺍니다.
"""
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import analysis_spending_repository as repo
from app.schemas.analysis_spending import RainProfile, SpendingConditionEffect
from app.services import analysis_spending_service as svc

router = APIRouter(prefix="/api/analysis", tags=["분석 (날씨 × 관광)"])

Db = Annotated[Session, Depends(get_db)]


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
    db: Db,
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
    rows = repo.condition_sums(db, condition, visitor_type, industry_large, start_date, end_date, station_id)
    if not rows:
        raise HTTPException(status_code=404, detail="해당 기간·조건의 데이터가 없습니다.")
    total, industries = svc.condition_effect(rows)
    if industry_large and not industries:
        raise HTTPException(status_code=404, detail=f"업종 대분류 '{industry_large}' 데이터가 없습니다.")
    return {
        "condition": condition, "description": svc.CONDITION_LABEL[condition], "visitor_type": visitor_type, "station_id": station_id,
        "start_date": start_date, "end_date": end_date, "total": total, "industries": industries,
    }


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
    db: Db,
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
    groups = {key: mids for key, (_, mids) in svc.INDUSTRY_GROUPS.items()}
    rows = repo.rain_level_sums(db, by, visitor_type, groups, start_date, end_date, station_id)
    if not rows:
        raise HTTPException(status_code=404, detail="해당 기간·관측소의 데이터가 없습니다.")
    return {
        "by": by, "visitor_type": visitor_type, "station_id": station_id,
        "start_date": start_date, "end_date": end_date,
        "groups": {name: mids for name, mids in svc.INDUSTRY_GROUPS.values()},
        "levels": svc.rain_levels(by, rows),
    }
