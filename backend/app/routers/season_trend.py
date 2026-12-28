"""계절별 관광 추이 API (담당: 최글라라 · 대시보드 '언제 왐서' · '어디 감나'). 명세: docs/04_API_명세.md

공통 규칙 (2026-12-21 개정: 자료 2020-01 ~ 2026-10 · 월별 자료만 · 요청한 기간만 응답)
- start·end(YYYY-MM, 아무 달이나) = 분석 기간. 비우면 기본 2023-03 ~ 2026-02(최근 3년). 자료 범위 밖은 422 (자료 없음).
- 응답과 계산에는 그 기간 안의 달만 씀. 비교도 기간 안에서만 (기간 첫해 → 마지막 해, 전년 대비). 2019 비교는 없음.
- 계절 = 3~5 / 6~8 / 9~11 / 12~2, 겨울은 12월이 속한 해(계절연도 season_year, 2024.12~2025.02 = 2024 겨울).
- season 파라미터: 전체 | 봄 | 여름 | 가을 | 겨울 (전체면 4계절 모두). 코로나 = 2020-01 ~ 2023-12.

층 구조 (2026-12-22 전환, 가이드: docs/09_백엔드_층구조_ORM.md)
  라우터(여기)  : URL · 요청 값 · 404/422 만
  서비스        : season_when(언제) · season_where(검색) · season_place(동선·소비) · season_weather(날씨) · season_insight(AI 근거) · season_part('그래서' AI 인사이트) · season_period(기간)
                  spot(관광지·지역 창) · correlation(날씨 상관)
  리포지토리    : repositories/season_trend_repository.py (ORM select)
  스키마        : schemas/season_trend.py
"""
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.data_range import DATA_END, check_month_range
from app.database import get_db
from app.repositories import season_trend_repository as repo, spot_repository
from app.schemas.correlation import CorrelationResponse
from app.schemas.insight import Insight
from app.schemas.season_trend import RegionResponse, SeasonRow, WhenResponse
from app.schemas.spot import SpotResponse
from app.services import correlation_service, spot_service
from app.services import season_insight_service as insight_svc, season_place_service as place_svc, season_weather_service as weather_svc
from app.services import season_part_service as part_svc, season_view_service as view_svc, season_when_service as when_svc, season_where_service as where_svc
from app.services.season_calc import season_of
from app.services.season_period import DEFAULT_P, NoData, Period, months_in, pick, recent_label

router = APIRouter(prefix="/api/season", tags=["계절별 관광 추이"])
Db = Annotated[Session, Depends(get_db)]

# ── 요청 값 ──
SeasonParam = Annotated[Literal["전체", "봄", "여름", "가을", "겨울"], Query(description="전체 | 봄 | 여름 | 가을 | 겨울")]
YM_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
StartParam = Annotated[str | None, Query(pattern=YM_PATTERN, description="분석 기간 시작 연월 (2020-01 ~ 2026-10, 아무 달이나). 비우면 최근 3년(2023-03)", examples=["2023-03"])]
EndParam = Annotated[str | None, Query(pattern=YM_PATTERN, description="분석 기간 끝 연월 (2020-01 ~ 2026-10, 아무 달이나). 비우면 최근 3년(2026-02)", examples=["2026-02"])]
VisitorParam = Annotated[Literal["전체", "내국인", "외국인"], Query(description="전체 | 내국인 | 외국인")]
AgeParam = Annotated[Literal["전체", "20대", "30대", "40대", "50대", "60대이상"], Query(description="인기관광지 검색 연령대")]
ConsumerParam = Annotated[Literal["내국인 관광객", "도민"], Query(description="내국인 관광객 | 도민")]
SeasonAnyParam = Annotated[str, Query(description="봄 | 여름 | 가을 | 겨울 | 전체 (spring·summer·autumn·winter 도 됨)")]
QuestionParam = Annotated[str | None, Query(max_length=200, description="담당자 질문 (선택, 200자 이내). 비우면 기본 해설")]
PreviewParam = Annotated[bool, Query(description="true 면 AI를 부르지 않고 근거 숫자(facts)와 프롬프트만")]


def period(start: str | None, end: str | None) -> Period:
    """분석 기간 (시작 연월, 끝 연월). 비우면 최근 3년. 자료 범위 밖이면 422."""
    if start is None and end is None:
        return DEFAULT_P
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="start 와 end 를 함께 주세요.")
    check_month_range(start, end)
    return (start, end)


def read_search(db: Session, p: Period, age_group: str | None = None) -> where_svc.Search:
    """검색 자료. 지역 비중처럼 연령 '전체'만 쓰는 곳은 age_group='전체' (읽는 행이 6분의 1)"""
    return where_svc.group_search(repo.search_rows(db, p, age_group), repo.spot_regions(db), p)


@router.get("/summary", response_model=list[SeasonRow], summary="계절연도 × 계절 요약 (기간 안의 달만: 1일 평균·외국인 비중·1년 중 비중·전년 대비)")
def summary(db: Db, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    return [r for r in when_svc.season_summary(repo.visitors_monthly(db, p)) if r["season"] in pick(season)]


@router.get(
    "/when",
    response_model=WhenResponse,
    summary="'언제 오나' 화면 데이터",
    description="기간(start~end, 기본 최근 3년) 안의 월별 입도객, 계절 요약, 계절 평균 날씨. 응답에는 기간 안의 달만 들어감 (2026-12-21). "
                "monthly 에 그달 날씨(관측소 4곳 평균: temp 평균기온 ℃ · rain 강수량 mm · rain_days 비 온 날)도 같이 (2026-12-22, 입도객 × 날씨 그래프).",
)
def when(db: Db, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    return when_svc.when(repo.visitors_monthly(db, p), repo.weather_monthly(db, p), season, p)


@router.get(
    "/where",
    summary="'어디 가나' 화면 데이터",
    description="인기관광지 검색(연령 전체·연령대별 Top 30) 기준: 계절 Top 10, 계절 특화도(lift), 연령대별 Top 3, 유형 비중, 순위 변화, 읍면동 비중, 관광지 좌표. 검색 수 기준이며 방문객 수가 아님.",
)
def where(db: Db, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    points = where_svc.map_points(repo.spot_points(db), repo.town_points(db), repo.region_points(db))
    return {"season": season, "period": list(p), "recent": recent_label(p), **where_svc.where_data(read_search(db, p), pick(season)), **points}


@router.get("/region", response_model=RegionResponse, summary="지도에서 고른 읍면동: 그 계절 인기 관광지·유형·날씨")
def region(
    db: Db,
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["애월읍"])],
    season: SeasonParam = "전체",
    start: StartParam = None,
    end: EndParam = None,
):
    p = period(start, end)
    info = repo.region_info(db, region_name)
    if info is None:
        raise HTTPException(status_code=404, detail=f"'{region_name}' 은(는) 제주 읍면동 43곳에 없습니다.")
    months = [m for m in range(1, 13) if season_of(m) in pick(season)]
    monthly = where_svc.region_monthly(repo.region_search_monthly(db, region_name, p), spot_repository.nav_monthly(db, region_name, *p),
                                       repo.region_weather_monthly(db, region_name, p), months)
    not_spots = spot_repository.popular_names_matching(db, spot_service.NOT_SPOT)
    out = where_svc.region(read_search(db, p), region_name, info, season, repo.region_weather_avg(db, region_name, months, p), monthly, not_spots)
    return {**out, **spot_service.region_extra(db, region_name, months, p)}


@router.get("/spot", response_model=SpotResponse, summary="지도에서 누른 관광지: 계절·연령대 순위, 해마다 순위, 동선 중심 순위, 달마다 검색 × 날씨")
def spot(
    db: Db,
    spot_name: Annotated[str, Query(description="관광지 이름 (검색 Top 30 또는 동선 중심 관광지 이름)", examples=["함덕해수욕장"])],
    season: SeasonParam = "전체",
    start: StartParam = None,
    end: EndParam = None,
):
    p = period(start, end)
    out = spot_service.spot_info(db, spot_name, season, p)
    if out is None:
        raise HTTPException(status_code=404, detail=f"'{spot_name}' 관광지를 찾지 못했습니다.")
    return out


@router.get("/correlation", response_model=CorrelationResponse, summary="계절마다 그 계절 달만으로 낸 날씨 × 전체 입도객 상관계수 (여름 폭염·열대야·장마, 겨울 영하인 날 포함)")
def correlation(db: Db, start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    return correlation_service.weather_correlation(db, p)


# ── 화면 칸마다 부르는 API. 비교는 기간 안에서만 (기간 첫해 → 마지막 해) ──
@router.get(
    "/offpeak",
    summary="Q1 비수기가 더 깊어지고 있나 (가장 붐비는 달 ÷ 가장 한산한 달)",
    description="달력 연도별 월 1일 평균 입도객의 최대·최소 달과 배수(peak_low_ratio), 겨울(그해 1·2·12월) 비중. 배수가 커질수록 성수기·비수기 차이가 큼. "
                "2026은 1~10월만이라 is_partial. base = 기간 안 첫 완전한 해, ratio_change = 마지막 완전한 해 - base. 2020~2023은 코로나 구간.",
)
def offpeak(db: Db, visitor_type: VisitorParam = "전체",
            start_year: Annotated[int, Query(ge=2020, le=2026)] = 2020,
            end_year: Annotated[int, Query(ge=2020, le=2026)] = 2026) -> dict[str, Any]:
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    rows = repo.visitors_monthly(db, (f"{start_year}-01", min(f"{end_year}-12", DATA_END)))
    return when_svc.offpeak(rows, visitor_type, start_year, end_year)


@router.get(
    "/region-change",
    summary="Q7 관심이 늘어난·줄어든 지역 (읍면동 검색 비중, 기간 첫해 → 마지막 해)",
    description="인기관광지 검색 수를 읍면동별로 합쳐 제주 전체 중 비중(%)을 내고, 기간 안 첫해와 마지막 해(석 달이 다 있는 계절)를 비교. "
                "span 에 그 연도를 줌. 기간 안에 그런 해가 둘 이상 없으면 404. 상위 3개 지역 비중으로 쏠림 정도도 함께.",
)
def region_change(db: Db, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=31)] = 5,
                  start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    try:
        return where_svc.region_change(read_search(db, period(start, end), "전체"), season, limit)
    except NoData as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.get(
    "/spots",
    summary="Q9 계절마다 뜨는 관광지 (검색 Top + 계절 특화도)",
    description="기간 안 그 계절 검색 Top. lift = 그 계절 검색 비중 ÷ 4계절 합계 비중 (그 연령대 4계절 합계 상위 60곳 기준). "
                "rank_first = 기간 첫해(석 달이 다 있는 계절) 순위, is_new = 그때는 Top limit 밖 (기간 안에 그런 해가 하나뿐이면 둘 다 None).",
)
def spots(db: Db, season: SeasonParam = "전체", age_group: AgeParam = "전체",
          limit: Annotated[int, Query(ge=1, le=30)] = 10, start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    return where_svc.spots(read_search(db, period(start, end)), season, age_group, limit)


@router.get(
    "/center-spots",
    summary="실제로 가는 곳: 중심 관광지(내비게이션 동선) 계절 Top · 첫해 → 마지막 해 순위 변화 (데이터랩, 2020-01~2026-10)",
    description="데이터랩 중심 관광지(제주 전체 월별 상위 100곳, 연결 중심성)를 계절로 묶음. "
                "top = 기간 안 그 계절 달들의 평균 score 상위(같은 장소는 poi_id 로 묶음), "
                "rising·falling = 기간 첫해 → 마지막 해(석 달이 다 있는 계절) 순위 변화(rank_change = 첫해 순위 - 마지막 해 순위, +면 오름), "
                "yearly = 계절연도별 상위 1곳·코로나 구간 is_covid. 기간 안에 그런 해가 하나뿐이면 rising·falling 없음.",
)
def center_spots(db: Db, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=30)] = 5,
                 start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    return place_svc.center_spots(repo.center_rows(db, p), season, limit, p)


@router.get(
    "/card-region",
    summary="실제 소비 지역: 계절별 읍면동 카드 매출 Top · 검색 관심도와 비교 · 첫해 → 마지막 해 (BC카드, 2020~)",
    description="BC카드 읍면동 매출을 계절로 묶음. top = 기간(start~end, 기본 2023~2025) 중 석 달이 다 있는 계절의 1개 평균 매출(억 원)·비중·주 업종, "
                "search_rank·search_share_pct = 같은 계절연도 인기관광지 검색 비중(관심도), gap = 검색 순위 - 카드 순위(+면 관심보다 돈을 더 씀). "
                "rising·falling = 첫해 → 마지막 해 매출 변화율, industries = 업종 비중, yearly = 계절연도별 합계(코로나 is_covid).",
)
def card_region(db: Db, season: SeasonParam = "전체", consumer_type: ConsumerParam = "내국인 관광객",
                limit: Annotated[int, Query(ge=1, le=43)] = 5, start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    return place_svc.card_region(repo.card_rows(db, consumer_type, p, months_in(season, p)), read_search(db, p, "전체"), season, consumer_type, limit)


@router.get(
    "/weather-impact",
    summary="Q11 날씨가 나쁜 달에 관광객이 얼마나 빠지나 (월 단위)",
    description="기간 안 각 달의 1일 평균 입도객을 '같은 달(다른 해) 평균'(기대값)과 비교. 날씨도 같은 달 평균과 비교해 비 많은 달·강풍 달 등을 고름. "
                "월별 자료만 씀(일별 자료를 쓰지 않음, 2026-12-21). 코로나 구간(2020-01 ~ 2023-12)은 빼고, 같은 달이 기간 안에 두 해 이상 있어야 계산.",
)
def weather_impact(db: Db, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체",
                   start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    return weather_svc.weather_impact(repo.visitors_monthly(db, p), repo.weather_monthly(db, p), season, visitor_type, p)


@router.get(
    "/weather-kind",
    summary="Q12 날씨에 따라 찾는 관광지 유형이 바뀌나",
    description="월별 날씨(제주 관측소 4곳 평균)와 관광지 유형별 검색 비중. 고른 기간(start·end) 안의 달 중 코로나(2020-01 ~ 2023-12)를 뺀 달만 씀. 1~12월이 한 번씩은 있어야 계산해서, 없으면 404 '자료 없음'. r_season = 12개월 평균끼리 상관(계절 패턴), r_dev = 같은 달 평균 대비 편차끼리 상관(계절 효과를 뺀 값). per_step_pp = 날씨가 한 단계(step) 오를 때 비중이 몇 %p 달라지는지 (12개월 평균 기준 직선 기울기).",
)
def weather_kind(db: Db,
                 weather: Annotated[Literal["avg_temp_c", "rain_mm", "max_gust_ms"], Query(description="날씨 지표")] = "avg_temp_c",
                 age_group: AgeParam = "전체", start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    try:
        return weather_svc.weather_kind(repo.search_rows(db, p, age_group), repo.weather_monthly(db, p), weather, age_group, p)
    except NoData as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


# ── AI 해설 · 질문 ──
def season_insight(db: Session, tab: str, season: str, question: str | None, start: str | None, end: str | None, preview: bool, topic: str | None = None,
                   again: bool = False) -> dict:
    s = insight_svc.season_name(season)
    if s is None:
        raise HTTPException(422, "season 은 봄·여름·가을·겨울·전체 (또는 spring·summer·autumn·winter) 중 하나로 주세요.")
    p = period(start, end)
    if tab == "when":
        rows = repo.visitors_monthly(db, p)
        if s == "전체":
            pairs, data = insight_svc.when_all_facts(p, rows)
        else:
            wc = correlation_service.weather_correlation(db, p)
            pairs, data = insight_svc.when_facts(s, p, rows, repo.weather_monthly(db, p), wc["factors"])
            pairs = [(t, "wxcorr") for t in part_svc.question_facts(s, wc, question)] + pairs   # 질문에 날씨 이름이 있을 때만
    else:
        search = repo.search_rows(db, p)
        sr = where_svc.group_search(search, repo.spot_regions(db), p)
        pairs, data = (insight_svc.where_all_facts(sr) if s == "전체" else
                       insight_svc.where_facts(s, sr, search, repo.center_rows(db, p), repo.card_rows(db, "내국인 관광객", p), repo.weather_monthly(db, p)))
    topic = None if (question or "").strip() else topic   # 질문이 있으면 모든 근거로 답함
    if topic and (s == "전체" or topic not in view_svc.TOPICS[tab]):
        raise HTTPException(422, f"topic 은 계절을 하나 고르고 {'·'.join(view_svc.TOPICS[tab])} 중 하나로 주세요.")
    pairs = insight_svc.pick_topic(tab, topic, pairs)
    if not pairs:
        raise HTTPException(404, "고른 기간에 이 주제의 자료가 없습니다. 기간을 넓혀 보세요.")
    return insight_svc.insight(tab, s, question, p, pairs, data, preview, before_ai=db.close, topic=topic, again=again)   # AI를 기다리는 동안 DB 연결을 잡고 있지 않게


INSIGHT_DESC = ("화면과 같은 집계값만 숫자 요약(facts)으로 만들어 교육용 AI 서버에 보냅니다(원본 행 X). question 을 주면 그 질문에 답하게 합니다. "
                "응답 = { result: { summary, risks, actions, parsed, truncated }, is_mock, facts, prompt, data }. preview=true 면 AI 없이 facts·prompt 만. data.view = AI 없이 바로 보여 줄 핵심 한 줄(headlines)과 주제별 막대(topics), 한 계절을 골랐을 때만.")


@router.get("/insight", response_model=Insight, summary="계절 AI 인사이트 · 질문 (언제 왐서·어디 감나, tab 으로 고름)", description=INSIGHT_DESC)
def insight(db: Db, tab: Annotated[Literal["when", "where"], Query(description="when = 언제 왐서, where = 어디 감나")] = "when",
            season: SeasonAnyParam = "전체", question: QuestionParam = None,
            topic: Annotated[Literal["change", "offpeak", "weather", "region", "spot", "flow", "wkind"] | None,
                             Query(description="AI 창의 주제 탭: 언제 왐서 change·offpeak·weather / 어디 감나 region·spot·flow·wkind. 비우면 모든 주제")] = None,
            again: Annotated[int | None, Query(description="화면의 '다시 받기': 누른 시각(숫자)을 주면 기억한 답 대신 AI에게 새로 물음. 비우면 같은 질문은 기억한 답")] = None,
            start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    return season_insight(db, tab, season, question, start, end, preview, topic, again is not None)


@router.get("/insight/when", response_model=Insight, summary="'언제 왐서' 질문 API (question · season)", description=INSIGHT_DESC)
def insight_when(db: Db, season: SeasonAnyParam = "전체", question: QuestionParam = None,
                 start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    return season_insight(db, "when", season, question, start, end, preview)


@router.get("/insight/where", response_model=Insight, summary="'어디 감나' 질문 API (question · season)", description=INSIGHT_DESC)
def insight_where(db: Db, season: SeasonAnyParam = "전체", question: QuestionParam = None,
                  start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    return season_insight(db, "where", season, question, start, end, preview)


def part_facts(db: Session, part: str, s: str, compare: bool, kind: str | None, p: Period) -> tuple[list[str], int, str | None]:
    """그 칸에 필요한 자료만 읽어 (근거 문장, 관계를 읽는 데 쓴 달 수, AI 없이 숫자로 만든 해석)으로"""
    if part == "wkind":
        search, wx = repo.search_rows(db, p, "전체"), repo.weather_monthly(db, p)
        facts, rels = part_svc.wkind_facts(kind, search, wx, p)
        months = part_svc.n_kind_months(search, wx) if rels else 0   # 1~12월이 다 없으면 관계를 계산할 수 없음 → 0달로 두어 AI에게 묻지 않음
        return facts, months, part_svc.plain(part, s, compare, {}, rels)
    wc = correlation_service.weather_correlation(db, p)
    months = part_svc.n_months(part, s, compare, wc)
    if part in part_svc.WHEN_PARTS:
        facts = {"mon": part_svc.mon_facts, "wx": part_svc.wx_facts, "plan": part_svc.plan_facts}[part](s, wc, compare)
        rels = part_svc.relations([("입도객", dict(zip(wc["months"], wc["visitors"])))], wc, part_svc.ALL if compare else s)
        return facts, months, part_svc.plain(part, s, compare, wc, rels)
    facts, items = where_part_facts(db, part, s, compare, p, wc)
    return facts, months, part_svc.plain(part, s, compare, wc, part_svc.relations(items, wc, s, part_svc.TOPIC_WX))


def where_part_facts(db: Session, part: str, s: str, compare: bool, p: Period, wc: dict) -> tuple[list[str], part_svc.Items]:
    """어디 감나 칸: (근거 문장, 날씨와 짝지어 볼 월별 값)"""
    search = repo.search_rows(db, p)
    sr = where_svc.group_search(search, repo.spot_regions(db), p)
    if part == "spots":
        return part_svc.spots_facts(s, sr, search, repo.center_rows(db, p), wc)
    if part == "age":
        return part_svc.age_facts(s, sr, search, wc)
    if part == "card":
        return part_svc.card_facts(s, sr, repo.card_rows(db, "내국인 관광객", p), wc)
    return part_svc.kind_facts(s, sr, search, wc, compare)


@router.get("/insight/part", response_model=Insight, summary="화면 한 칸('그래서' 자리)의 날씨 × 관광 AI 인사이트",
            description="part = 언제 왐서 mon·wx·plan / 어디 감나 spots·age·card·kind·wkind. 고른 기간·계절·종합 비교(compare)·유형(kind, wkind 만) 조건에서 그 칸의 집계값만 보냅니다. "
                        "관계를 읽을 달이 6달보다 적으면(data.months < data.min_months) AI를 부르지 않고 result = null. data.plain = AI 없이 숫자로 만든 해석(AI가 늦거나 안 될 때 화면이 대신 보여 줌). " + INSIGHT_DESC)
def insight_part(db: Db, part: Annotated[Literal["mon", "wx", "plan", "spots", "age", "card", "kind", "wkind"], Query(description="화면 칸")],
                 season: Annotated[Literal["봄", "여름", "가을", "겨울"], Query(description="봄 | 여름 | 가을 | 겨울")],
                 compare: Annotated[bool, Query(description="종합 비교 스위치가 켜졌는지 (mon·wx·plan·kind)")] = False,
                 kind: Annotated[Literal["해변·바다", "오름·산", "숲·정원·자연", "테마·실내"] | None, Query(description="고른 관광지 유형 (wkind)")] = None,
                 tone: Annotated[Literal["easy", "todo", "numbers"] | None, Query(description="다시 묻기 조건: easy 더 쉽게 · todo 할 일 위주 · numbers 근거 숫자만")] = None,
                 start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    p = period(start, end)
    facts, months, text = part_facts(db, part, season, compare, kind, p)
    return part_svc.insight(part, season, compare, kind, p, facts, months, text, preview, before_ai=db.close, tone=tone)
