"""계절별 관광 추이 API (담당: 최글라라 · 대시보드 '언제 오나' · '어디 가나'). 명세: docs/04_API_명세.md

공통 규칙 (2026-12-21 개정: 자료 2020-01 ~ 2026-10 · 월별 자료만 · 요청한 기간만 응답)
- 쓰는 자료는 2020-01 ~ 2026-10 의 **월별 자료만** (일별 입도객·일별 날씨는 쓰지 않음: 월 자료를 날로 쪼개면 부정확).
- start·end(YYYY-MM, 아무 달이나) = 분석 기간. 비우면 기본 2023-03 ~ 2026-02(최근 3년).
  2020-01 ~ 2026-10 밖은 422 (자료 없음). **응답에는 그 기간 안의 달만** 들어감 (화면에서 거르지 않게).
- 비교는 기간 안에서만 (기간 첫해 → 마지막 해, 전년 대비). 코로나 전(2019) 비교는 없음.
- 계절 = 3~5 / 6~8 / 9~11 / 12~2, 겨울은 12월이 속한 해(계절연도 season_year, 2024.12~2025.02 = 2024 겨울). 계절 비교는 1일 평균(per_day).
- season 파라미터: 전체 | 봄 | 여름 | 가을 | 겨울 (전체면 4계절 모두). 코로나 = 2020-01 ~ 2023-12 (2026-12-21 팀 결정, 표시·계산 제외 모두 같은 기준)

흐름: 팀 DB 조회 → 계절 집계 → JSON. /insight 는 집계값만 프롬프트에 넣어 교육용 AI 서버를 부름.
"""
import re
import statistics as st
from collections import defaultdict
from typing import Annotated, Any, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.database import db_unavailable, get_db
from app.db import get_conn
from app.repositories import spot_repository
from app.schemas.spot import SpotResponse
from app.services import spot_service
from app import ai_client
from app.routers.insights import Insight, answer

router = APIRouter(prefix="/api/season", tags=["계절별 관광 추이"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
Db = Annotated[Session, Depends(get_db)]   # ORM 세션 (새 코드부터, docs/09)
SeasonParam = Annotated[Literal["전체", "봄", "여름", "가을", "겨울"], Query(description="전체 | 봄 | 여름 | 가을 | 겨울")]

SEASONS = ["봄", "여름", "가을", "겨울"]
START, END = "2020-01", "2026-10"          # 쓰는 자료 범위 (2026-12-21: 2020-01 ~ 2026-10 월별만)
DEFAULT_P = ("2023-03", "2026-02")          # 기간을 안 주면 최근 3년
AGES = ["20대", "30대", "40대", "50대", "60대이상"]
KINDS = ["해변·바다", "오름·산", "숲·정원·자연", "테마·실내", "골프", "기타"]
# 관광지 유형: 원본에 없어서 이름으로 나눔 (위에서부터 먼저 맞는 것, 임시 분류)
KIND_RULES = [
    ("골프", r"GC|CC|골프|컨트리클럽|아난티클럽|라온프라이빗"),
    ("기타", r"항$|항제|부두|운진항|모슬포항|오조포구|노형수퍼마켙|시네마|CGV|경기장|렛츠런파크"),
    ("해변·바다", r"해수욕장|해변|해안|포구|비치|논짓물|방파제|섭지|해안길|우뭇개|황우지|서핑"),
    ("오름·산", r"오름|일출봉|산굼부리|송악산$|산방산$|서우봉|도두봉|송악산둘레길"),
    ("테마·실내", r"뮤지엄|박물관|미술관|아쿠아|월드|랜드|파크|테마|벙커|서커스|키즈|카트|레일바이크|체험|갤러리|지브리|하리보|빌리지|브릭|루나폴|미로|메이즈|사격|런닝맨|센터|클랭블루|온천|리솜|해피|동물원|신화|프렌즈"),
    ("숲·정원·자연", r"숲|림$|휴양림|수목원|식물원|공원|폭포|계곡|굴$|힐|동백|수국|목장|농장|밭$|허브|벚꽃|상효원|노리매|휴애리|엉덩물|생태|돌문화|비자림|캠퍼스"),
]


def season_of(m: int) -> str:
    return "봄" if 3 <= m <= 5 else "여름" if 6 <= m <= 8 else "가을" if 9 <= m <= 11 else "겨울"


def season_year(y: int, m: int) -> int:
    """계절연도: 1·2월은 앞 해 겨울에 붙임 (12월이 속한 해, 기상청 방식)."""
    return y - 1 if m <= 2 else y


def season_months(sy: int, s: str) -> list[str]:
    start = {"봄": 3, "여름": 6, "가을": 9, "겨울": 12}[s]
    return [f"{sy + (start + i - 1) // 12}-{(start + i - 1) % 12 + 1:02d}" for i in range(3)]


def period_of(sy: int, s: str) -> str:
    """계절 하나가 코로나 · 코로나 후 중 어디인지 (코로나 달이 하나라도 있으면 코로나). 자료가 2020-01 부터라 '코로나 전'은 없음."""
    return "코로나" if any(is_covid(m) for m in season_months(sy, s)) else "코로나 후"


def is_covid(ym: str) -> bool:
    """코로나 = 2020-01 ~ 2023-12 (2026-12-21 팀 결정). 화면 표시(is_covid)와 계산에서 빼는 달 모두 이 기준."""
    return "2020-01" <= ym <= "2023-12"


covid_excluded = is_covid   # 같은 달 평균 비교·날씨 패턴 계산에서 빼는 달 (= 코로나)


def kind_of(name: str) -> str:
    return next((k for k, p in KIND_RULES if re.search(p, name)), "기타")


def pct(a: float | None, b: float | None) -> float | None:
    return round(100 * (a / b - 1), 1) if a is not None and b else None


def pick(season: str) -> list[str]:
    return SEASONS if season == "전체" else [season]


# ---------------------------------------------------------------------------
# 분석 기간 (대시보드 기간 달력). None = 기본 '최근 3년'
# ---------------------------------------------------------------------------
YM_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
StartParam = Annotated[str | None, Query(pattern=YM_PATTERN, description="분석 기간 시작 연월 (2020-01 ~ 2026-10, 아무 달이나). 비우면 최근 3년(2023-03)", examples=["2023-03"])]
EndParam = Annotated[str | None, Query(pattern=YM_PATTERN, description="분석 기간 끝 연월 (2020-01 ~ 2026-10, 아무 달이나). 비우면 최근 3년(2026-02)", examples=["2026-02"])]
Period = tuple[str, str]


def period(start: str | None, end: str | None) -> Period:
    """분석 기간 (시작 연월, 끝 연월). 비우면 최근 3년. 자료 범위(2020-01 ~ 2026-10) 밖이면 422 '자료 없음'."""
    if start is None and end is None:
        return DEFAULT_P
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="start 와 end 를 함께 주세요.")
    if start > end:
        raise HTTPException(status_code=422, detail="start 가 end 보다 늦습니다.")
    if start < START or end > END:
        raise HTTPException(status_code=422, detail=f"자료 없음: 기간은 {START} ~ {END} 안에서 골라 주세요.")
    return (start, end)


def in_p(ym: str, p: Period) -> bool:
    """달(연월) 하나가 기간 안인지."""
    return p[0] <= ym <= p[1]


def in_period(sy: int, s: str, p: Period) -> bool:
    """계절 하나(석 달) 중 한 달이라도 기간 안에 드는지. 계산은 기간 안의 달만 씀."""
    return any(p[0] <= m <= p[1] for m in season_months(sy, s))


def recent_years(s: str, p: Period) -> list[int]:
    """기간 안에 한 달이라도 든 그 계절의 계절연도."""
    return [sy for sy in range(2019, 2027) if in_period(sy, s, p)]


def recent_label(p: Period) -> list[int]:
    """응답의 recent: [시작 계절연도, 끝 계절연도]"""
    return [season_year(int(x[:4]), int(x[5:])) for x in p]


# ---------------------------------------------------------------------------
# 집계 (언제 오나)
# ---------------------------------------------------------------------------
def monthly_rows(conn, p: Period) -> list[dict]:
    """월별 입도객 — 기간 안의 달만 DB에서 읽음."""
    return conn.execute(
        """SELECT year_month, domestic_visitors, foreign_visitors, days_in_month FROM visitor_island_monthly
           WHERE year_month BETWEEN %(s)s AND %(e)s ORDER BY 1""",
        {"s": p[0], "e": p[1]},
    ).fetchall()


def _season_agg(rows: list[dict]) -> dict[tuple, dict]:
    agg: dict[tuple, dict] = {}
    for r in rows:
        y, m = int(r["year_month"][:4]), int(r["year_month"][5:])
        k = (season_year(y, m), season_of(m))
        o = agg.setdefault(k, {"v": 0, "f": 0, "d": 0, "n": 0})
        o["v"] += r["domestic_visitors"] + r["foreign_visitors"]; o["f"] += r["foreign_visitors"]; o["d"] += r["days_in_month"]; o["n"] += 1
    return agg


def season_summary(rows: list[dict]) -> list[dict]:
    """계절연도 × 계절 요약 (팀 공통 필드 이름). rows 는 기간 안의 달만 (is_partial = 기간 안에 석 달이 다 없음)."""
    agg = _season_agg(rows)
    full_years = {sy for sy in {k[0] for k in agg} if all(agg.get((sy, s), {}).get("n") == 3 for s in SEASONS)}
    out = []
    for (sy, s), o in sorted(agg.items(), key=lambda x: (x[0][0], SEASONS.index(x[0][1]))):
        per_day = o["v"] / o["d"]
        prev = agg.get((sy - 1, s))
        year_total = sum(agg[(sy, x)]["v"] for x in SEASONS) if sy in full_years else None
        out.append({
            "season_year": sy, "season": s, "per_day": round(per_day),
            "foreign_pct": round(100 * o["f"] / o["v"], 1),
            "share_pct": round(100 * o["v"] / year_total, 1) if year_total else None,
            "vs_prev_pct": pct(per_day, prev["v"] / prev["d"]) if prev and prev["n"] == 3 and o["n"] == 3 else None,
            "is_partial": o["n"] < 3,
            "is_covid": period_of(sy, s) == "코로나",
        })
    return out


def season_weather(conn, p: Period) -> dict[str, dict]:
    """계절 평균 날씨 (관측소 4곳 평균, 기간 안의 달만)."""
    wea: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in conn.execute(
        """SELECT year_month ym, avg(avg_temp_c) t, avg(rain_mm) rn, avg(rain_days) rd FROM weather_station_monthly
           WHERE year_month BETWEEN %(s)s AND %(e)s GROUP BY 1""",
        {"s": p[0], "e": p[1]},
    ):
        m = int(r["ym"][5:])
        for k, v in [("temp", r["t"]), ("rain", r["rn"]), ("rain_days", r["rd"])]:
            wea[season_of(m)][k].append(float(v))
    return {s: {"temp": round(st.mean(d["temp"]), 1), "rain": round(st.mean(d["rain"])), "rain_days": round(st.mean(d["rain_days"]), 1)} for s, d in wea.items()}


# ---------------------------------------------------------------------------
# 집계 (어디 가나)
# ---------------------------------------------------------------------------
def spot_agg(conn, p: Period):
    """인기관광지 검색 (계절연도, 계절, 연령) → 관광지 → 검색 수. 기간 안의 달만 읽음. region_of 는 관광지 목록(popular_spot)에서."""
    rows = conn.execute(
        """SELECT p.year_month ym, d.year y, d.month m, p.age_group age, p.spot_name name, p.search_count n
           FROM popular_spot_monthly p JOIN dim_month d USING (year_month)
           WHERE p.year_month BETWEEN %(start)s AND %(end)s""",
        {"start": p[0], "end": p[1]},
    ).fetchall()
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    months: dict[tuple, set] = defaultdict(set)
    region_of: dict[str, str] = defaultdict(lambda: "-")
    region_of.update({r["n"]: r["rg"] or "-" for r in conn.execute("SELECT spot_name n, region_name rg FROM popular_spot")})
    for r in rows:
        sy, s = season_year(r["y"], r["m"]), season_of(r["m"])
        agg[(sy, s, r["age"])][r["name"]] += r["n"]
        months[(sy, s)].add(r["ym"])
    return agg, months, region_of


def recent_sum(agg, s: str, age: str, p: Period) -> dict[str, float]:
    t: dict[str, float] = defaultdict(float)
    for sy in recent_years(s, p):
        for n, v in agg[(sy, s, age)].items():
            t[n] += v
    return t


def span_years(months: dict, s: str, p: Period) -> list[int]:
    """기간 안에서 석 달이 다 있는 그 계절의 계절연도 (어디 가나 '기간 첫해 → 마지막 해' 비교용, 2026-12-17 최글라라).
    months 는 기간으로 거른 자료의 (계절연도, 계절) → 달 집합."""
    return [sy for sy in recent_years(s, p) if len(months.get((sy, s), ())) == 3]


def use_years(months: dict, s: str, p: Period) -> list[int]:
    """평균·Top 에 쓸 계절연도: 석 달이 다 있는 해, 없으면(짧은 기간) 기간 안에 자료가 있는 해 (2026-12-21)."""
    return span_years(months, s, p) or [sy for sy in recent_years(s, p) if months.get((sy, s))]


def where_data(conn, seasons: list[str], p: Period) -> dict[str, Any]:
    agg, months, region_of = spot_agg(conn, p)
    kinds = defaultdict(lambda: "기타", {n: kind_of(n) for d in agg.values() for n in d})
    W: dict[str, Any] = {"kinds": KINDS}
    W["top"] = {s: [{"name": n, "n": round(v), "region": region_of[n], "kind": kinds[n]}
                    for n, v in sorted(recent_sum(agg, s, "전체", p).items(), key=lambda x: -x[1])[:10]] for s in seasons}
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in recent_sum(agg, s, "전체", p).items():
            allt[n] += v
    top60 = [n for n, _ in sorted(allt.items(), key=lambda x: -x[1])[:60]]
    tot_all = sum(allt[n] for n in top60)
    W["lift"] = {}
    for s in seasons:
        rs = recent_sum(agg, s, "전체", p); ts = sum(rs.get(n, 0) for n in top60)
        lst = [{"name": n, "lift": round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2), "region": region_of[n], "kind": kinds[n]} for n in top60 if rs.get(n, 0) > 0]
        W["lift"][s] = sorted(lst, key=lambda x: -x["lift"])[:6]
    W["by_age"] = {s: {a: [n for n, _ in sorted(recent_sum(agg, s, a, p).items(), key=lambda x: -x[1])[:3]] for a in AGES} for s in seasons}
    W["kind_share"] = []
    for (sy, s, age), d in agg.items():
        if age != "전체" or s not in seasons:
            continue
        tot = sum(d.values()); sh: dict[str, float] = defaultdict(float)
        for n, v in d.items():
            sh[kinds[n]] += v
        W["kind_share"].append({"sy": sy, "season": s, "months": len(months[(sy, s)]), **{k: round(100 * sh[k] / tot, 1) for k in KINDS}})
    W["rank_hist"] = {}
    for s in seasons:
        hist = {}
        for sy in recent_years(s, p):
            d = agg.get((sy, s, "전체"))
            if not d or len(months[(sy, s)]) < 3:
                continue
            order = [n for n, _ in sorted(d.items(), key=lambda x: -x[1])]
            hist[sy] = {n: i + 1 for i, n in enumerate(order)}
        W["rank_hist"][s] = {x["name"]: {str(sy): h.get(x["name"]) for sy, h in hist.items()} for x in W["top"][s]}

    def region_share(s, years):
        t: dict[str, float] = defaultdict(float)
        for sy in years:
            for n, v in agg[(sy, s, "전체")].items():
                t[region_of[n]] += v
        tot = sum(t.values())
        return {k: round(100 * v / tot, 1) for k, v in t.items()} if tot else {}

    W["region"] = {s: {"recent": region_share(s, recent_years(s, p))} for s in seasons}
    # '기간 첫해 → 마지막 해' 비교 (span = 기간 안에 석 달이 다 있는 계절연도)
    W["span"] = {s: span_years(months, s, p) for s in SEASONS}
    for s in seasons:
        ys = W["span"][s]
        if ys:
            W["region"][s]["first"], W["region"][s]["last"] = region_share(s, ys[:1]), region_share(s, ys[-1:])
    W["rank_first"] = {s: {x["name"]: hist_rank for x in W["top"][s]
                           if (hist_rank := (W["rank_hist"][s].get(x["name"]) or {}).get(str(W["span"][s][0])))}
                       for s in seasons if W["span"][s]}
    W["spot_xy"] = {r["spot_name"]: [round(float(r["lat"]), 5), round(float(r["lon"]), 5)]
                    for r in conn.execute("SELECT spot_name, lat, lon FROM popular_spot WHERE lat IS NOT NULL")}
    W["towns"] = {}
    for r in conn.execute(
        """SELECT region_name n, avg(lat) la, avg(lon) lo FROM visitjeju_place
           WHERE region_name ~ '(읍|면)$' AND lat IS NOT NULL GROUP BY 1 HAVING count(*) >= 10"""
    ):
        la, lo = float(r["la"]), float(r["lo"])
        W["towns"][r["n"]] = [round(la + (33.37 - la) * 0.12, 4), round(lo + (126.55 - lo) * 0.08, 4)]  # 지도 글자 위치 (중심 쪽으로 조금)
    # 2026-12-21 최글라라: 지도 '소비' 층 — 읍면동 43곳 위치 (비짓제주 장소 좌표 평균)
    W["region_xy"] = {r["n"]: [round(float(r["la"]), 4), round(float(r["lo"]), 4)] for r in conn.execute(
        "SELECT region_name n, avg(lat) la, avg(lon) lo FROM visitjeju_place WHERE region_name IS NOT NULL AND lat IS NOT NULL GROUP BY 1")}
    return W


# ---------------------------------------------------------------------------
# 응답 모델
# ---------------------------------------------------------------------------
class SeasonRow(BaseModel):
    season_year: int
    season: str
    per_day: int
    foreign_pct: float
    share_pct: float | None
    vs_prev_pct: float | None
    is_partial: bool
    is_covid: bool


class WhenResponse(BaseModel):
    season: str
    period: list[str]
    summary: list[SeasonRow]
    monthly: list[dict[str, Any]]
    weather: dict[str, dict[str, float]]
    recent: list[int]


class RegionSpot(BaseModel):
    name: str
    kind: str
    search: int
    rank_in_region: int
    rank_all: int | None = None   # 2026-12-22: 제주 전체 관광지 중 순위 (같은 계절·기간 검색 수)


class RegionResponse(BaseModel):
    region_name: str
    sigungu: str | None
    coastal_type: str | None
    season: str
    search_share_pct: float | None
    search_rank: int | None = None    # 2026-12-22: 읍면동 중 검색 비중 순위 (검색된 읍면동만)
    region_count: int | None = None   # 순위를 매긴 읍면동 수
    spots: list[RegionSpot]
    kind_share: dict[str, float]
    weather: dict[str, float | None]
    monthly: list[dict[str, Any]] = []   # 2026-12-22: 달마다 이 지역 검색 비중 · 내비 도착 · 기온 · 강수량 (관심 × 날씨 그래프)
    # 2026-12-22: 읍면동 43곳 모두 자료가 있게 — 검색 Top 30에 든 관광지가 없는 동네도 비어 보이지 않게
    arrivals: dict[str, Any] | None = None   # 내비 도착 수 {total, rank, count} (읍면동 43곳 중 순위)
    center_spots: list[dict[str, Any]] = []   # 내비 동선 중심 관광지 Top 100에 든 이 동네 관광지 (평균 순위 순)
    center_scope: str | None = None           # 'season' = 고른 계절 달 · 'period' = 그 계절에 없어 기간 전체 달


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
@router.get("/summary", response_model=list[SeasonRow], summary="계절연도 × 계절 요약 (기간 안의 달만: 1일 평균·외국인 비중·1년 중 비중·전년 대비)")
def summary(conn: Conn, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    return [r for r in season_summary(monthly_rows(conn, p)) if season == "전체" or r["season"] == season]


@router.get(
    "/when",
    response_model=WhenResponse,
    summary="'언제 오나' 화면 데이터",
    description="기간(start~end, 기본 최근 3년) 안의 월별 입도객, 계절 요약, 계절 평균 날씨. 응답에는 기간 안의 달만 들어감 (2026-12-21). "
                "monthly 에 그달 날씨(관측소 4곳 평균: temp 평균기온 ℃ · rain 강수량 mm · rain_days 비 온 날)도 같이 (2026-12-22, 입도객 × 날씨 그래프).",
)
def when(conn: Conn, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    rows = monthly_rows(conn, p)
    ss = pick(season)
    wea = season_weather(conn, p)
    mw = {r["ym"]: r for r in conn.execute(
        """SELECT year_month ym, avg(avg_temp_c) t, avg(rain_mm) rn, avg(rain_days) rd FROM weather_station_monthly
           WHERE year_month BETWEEN %(s)s AND %(e)s GROUP BY 1""", {"s": p[0], "e": p[1]})}
    num = lambda v, k=1: round(float(v), k) if v is not None else None  # noqa: E731
    return {
        "season": season,
        "period": list(p),
        "summary": [r for r in season_summary(rows) if r["season"] in ss],
        "monthly": [{"ym": r["year_month"], "dom": r["domestic_visitors"], "fgn": r["foreign_visitors"], "days": r["days_in_month"],
                     "temp": num((mw.get(r["year_month"]) or {}).get("t")), "rain": num((mw.get(r["year_month"]) or {}).get("rn"), 0),
                     "rain_days": num((mw.get(r["year_month"]) or {}).get("rd"))} for r in rows],
        "weather": {s: wea[s] for s in ss if s in wea},
        "recent": recent_label(p),
    }


@router.get(
    "/where",
    summary="'어디 가나' 화면 데이터",
    description="인기관광지 검색(연령 전체·연령대별 Top 30) 기준: 계절 Top 10, 계절 특화도(lift), 연령대별 Top 3, 유형 비중, 순위 변화, 읍면동 비중, 관광지 좌표. 검색 수 기준이며 방문객 수가 아님.",
)
def where(conn: Conn, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    return {"season": season, "period": list(p), "recent": recent_label(p), **where_data(conn, pick(season), p)}


@router.get("/region", response_model=RegionResponse, summary="지도에서 고른 읍면동: 그 계절 인기 관광지·유형·날씨")
def region(
    conn: Conn,
    db: Db,   # 2026-12-22: 새로 붙인 내비 도착·동선 중심 관광지는 ORM 층(spot_service)으로
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["애월읍"])],
    season: SeasonParam = "전체",
    start: StartParam = None,
    end: EndParam = None,
):
    p = period(start, end)
    info = conn.execute(
        "SELECT d.sigungu, m.coastal_type FROM dim_region d LEFT JOIN marine_region_coastal_type m USING (region_name) WHERE d.region_name = %(r)s",
        {"r": region_name},
    ).fetchone()
    if info is None:
        raise HTTPException(status_code=404, detail=f"'{region_name}' 은(는) 제주 읍면동 43곳에 없습니다.")
    agg, _, region_of = spot_agg(conn, p)
    ss = pick(season)

    def total(only_region):
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            for sy in recent_years(s, p):
                for n, v in agg[(sy, s, "전체")].items():
                    if not only_region or region_of[n] == region_name:
                        t[n] += v
        return t

    rec_all, rec_reg = total(False), total(True)
    share = lambda part, whole: round(100 * sum(part.values()) / sum(whole.values()), 1) if sum(whole.values()) else None  # noqa: E731
    # 관광지 순위에서 교통시설(항구·부두·포구)은 뺌 — 관심(검색) 비중 계산에는 그대로 둠 (2026-12-22)
    trans = spot_repository.popular_names_matching(db, spot_service.NOT_SPOT)
    spots = sorted([(n, v) for n, v in rec_reg.items() if n not in trans], key=lambda x: -x[1])
    rank_all = {n: i + 1 for i, (n, _) in enumerate(sorted([(n, v) for n, v in rec_all.items() if n not in trans], key=lambda x: -x[1]))}
    by_reg: dict[str, float] = defaultdict(float)
    for n, v in rec_all.items():
        if region_of[n] != "-":
            by_reg[region_of[n]] += v
    reg_order = [r for r, v in sorted(by_reg.items(), key=lambda x: -x[1]) if v > 0]
    ks: dict[str, float] = defaultdict(float)
    for n, v in spots:
        ks[kind_of(n)] += v
    tot = sum(ks.values())
    months = [m for m in range(1, 13) if season_of(m) in ss]
    w = conn.execute(
        """SELECT avg(avg_temp_c) t, avg(rain_mm) rn FROM weather_region_monthly
           WHERE region_name = %(r)s AND month = ANY(%(ms)s) AND year_month BETWEEN %(s)s AND %(e)s""",
        {"r": region_name, "ms": months, "s": p[0], "e": p[1]},
    ).fetchone()
    return {
        "region_name": region_name, "sigungu": info["sigungu"], "coastal_type": info["coastal_type"], "season": season,
        "search_share_pct": share(rec_reg, rec_all),
        "search_rank": reg_order.index(region_name) + 1 if region_name in reg_order else None, "region_count": len(reg_order),
        "spots": [{"name": n, "kind": kind_of(n), "search": round(v), "rank_in_region": i + 1, "rank_all": rank_all.get(n)} for i, (n, v) in enumerate(spots[:8])],
        "kind_share": {k: round(100 * v / tot, 1) for k, v in ks.items()} if tot else {},
        "weather": {"avg_temp_c": round(float(w["t"]), 1) if w["t"] is not None else None, "rain_mm": round(float(w["rn"])) if w["rn"] is not None else None},
        "monthly": region_monthly(conn, region_name, months, p, nav=spot_repository.nav_monthly(db, region_name, *p)),
        **spot_service.region_extra(db, region_name, months, p),
    }


@router.get("/spot", response_model=SpotResponse, summary="지도에서 누른 관광지: 계절·연령대 순위, 해마다 순위, 동선 중심 순위, 달마다 검색 × 날씨")
def spot(
    db: Db,
    spot_name: Annotated[str, Query(description="관광지 이름 (검색 Top 30 또는 동선 중심 관광지 이름)", examples=["함덕해수욕장"])],
    season: SeasonParam = "전체",
    start: StartParam = None,
    end: EndParam = None,
):
    """층 구조 (2026-12-22): 계산 services/spot_service.py · 조회 repositories/spot_repository.py (ORM)"""
    p = period(start, end)
    try:
        out = spot_service.spot_info(db, spot_name, season, pick(season), p, years_of=lambda s: recent_years(s, p), kind_of=kind_of)
    except OperationalError as e:
        raise db_unavailable(e) from e
    if out is None:
        raise HTTPException(status_code=404, detail=f"'{spot_name}' 관광지를 찾지 못했습니다.")
    return out


def region_monthly(conn, region_name: str, months: list[int], p: Period, nav: dict[str, int] | None = None) -> list[dict]:
    """달마다 이 읍면동 검색 비중(제주 전체 검색 중 몫, 전 연령) + 그달 이 지역 기온·강수량 — 2026-12-22 관심 × 날씨 그래프용"""
    srch = conn.execute(
        """SELECT p.year_month ym, sum(p.search_count) tot,
                  sum(CASE WHEN s.region_name = %(r)s THEN p.search_count ELSE 0 END) reg
           FROM popular_spot_monthly p LEFT JOIN popular_spot s USING (spot_name)
           WHERE p.age_group = '전체' AND p.year_month BETWEEN %(s)s AND %(e)s GROUP BY 1""",
        {"r": region_name, "s": p[0], "e": p[1]},
    ).fetchall()
    wx = {r["ym"]: r for r in conn.execute(
        """SELECT year_month ym, avg(avg_temp_c) t, avg(rain_mm) rn FROM weather_region_monthly
           WHERE region_name = %(r)s AND year_month BETWEEN %(s)s AND %(e)s GROUP BY 1""",
        {"r": region_name, "s": p[0], "e": p[1]})}
    nav = nav or {}   # 달마다 내비 도착 수 (spot_repository.nav_monthly 가 읽어 넘김)
    sh = {r["ym"]: r for r in srch}
    out = []
    for ym in sorted(set(sh) | set(nav)):   # 검색 자료(2023-03~)가 없는 달도 내비 도착은 있게
        if int(ym[5:]) not in months:
            continue
        r, w = sh.get(ym), wx.get(ym) or {}
        out.append({"ym": ym, "share": round(100 * float(r["reg"]) / float(r["tot"]), 2) if r and r["tot"] else None,
                    "arrivals": int(nav[ym]) if nav.get(ym) is not None else None,
                    "temp": round(float(w["t"]), 1) if w.get("t") is not None else None,
                    "rain": round(float(w["rn"])) if w.get("rn") is not None else None})
    return out


# ---------------------------------------------------------------------------
# 기관 질문 API (v3 대시보드). 비교는 기간 안에서만 (기간 첫해 → 마지막 해)
# Q1 offpeak · Q7 region-change · Q9 spots · Q11 weather-impact(월 단위) · Q12 weather-kind
# (Q2 recovery '코로나 전 대비 회복률'은 2019 자료를 쓰지 않기로 해서 2026-12-21 삭제)
# ---------------------------------------------------------------------------
VisitorParam = Annotated[Literal["전체", "내국인", "외국인"], Query(description="전체 | 내국인 | 외국인")]
AgeParam = Annotated[Literal["전체", "20대", "30대", "40대", "50대", "60대이상"], Query(description="인기관광지 검색 연령대")]
SEARCH_NOTE = "인기관광지 검색 수(월별 연령대별 Top 30) 기준 관심도이며 실제 방문객 수가 아님"


def visitors_of(r: dict, vt: str) -> int:
    d, f = r["domestic_visitors"], r["foreign_visitors"]
    return d if vt == "내국인" else f if vt == "외국인" else d + f


def season_totals(rows: list[dict], vt: str) -> dict[tuple, dict]:
    """(계절연도, 계절) → {v: 입도객 합, d: 일수, n: 달 수}"""
    agg: dict[tuple, dict] = {}
    for r in rows:
        y, m = int(r["year_month"][:4]), int(r["year_month"][5:])
        o = agg.setdefault((season_year(y, m), season_of(m)), {"v": 0, "d": 0, "n": 0})
        o["v"] += visitors_of(r, vt); o["d"] += r["days_in_month"]; o["n"] += 1
    return agg


def pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sa = sum((x - ma) ** 2 for x in a) ** 0.5; sb = sum((y - mb) ** 2 for y in b) ** 0.5
    return round(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb), 2) if sa and sb else None


def detrend(v: list[float]) -> list[float]:
    n = len(v); mt, mv = (n - 1) / 2, sum(v) / n
    k = sum((t - mt) * (x - mv) for t, x in enumerate(v)) / sum((t - mt) ** 2 for t in range(n))
    return [x - (mv + k * (t - mt)) for t, x in enumerate(v)]


@router.get(
    "/offpeak",
    summary="Q1 비수기가 더 깊어지고 있나 (가장 붐비는 달 ÷ 가장 한산한 달)",
    description="달력 연도별 월 1일 평균 입도객의 최대·최소 달과 배수(peak_low_ratio), 겨울(그해 1·2·12월) 비중. 배수가 커질수록 성수기·비수기 차이가 큼. "
                "2026은 1~10월만이라 is_partial. base = 기간 안 첫 완전한 해, ratio_change = 마지막 완전한 해 - base. 2020~2023은 코로나 구간.",
)
def offpeak(conn: Conn, visitor_type: VisitorParam = "전체",
            start_year: Annotated[int, Query(ge=2020, le=2026)] = 2020,
            end_year: Annotated[int, Query(ge=2020, le=2026)] = 2026) -> dict[str, Any]:
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    rows = monthly_rows(conn, (f"{start_year}-01", min(f"{end_year}-12", END)))
    years = []
    for y in range(start_year, end_year + 1):
        pd = {int(r["year_month"][5:]): visitors_of(r, visitor_type) / r["days_in_month"] for r in rows if r["year_month"][:4] == str(y)}
        if not pd:
            continue
        hi, lo = max(pd, key=pd.get), min(pd, key=pd.get)
        vs = {int(r["year_month"][5:]): visitors_of(r, visitor_type) for r in rows if r["year_month"][:4] == str(y)}
        tot = sum(vs.values()) if len(vs) == 12 else None
        years.append({
            "year": y, "peak_month": hi, "peak_per_day": round(pd[hi]), "low_month": lo, "low_per_day": round(pd[lo]),
            "peak_low_ratio": round(pd[hi] / pd[lo], 2), "winter_share_pct": round(100 * (vs[1] + vs[2] + vs[12]) / tot, 1) if tot else None,
            "is_partial": len(pd) < 12,
        })
    full_years = [x for x in years if not x["is_partial"]]
    base, latest = (full_years[0], full_years[-1]) if len(full_years) > 1 else (None, full_years[-1] if full_years else None)
    return {
        "params": {"visitor_type": visitor_type, "start_year": start_year, "end_year": end_year},
        "years": years, "base": base, "latest": latest,
        "ratio_change": round(latest["peak_low_ratio"] - base["peak_low_ratio"], 2) if base and latest else None,
        "note": "달력 연도 기준(1~12월), 월 1일 평균 입도객. 2020~2023은 코로나 구간",
    }


@router.get(
    "/region-change",
    summary="Q7 관심이 늘어난·줄어든 지역 (읍면동 검색 비중, 기간 첫해 → 마지막 해)",
    description="인기관광지 검색 수를 읍면동별로 합쳐 제주 전체 중 비중(%)을 내고, 기간 안 첫해와 마지막 해(석 달이 다 있는 계절)를 비교. "
                "span 에 그 연도를 줌. 기간 안에 그런 해가 둘 이상 없으면 404. 상위 3개 지역 비중으로 쏠림 정도도 함께.",
)
def region_change(conn: Conn, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=31)] = 5,
                  start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    agg, months, region_of = spot_agg(conn, p)
    ss = pick(season)

    def share(years):  # years: 계절 → 계절연도 목록
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            for y in years(s):
                for n, v in agg[(y, s, "전체")].items():
                    if region_of[n] != "-":
                        t[region_of[n]] += v
        tot = sum(t.values())
        return {k: 100 * v / tot for k, v in t.items()} if tot else {}

    span = {s: span_years(months, s, p) for s in ss}
    if not all(len(v) > 1 for v in span.values()):
        raise HTTPException(404, "기간 안에 석 달이 다 있는 같은 계절이 두 해 이상 없어 비교할 수 없습니다.")
    b, r = share(lambda s: span[s][:1]), share(lambda s: span[s][-1:])
    items = sorted(({"region_name": k, "share_pct": round(r.get(k, 0), 1), "base_share_pct": round(b.get(k, 0), 1),
                     "change_pp": round(r.get(k, 0) - b.get(k, 0), 1)} for k in set(b) | set(r)), key=lambda x: -x["change_pp"])
    top3 = lambda d: round(sum(sorted(d.values(), reverse=True)[:3]), 1)  # noqa: E731
    return {
        "params": {"season": season, "recent": recent_label(p), "limit": limit},
        "span": {s: [ys[0], ys[-1]] for s, ys in span.items()},
        "top3_share_pct": {"base": top3(b), "recent": top3(r)},
        "rising": [x for x in items if x["change_pp"] > 0][:limit],
        "falling": sorted([x for x in items if x["change_pp"] < 0], key=lambda x: x["change_pp"])[:limit],
        "regions": sorted(items, key=lambda x: -x["share_pct"]),
        "note": SEARCH_NOTE,
    }


@router.get(
    "/spots",
    summary="Q9 계절마다 뜨는 관광지 (검색 Top + 계절 특화도)",
    description="기간 안 그 계절 검색 Top. lift = 그 계절 검색 비중 ÷ 4계절 합계 비중 (그 연령대 4계절 합계 상위 60곳 기준). "
                "rank_first = 기간 첫해(석 달이 다 있는 계절) 순위, is_new = 그때는 Top limit 밖 (기간 안에 그런 해가 하나뿐이면 둘 다 None).",
)
def spots(conn: Conn, season: SeasonParam = "전체", age_group: AgeParam = "전체",
          limit: Annotated[int, Query(ge=1, le=30)] = 10, start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    agg, months, region_of = spot_agg(conn, p)
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in recent_sum(agg, s, age_group, p).items():
            allt[n] += v
    top60 = set(sorted(allt, key=lambda n: -allt[n])[:60])
    tot_all = sum(allt[n] for n in top60)
    res = {}
    for s in pick(season):
        rs = recent_sum(agg, s, age_group, p)
        ts = sum(rs.get(n, 0) for n in top60)
        ys = span_years(months, s, p)
        r0 = ({n: i + 1 for i, (n, _) in enumerate(sorted(agg[(ys[0], s, age_group)].items(), key=lambda x: -x[1]))}
              if len(ys) > 1 else None)   # 기간 첫해 순위 (비교할 해가 둘 이상일 때만)

        def row(n, v):
            lift = round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2) if n in top60 and ts else None
            return {"name": n, "region_name": region_of[n], "kind": kind_of(n), "search": round(v), "lift": lift,
                    "rank_first": r0.get(n) if r0 else None, "is_new": (r0.get(n) is None or r0[n] > limit) if r0 else None}

        top = [row(n, v) for n, v in sorted(rs.items(), key=lambda x: -x[1])[:limit]]
        rising = sorted((row(n, rs[n]) for n in top60 if rs.get(n, 0) > 0), key=lambda x: -(x["lift"] or 0))[:6]
        res[s] = {"top": top, "seasonal": rising, "first_year": ys[0] if len(ys) > 1 else None}
    return {"params": {"season": season, "age_group": age_group, "limit": limit, "recent": recent_label(p)},
            "seasons": res, "note": SEARCH_NOTE + ". 관광지 유형(kind)은 이름으로 나눈 임시 분류"}


# 2026-12-21 최글라라: 유료관광지 입장객(데이터랩 인기관광지 탭) 대신 '중심 관광지'(데이터랩 중심-연관관광지)로 바꿈
CENTER_NOTE = ("한국관광 데이터랩 지역별 관광 현황 › 중심-연관관광지 (제주특별자치도 전체, 월별 상위 100곳). "
               "내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳 = 여행 동선의 중심. "
               "score = 그 계절 달마다 연결 중심성(centrality)의 평균(100위 밖인 달은 0). 방문객 수가 아님. "
               "공항·항구·여객터미널·선착장(교통 거점)과 숙박은 빼고 관광지만 봄 (rank 도 뺀 뒤 다시 매김)")
# 교통 거점: 공항, 'OO항'(성산항·모슬포항 등), 여객터미널·선착장·정기여객선. 포구(판포포구 등)는 관광지라 남김
CENTER_EXCLUDE = r"(공항|여객터미널|선착장|여객선|항$)"


def center_rows(conn, p: Period) -> list[dict]:
    try:
        return conn.execute("""SELECT year_month ym, poi_id id, spot_name n, sigungu sg, category_mid k, centrality c, lat, lon
                               FROM datalab_center_spot_monthly
                               WHERE year_month BETWEEN %(s)s AND %(e)s AND category_large IS DISTINCT FROM '숙박' AND spot_name !~ %(x)s""",
                            {"s": p[0], "e": p[1], "x": CENTER_EXCLUDE}).fetchall()
    except psycopg.errors.UndefinedTable as e:
        raise HTTPException(503, "중심 관광지 표가 아직 없습니다 (python etl/load_datalab_center.py)") from e


@router.get(
    "/center-spots",
    summary="실제로 가는 곳: 중심 관광지(내비게이션 동선) 계절 Top · 첫해 → 마지막 해 순위 변화 (데이터랩, 2020-01~2026-10)",
    description="데이터랩 중심 관광지(제주 전체 월별 상위 100곳, 연결 중심성)를 계절로 묶음. "
                "top = 기간 안 그 계절 달들의 평균 score 상위(같은 장소는 poi_id 로 묶음), "
                "rising·falling = 기간 첫해 → 마지막 해(석 달이 다 있는 계절) 순위 변화(rank_change = 첫해 순위 - 마지막 해 순위, +면 오름), "
                "yearly = 계절연도별 상위 1곳·코로나 구간 is_covid. 기간 안에 그런 해가 하나뿐이면 rising·falling 없음.",
)
def center_spots(conn: Conn, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=30)] = 5,
                 start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))   # (계절연도, 계절) → poi → 중심성 합
    months: dict[tuple, set] = defaultdict(set)
    info: dict[str, dict] = {}
    for r in center_rows(conn, p):
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        k = (season_year(y, m), season_of(m))
        agg[k][r["id"]] += r["c"]
        months[k].add(r["ym"])
        info[r["id"]] = {"name": r["n"], "sigungu": r["sg"], "kind": r["k"],
                         "latlon": [float(r["lat"]), float(r["lon"])] if r["lat"] is not None else None}
    score = lambda k: {i: v / len(months[k]) for i, v in agg[k].items()}  # noqa: E731  달 평균 (100위 밖 달 = 0)
    rank_of = lambda sc: {i: n + 1 for n, (i, _) in enumerate(sorted(sc.items(), key=lambda x: -x[1]))}  # noqa: E731
    res = {}
    for s in pick(season):
        ys, uy = span_years(months, s, p), use_years(months, s, p)
        avg: dict[str, float] = defaultdict(float)
        for sy in uy:
            for i, v in score((sy, s)).items():
                avg[i] += v / len(uy)
        top = [dict(info[i], score=round(v, 3), rank=n + 1) for n, (i, v) in enumerate(sorted(avg.items(), key=lambda x: -x[1])[:limit])]
        items = []
        if len(ys) > 1:
            r0, r1 = rank_of(score((ys[0], s))), rank_of(score((ys[-1], s)))
            items = [dict(info[i], first_rank=r0[i], last_rank=r1[i], rank_change=r0[i] - r1[i]) for i in r1 if i in r0]
        good = [x for x in items if min(x["first_rank"], x["last_rank"]) <= 30]   # 두 해 중 한 번은 30위 안
        res[s] = {
            "span": [ys[0], ys[-1]] if ys else ([uy[-1], uy[-1]] if uy else None),
            "top": top,
            "rising": sorted((x for x in good if x["rank_change"] > 0), key=lambda x: -x["rank_change"])[:limit],
            "falling": sorted((x for x in good if x["rank_change"] < 0), key=lambda x: x["rank_change"])[:limit],
            "new_in_top": [x["name"] for x in top if len(ys) > 1 and next((it for it in items if it["name"] == x["name"]), {"first_rank": 999})["first_rank"] > limit],
            "yearly": [{"season_year": sy, "months": len(months[(sy, s)]), "is_covid": period_of(sy, s) == "코로나",
                        "top1": info[max(agg[(sy, s)], key=agg[(sy, s)].get)]["name"]}
                       for sy in range(2019, 2027) if (sy, s) in agg],
        }
    return {"params": {"season": season, "limit": limit, "recent": recent_label(p)}, "seasons": res, "note": CENTER_NOTE}


# 2026-12-21 최글라라: '어디 감나' 실제 소비 지역 — BC카드 읍면동 매출 (검색 관심도와 비교)
CARD_NOTE = ("BC카드 읍면동·업종별 카드 매출(card_region_industry_sales, 2020-01~). 관광객 = '내국인 관광객'(지역 자료에는 외국인 없음). "
             "용담2동에는 제주국제공항이 있어 공항 소비가 섞임(is_airport). 검색 비중은 인기관광지 검색 수를 읍면동으로 합친 관심도")
AIRPORT = {"용담2동"}
ConsumerParam = Annotated[Literal["내국인 관광객", "도민"], Query(description="내국인 관광객 | 도민")]


def card_rows(conn, consumer: str, p: Period) -> list[dict]:
    return conn.execute(
        """SELECT year_month ym, region_name rg, industry_name ind, SUM(sales_krw)::float8 krw
           FROM card_region_industry_sales WHERE consumer_type = %(c)s AND year_month BETWEEN %(s)s AND %(e)s
           GROUP BY 1, 2, 3""", {"c": consumer, "s": p[0], "e": p[1]}).fetchall()


@router.get(
    "/card-region",
    summary="실제 소비 지역: 계절별 읍면동 카드 매출 Top · 검색 관심도와 비교 · 첫해 → 마지막 해 (BC카드, 2020~)",
    description="BC카드 읍면동 매출을 계절로 묶음. top = 기간(start~end, 기본 2023~2025) 중 석 달이 다 있는 계절의 1개 평균 매출(억 원)·비중·주 업종, "
                "search_rank·search_share_pct = 같은 계절연도 인기관광지 검색 비중(관심도), gap = 검색 순위 - 카드 순위(+면 관심보다 돈을 더 씀). "
                "rising·falling = 첫해 → 마지막 해 매출 변화율, industries = 업종 비중, yearly = 계절연도별 합계(코로나 is_covid).",
)
def card_region(conn: Conn, season: SeasonParam = "전체", consumer_type: ConsumerParam = "내국인 관광객",
                limit: Annotated[int, Query(ge=1, le=43)] = 5, start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))   # (계절연도, 계절) → 읍면동 → 원
    ind: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))   # (계절연도, 계절, 읍면동) → 업종 → 원
    months: dict[tuple, set] = defaultdict(set)
    for r in card_rows(conn, consumer_type, p):
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        k = (season_year(y, m), season_of(m))
        agg[k][r["rg"]] += r["krw"]
        ind[k + (r["rg"],)][r["ind"]] += r["krw"]
        months[k].add(r["ym"])
    sagg, _, region_of = spot_agg(conn, p)
    eok = lambda v: round(v / 1e8, 1)  # noqa: E731
    res = {}
    for s in pick(season):
        ys = use_years(months, s, p)   # 석 달이 다 있는 해, 없으면 기간 안 일부 달
        avg: dict[str, float] = defaultdict(float)
        iavg: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        srch: dict[str, float] = defaultdict(float)
        for sy in ys:
            for rg, v in agg[(sy, s)].items():
                avg[rg] += v / len(ys)
                for i, iv in ind[(sy, s, rg)].items():
                    iavg[rg][i] += iv / len(ys)
            for n, v in sagg[(sy, s, "전체")].items():
                if region_of[n] != "-":
                    srch[region_of[n]] += v
        tot, stot = sum(avg.values()), sum(srch.values())
        srank = {rg: i + 1 for i, (rg, _) in enumerate(sorted(srch.items(), key=lambda x: -x[1]))}
        regions = []
        for i, (rg, v) in enumerate(sorted(avg.items(), key=lambda x: -x[1])):
            mi = max(iavg[rg].items(), key=lambda x: x[1]) if iavg[rg] else (None, 0)
            regions.append({"region_name": rg, "rank": i + 1, "sales_eok": eok(v), "share_pct": round(100 * v / tot, 1) if tot else None,
                            "main_industry": mi[0], "main_industry_pct": round(100 * mi[1] / v, 1) if v else None,
                            "search_rank": srank.get(rg), "search_share_pct": round(100 * srch[rg] / stot, 1) if stot and rg in srch else None,
                            "gap": (srank[rg] - (i + 1)) if rg in srank else None, "is_airport": rg in AIRPORT})
        a, b = (agg[(ys[0], s)], agg[(ys[-1], s)]) if ys else ({}, {})
        chg = [{"region_name": rg, "first_eok": eok(a[rg]), "last_eok": eok(b[rg]), "change_pct": pct(b[rg], a[rg]), "is_airport": rg in AIRPORT}
               for rg in b if a.get(rg)] if len(ys) > 1 and len(months[(ys[0], s)]) == len(months[(ys[-1], s)]) else []
        big = [x for x in chg if x["first_eok"] >= 10]   # 첫해 계절 매출 10억 원 이상만 (작은 동네의 큰 % 방지)
        itot: dict[str, float] = defaultdict(float)
        for rg in iavg:
            for i, v in iavg[rg].items():
                itot[i] += v
        res[s] = {
            "span": [ys[0], ys[-1]] if ys else None,
            "total_eok": eok(tot),
            "top": regions[:limit],
            "regions": regions,
            "rising": sorted(big, key=lambda x: -(x["change_pct"] or 0))[:limit],
            "falling": sorted(big, key=lambda x: x["change_pct"] or 0)[:limit],
            "total_change_pct": pct(sum(b.values()), sum(a.values())) if len(ys) > 1 and len(months[(ys[0], s)]) == len(months[(ys[-1], s)]) else None,
            "industries": [{"industry": i, "share_pct": round(100 * v / tot, 1)} for i, v in sorted(itot.items(), key=lambda x: -x[1])] if tot else [],
            "yearly": [{"season_year": sy, "sales_eok": eok(sum(agg[(sy, s)].values())), "months": len(months[(sy, s)]),
                        "is_covid": period_of(sy, s) == "코로나"} for sy in range(2019, 2027) if (sy, s) in agg],
        }
    return {"params": {"season": season, "consumer_type": consumer_type, "limit": limit, "recent": recent_label(p)},
            "seasons": res, "note": CARD_NOTE}


WEATHER_CONDITIONS = {
    # 이름: (설명, 판정) — 월별 날씨(관측소 4곳 평균, 순간풍속은 4곳 중 최대)를 같은 달(다른 해) 평균과 비교
    "rainy": ("비 온 날이 많은 달 (같은 달 평균보다 3일 이상 많음)", lambda w, a: w["rd"] >= a["rd"] + 3),
    "heavy_rain": ("비가 많은 달 (월 강수량이 같은 달 평균의 1.5배 이상)", lambda w, a: w["rn"] >= 1.5 * a["rn"]),
    "strong_wind": ("강풍 달 (최대 순간풍속 25m/s 이상)", lambda w, a: w["gust"] >= 25),
    "heat": ("폭염 달 (폭염일 3일 이상)", lambda w, a: w["heat"] >= 3),
}


@router.get(
    "/weather-impact",
    summary="Q11 날씨가 나쁜 달에 관광객이 얼마나 빠지나 (월 단위)",
    description="기간 안 각 달의 1일 평균 입도객을 '같은 달(다른 해) 평균'(기대값)과 비교. 날씨도 같은 달 평균과 비교해 비 많은 달·강풍 달 등을 고름. "
                "월별 자료만 씀(일별 자료를 쓰지 않음, 2026-12-21). 코로나 구간(2020-01 ~ 2023-12)은 빼고, 같은 달이 기간 안에 두 해 이상 있어야 계산.",
)
def weather_impact(conn: Conn, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체",
                   start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    wd = {r["ym"]: {k: float(r[k] or 0) for k in ("rd", "rn", "gust", "heat")} for r in conn.execute(
        """SELECT year_month ym, avg(rain_days) rd, avg(rain_mm) rn, max(max_gust_ms) gust, avg(heatwave_days) heat
           FROM weather_station_monthly WHERE year_month BETWEEN %(s)s AND %(e)s GROUP BY 1""", {"s": p[0], "e": p[1]})}
    mons = [r for r in monthly_rows(conn, p) if not covid_excluded(r["year_month"]) and r["year_month"] in wd]
    pdv = {r["year_month"]: visitors_of(r, visitor_type) / r["days_in_month"] for r in mons}
    by_m: dict[int, list[str]] = defaultdict(list)
    for ym in pdv:
        by_m[int(ym[5:])].append(ym)
    ok = [ym for m, yms in by_m.items() if len(yms) >= 2 for ym in yms]   # 같은 달이 두 해 이상 있어야 비교
    avg_v = {m: st.mean(pdv[ym] for ym in yms) for m, yms in by_m.items()}
    avg_w = {m: {k: st.mean(wd[ym][k] for ym in yms) for k in ("rd", "rn", "gust", "heat")} for m, yms in by_m.items()}
    ss = pick(season)
    sel = [ym for ym in ok if season_of(int(ym[5:])) in ss]
    out = []
    for name, (label, hit_fn) in WEATHER_CONDITIONS.items():
        hit, miss = [], []
        for ym in sel:
            m = int(ym[5:])
            dev = 100 * (pdv[ym] / avg_v[m] - 1)
            (hit if hit_fn(wd[ym], avg_w[m]) else miss).append(dev)
        out.append({
            "condition": name, "label": label, "months": len(hit),
            "vs_expected_pct": round(st.mean(hit), 1) if hit else None,
            "others_vs_expected_pct": round(st.mean(miss), 1) if miss else None,
            "difference_pct": round(st.mean(hit) - st.mean(miss), 1) if hit and miss else None,
        })
    return {"params": {"season": season, "visitor_type": visitor_type, "start": p[0], "end": p[1]}, "total_months": len(sel), "conditions": out,
            "note": "같은 달(다른 해) 평균 대비 %. 월 단위라 달 수가 적음(3달 미만은 참고만). 코로나 구간 제외"}


WEATHER_KIND_METRIC = {"avg_temp_c": ("평균기온", "℃", 5), "rain_mm": ("월 강수량", "mm", 100), "max_gust_ms": ("최대 순간풍속", "m/s", 5)}


@router.get(
    "/weather-kind",
    summary="Q12 날씨에 따라 찾는 관광지 유형이 바뀌나",
    description="월별 날씨(제주 관측소 4곳 평균)와 관광지 유형별 검색 비중. 고른 기간(start·end) 안의 달 중 코로나(2020-01 ~ 2023-12)를 뺀 달만 씀. 1~12월이 한 번씩은 있어야 계산해서, 없으면 404 '자료 없음'. r_season = 12개월 평균끼리 상관(계절 패턴), r_dev = 같은 달 평균 대비 편차끼리 상관(계절 효과를 뺀 값). per_step_pp = 날씨가 한 단계(step) 오를 때 비중이 몇 %p 달라지는지 (12개월 평균 기준 직선 기울기).",
)
def weather_kind(conn: Conn,
                 weather: Annotated[Literal["avg_temp_c", "rain_mm", "max_gust_ms"], Query(description="날씨 지표")] = "avg_temp_c",
                 age_group: AgeParam = "전체", start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    label, unit, step = WEATHER_KIND_METRIC[weather]
    wm = {r["ym"]: float(r["v"]) for r in conn.execute(
        f"SELECT year_month ym, avg({weather}) v FROM weather_station_monthly WHERE year_month BETWEEN %(s)s AND %(e)s GROUP BY 1",
        {"s": p[0], "e": p[1]}) if r["v"] is not None}
    ks: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in conn.execute(
        "SELECT year_month ym, spot_name n, search_count c FROM popular_spot_monthly WHERE age_group = %(a)s AND year_month BETWEEN %(s)s AND %(e)s",
        {"a": age_group, "s": p[0], "e": p[1]}):
        ks[r["ym"]][kind_of(r["n"])] += r["c"]
    yms = sorted(ym for ym in ks if ym in wm and not covid_excluded(ym))
    if {int(ym[5:]) for ym in yms} != set(range(1, 13)):
        raise HTTPException(status_code=404, detail="자료 없음: 고른 기간에 코로나(2020~2023) 뒤 1~12월 자료가 모두 있어야 계산할 수 있어요.")
    share = {ym: {k: 100 * ks[ym][k] / sum(ks[ym].values()) for k in KINDS} for ym in yms}
    kinds4 = KINDS[:4]
    prof = lambda f: [st.mean(f(ym) for ym in yms if int(ym[5:]) == m) for m in range(1, 13)]  # noqa: E731
    wprof = prof(lambda ym: wm[ym])

    def dev(f):
        mm = {m: st.mean(f(ym) for ym in yms if int(ym[5:]) == m) for m in range(1, 13)}
        return detrend([f(ym) - mm[int(ym[5:])] for ym in yms])

    wdev = dev(lambda ym: wm[ym])
    res = []
    for k in kinds4:
        kp = prof(lambda ym, k=k: share[ym][k])
        mw, mk = st.mean(wprof), st.mean(kp)
        slope = sum((x - mw) * (y - mk) for x, y in zip(wprof, kp)) / sum((x - mw) ** 2 for x in wprof)
        res.append({"kind": k, "r_season": pearson(wprof, kp), "r_dev": pearson(wdev, dev(lambda ym, k=k: share[ym][k])),
                    "per_step_pp": round(slope * step, 1), "monthly_share_pct": [round(v, 1) for v in kp]})
    top = max(res, key=lambda x: abs(x["per_step_pp"]))
    return {
        "params": {"weather": weather, "age_group": age_group, "start": p[0], "end": p[1]}, "label": label, "unit": unit, "step": step,
        "months": list(range(1, 13)), "monthly_weather": [round(v, 1) for v in wprof], "n_months": len(yms), "kinds": res,
        "summary": f"{label}이 {step}{unit} 오를 때 {top['kind']} 검색 비중 {top['per_step_pp']:+.1f}%p (12개월 평균 기준)"
                   + ("" if top["r_dev"] is not None and abs(top["r_dev"]) >= 0.2 and (top["r_dev"] > 0) == (top["per_step_pp"] > 0)
                      else " · 다만 계절 효과를 빼면 관계가 약하거나 반대라, 날씨보다 계절(휴가철)이 겹친 결과로 봐야 함"),
        "note": "r_season 은 계절이 함께 움직인 결과가 섞여 있음. r_dev 가 0에 가까우면 날씨 자체보다 계절(방학·휴가) 영향일 수 있음. " + SEARCH_NOTE,
    }


# ── AI 인사이트 (언제 왐서 · 어디 감나) — 2026-12-22 최글라라: 관광 기관(제주관광공사·제주도 관광 부서·관광협회) 판단용으로 다시 씀
#   · 근거 숫자는 기관 질문 단위로 묶음: 언제 왐서 Q1 비수기·Q2 기간 처음→끝·Q11 날씨 / 어디 감나 Q7 지역 관심·Q9 홍보 소재·Q12 날씨별 유형
#   · 근거마다 [번호]를 붙여 보내고, AI가 쓴 번호(basis)를 돌려받아 화면에 '근거 데이터'로 함께 보여 줌 (누게 오맨·뭐에 쓰젠과 같은 모양)
#   · 고른 기간 안의 달만 · 기간 밖 전년·2019 비교 없음 · 코로나 = 2020-01~2023-12
SEASON_ROLE = ("너는 제주관광공사·제주도 관광 부서·관광협회 같은 관광 기관의 정책·마케팅 담당자를 돕는 분석가야. "
               "담당자는 이 답을 보고 '언제(시기)·어디(지역)·누구(내국인·외국인)에게·무엇을(홍보 소재·대응)' 할지 정한다. "
               "아래 근거 숫자만으로 판단에 필요한 핵심을 짚어 줘.")
SEASON_CAUTION = ("주의: 고른 기간 안의 숫자만 있다. 근거에 없는 연도·기간과의 비교는 만들지 마. "
                  "2020-01~2023-12는 코로나 기간이라 수준이 낮거나 회복 중이니, 비교에 그 해가 들어 있으면 꼭 밝혀. "
                  "숫자는 함께 나타난 현상일 뿐이니 원인(방학·연휴·축제·항공편·환율·날씨)은 단정하지 말고 가능성으로만 말해. "
                  "질문에 답할 숫자가 없으면 '이 화면 자료로는 알 수 없다'고 말해.")
WHERE_CAUTION = (" 검색 수는 관심도이지 방문객 수가 아니다. 카드 매출은 BC카드 '내국인 관광객'만(지역 자료에 외국인 없음)이고, "
                 "용담2동에는 제주국제공항이 있어 공항 소비가 섞인다. 중심 관광지는 내비게이션 동선의 연결 점수라 방문객 수가 아니다.")
SEASON_OUTPUT_RULE = (
    "반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마. 전체 답은 500자 이내.\n"
    '{"basis": [해설에 쓴 근거 데이터 번호 2~4개], "summary": "기관이 알아야 할 핵심 2~3문장, 200자 이내", '
    '"actions": ["기관이 할 일 한 문장(60자 이내, 시기·지역·대상 중 하나 이상을 숫자 근거와 함께)", "두 번째 할 일"]}\n'
    "basis 는 위 [근거 데이터]의 [번호] 중 해설과 제안에 실제로 쓴 것. actions 는 2개. "
    "문장 안에는 영어 단어·키 이름·코드·기호(JSON, summary 등)와 [번호]를 쓰지 말고 한국어로만 써."
)
SEASON_KEYS = {"spring": "봄", "summer": "여름", "autumn": "가을", "winter": "겨울", "all": "전체"}
SEASON_ROLE_TASK = {
    "when": ("{s} 관광 수요를 기관 질문 순서대로 짚어 줘: ① 비수기가 깊어지나(4계절 중 이 계절의 몫·순위, 가장 붐비는 달 ÷ 가장 한산한 달) "
             "② 고른 기간 처음 → 끝 얼마나 달라졌나(월평균 입도객·외국인 비중) ③ 날씨가 나쁜 달 얼마나 빠지나. "
             "그리고 수요를 고르게 하거나 날씨 피해를 줄이려면 언제·누구에게 무엇을 할지 2개 제안해."),
    "where": ("{s}에 관광객 관심과 동선이 어디로 가는지 기관 질문 순서대로 짚어 줘: ① 관심이 늘고 준 지역과 상위 지역 쏠림 "
              "② 이 계절에만 뜨는 곳·검색 상위(홍보 소재) ③ 실제 동선 중심·돈 쓴 지역과 관심의 차이 ④ 날씨에 따라 찾는 유형. "
              "그리고 관광객 분산·계절 홍보를 위해 어느 지역·관광지를 무엇으로 알릴지 2개 제안해."),
}
# 근거 카드의 '그래프 보기' → 화면에서 이 글자가 제목에 들어간 칸으로 스크롤 (charts.js EV_FIND 대신 제목 글자를 그대로 씀)
EV_WHEN = {"kpi": ("kpi", "숫자 카드"), "share": ("1년 중 계절 몫", "1년 중 계절 몫"), "month": ("달별 월평균", "달별 월평균"),
           "weather": ("날씨가 나쁜 달 입도객", "날씨가 나쁜 달"), "peak": ("1년 달력", "1년 달력"), "four": ("언제 많이 오나", "4계절 비교"),
           "info": ("날씨", "날씨"), "wxcorr": ("입도객과 날씨", "입도객 × 날씨")}
EV_WHERE = {"top": ("검색 Top", "검색 순위"), "lift": ("에만 뜨는 곳", "이 계절에만 뜨는 곳"), "kind": ("유형을 찾나", "찾는 유형"),
            "age": ("연령대마다", "연령대별"), "region": ("읍면동별 관심 변화", "지역 관심 변화"), "center": ("동선 중심", "동선 중심"),
            "card": ("돈 쓴 지역", "돈 쓴 지역"), "gap": ("관심(검색) 순위 vs", "관심 vs 소비"), "wkind": ("날씨에 따라 찾는 유형", "날씨별 유형")}


def build_season_prompt(task: str, facts: list[str], caution: str = "") -> str:
    """facts[0] = 분석 기간 안내(번호 없음), 나머지는 [1]부터 번호."""
    lines = [f"- {facts[0]}"] + [f"- [{n}] {f}" for n, f in enumerate(facts[1:], 1)]
    return "\n".join([SEASON_ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *lines, "", SEASON_CAUTION + caution, "", SEASON_OUTPUT_RULE])


def _basis(text: str) -> list[int]:
    m = re.search(r'"basis"\s*:\s*\[([\d,\s]*)', text or "")
    return [int(x) for x in re.findall(r"\d+", m.group(1))][:6] if m else []


def _wx_corr(conn, rows: list[dict], p: Period) -> dict | None:
    """달마다 입도객 × 날씨(관측소 4곳 평균) 상관 r — 그대로 / 같은 달(다른 해) 평균을 뺀 뒤 (2026-12-22, 화면 '입도객과 날씨' 칸과 같은 계산)"""
    wx = {r["ym"]: r for r in conn.execute(
        """SELECT year_month ym, avg(avg_temp_c) temp, avg(rain_mm) rain, avg(rain_days) rain_days FROM weather_station_monthly
           WHERE year_month BETWEEN %(s)s AND %(e)s GROUP BY 1""", {"s": p[0], "e": p[1]})}
    out: dict[str, Any] = {}
    for k in ("temp", "rain", "rain_days"):
        q = [(r["year_month"], r["domestic_visitors"] + r["foreign_visitors"], float(wx[r["year_month"]][k]))
             for r in rows if r["year_month"] in wx and wx[r["year_month"]][k] is not None]
        if len(q) < 4:
            continue
        raw = pearson([v for _, v, _ in q], [w for _, _, w in q])
        by: dict[str, list] = defaultdict(list)
        for ym, v, w in q:
            by[ym[5:]].append((v, w))
        dv, dw = [], []
        for xs in by.values():
            if len(xs) > 1:
                mv, mw = sum(v for v, _ in xs) / len(xs), sum(w for _, w in xs) / len(xs)
                dv += [v - mv for v, _ in xs]; dw += [w - mw for _, w in xs]
        out[k] = (raw, pearson(dv, dw) if len(dv) >= 6 else None)
        out["n"] = len(q)
    return out if any(v[0] is not None for k, v in out.items() if k != "n") else None


def _when_facts(conn, s: str, start: str | None, end: str | None) -> tuple[list[tuple[str, str]], dict]:
    """언제 왐서 한 계절 → [(근거 문장, 그래프 키)] · 화면 숫자 카드와 같은 기준(기간 평균 + 기간 처음 → 끝)"""
    p = period(start, end)
    rows = monthly_rows(conn, p)   # 기간 안의 달만
    summ = season_summary(rows)
    yrs = recent_years(s, p)
    rec = [r for r in summ if r["season"] == s and r["season_year"] in yrs]
    if not rec:
        return [(f"{s}: 고른 기간 안에 {s} 자료가 없음 (다른 계절을 고르거나 기간을 넓혀야 함)", "kpi")], {}
    agg = _season_agg(rows)
    def pavg(ss):   # 기간 안 이 계절 월평균 입도객 (2026-12-22: 월별 자료라 하루 평균 대신 월평균)
        os_ = [o for (sy, x), o in agg.items() if x == ss]
        return (sum(o["v"] for o in os_) / sum(o["n"] for o in os_), 100 * sum(o["f"] for o in os_) / sum(o["v"] for o in os_)) if os_ else (None, None)
    avg, fp = pavg(s)
    rank = sorted([(pavg(x)[0] or 0, x) for x in SEASONS if pavg(x)[0]], reverse=True)
    rk = [x for _, x in rank].index(s) + 1
    a, b = rec[0], rec[-1]
    mavg = lambda r: round(agg[(r["season_year"], s)]["v"] / agg[(r["season_year"], s)]["n"])  # noqa: E731  그 계절연도 월평균
    lab = lambda r: f"{r['season_year']}{' (기간 안 일부 달만)' if r['is_partial'] else ''}"  # noqa: E731
    covid = [str(r["season_year"]) for r in rec if r["is_covid"]]
    f: list[tuple[str, str]] = []
    f.append((f"기간 변화 · {s} 월평균 입도객(기간 평균, {len(rec)}번의 {s}): {round(avg):,}명 · 외국인 비중 {fp:.1f}% · 기간 안 4계절 중 {rk}위", "kpi"))
    if a is b:
        f.append((f"기간 변화 · 기간 처음 → 끝: 기간 안에 {s}이 {lab(b)} 한 번뿐이라 비교 없음", "kpi"))
    else:
        f.append((f"기간 변화 · 기간 처음 → 끝 {s}(월평균): {lab(a)} {mavg(a):,}명 → {lab(b)} {mavg(b):,}명 ({pct(mavg(b), mavg(a)):+.1f}%), "
                  f"외국인 비중 {a['foreign_pct']}% → {b['foreign_pct']}%" + (f" · 코로나 기간 포함({', '.join(covid)})" if covid else ""), "kpi"))
    sh = [r for r in rec if r["share_pct"] is not None]
    if len(sh) > 1:
        f.append((f"비수기 · 1년(계절연도) 중 {s} 몫: {sh[0]['season_year']} {sh[0]['share_pct']}% → {sh[-1]['season_year']} {sh[-1]['share_pct']}% (4계절이 고르면 25%)", "share"))
    elif sh:
        f.append((f"비수기 · 1년(계절연도) 중 {s} 몫: {sh[0]['season_year']} {sh[0]['share_pct']}% (4계절이 고르면 25%)", "share"))
    if len(rank) > 1:
        f.append(("비수기 · 기간 평균 월평균 입도객 4계절 순위: " + ", ".join(f"{x} {round(v):,}명" for v, x in rank), "four"))
    cy = [y for y in range(2020, 2027) if p[0] <= f"{y}-01" and f"{y}-12" <= p[1]]   # 1~12월이 다 기간 안인 해만
    if cy:
        op = offpeak(conn, visitor_type="전체", start_year=cy[0], end_year=cy[-1])
        oy = [x for x in op["years"] if not x["is_partial"]]
        if len(oy) > 1:
            f.append((f"비수기 · 비수기 깊이(가장 붐비는 달 ÷ 가장 한산한 달): {oy[0]['year']} {oy[0]['peak_low_ratio']}배 → {oy[-1]['year']} {oy[-1]['peak_low_ratio']}배", "peak"))
        elif oy:
            f.append((f"비수기 · 비수기 깊이(가장 붐비는 달 ÷ 가장 한산한 달): {oy[0]['year']} {oy[0]['peak_low_ratio']}배", "peak"))
    ms = defaultdict(lambda: [0, 0])
    for r in rows:
        y, m = int(r["year_month"][:4]), int(r["year_month"][5:])
        if season_of(m) == s:
            ms[m][0] += r["domestic_visitors"] + r["foreign_visitors"]; ms[m][1] += 1   # 달 수 → 월평균
    if ms:
        f.append((f"홍보 시기 참고 · {s} 달별 월평균 입도객(기간 평균): " + ", ".join(f"{m}월 {round(v / d):,}명" for m, (v, d) in ms.items()), "month"))
    try:
        wi = weather_impact(conn, season=s, visitor_type="전체", start=start, end=end)
        cs = [c for c in wi["conditions"] if c["months"] >= 3]
    except HTTPException:
        cs = []
    if cs:
        f.append((f"날씨 대응 · {s} 날씨가 나쁜 달 입도객(같은 달 다른 해 평균 대비, 코로나 달 제외): " + ", ".join(f"{c['label']} {c['months']}달 {c['vs_expected_pct']:+.1f}%" for c in cs), "weather"))
    wc = _wx_corr(conn, rows, p)
    if wc:
        f.append(("날씨 대응 · 달마다 입도객 × 날씨 상관 r(기간 안 " + str(wc["n"]) + "달, 그대로 / 같은 달끼리 비교해 계절 효과 뺀 값): "
                  + ", ".join(f"{lab_} {wc[k][0]:+.2f} / " + (f"{wc[k][1]:+.2f}" if wc[k][1] is not None else "계산 불가")
                              for k, lab_ in [("temp", "평균기온"), ("rain", "강수량"), ("rain_days", "비 온 날")] if wc.get(k) and wc[k][0] is not None), "wxcorr"))
    w = season_weather(conn, p).get(s)
    if w:
        f.append((f"{s} 날씨(기간 평균): 평균기온 {w['temp']}℃, 월 강수량 {w['rain']}mm, 비 온 날 월 {w['rain_days']}일", "info"))
    return f, {"first": a, "last": b, "weather_months": cs,
               "compare": {"base": a["season_year"], "now": b["season_year"], "label": "코로나 기간 포함(" + ", ".join(covid) + ")" if covid else ""} if a is not b else None}


def _where_facts(conn, s: str, start: str | None, end: str | None) -> tuple[list[tuple[str, str]], dict]:
    """어디 감나 한 계절 → [(근거 문장, 그래프 키)] · Q7 지역 관심 · Q9 홍보 소재 · 실제 동선·소비 · Q12 날씨별 유형"""
    p = period(start, end)
    W = where_data(conn, [s], p)
    ys = W["span"][s]
    f: list[tuple[str, str]] = []
    data: dict[str, Any] = {"top": W["top"][s][:5], "lift": W["lift"][s][:3]}
    try:
        rc = region_change(conn, season=s, limit=3, start=start, end=end)
        f.append((f"지역 관심 · 읍면동 검색 비중 변화({ys[0]}→{ys[-1]} {s}): 늘어난 곳 " + (", ".join(f"{x['region_name']} {x['change_pp']:+.1f}%p" for x in rc["rising"]) or "없음")
                  + " / 줄어든 곳 " + (", ".join(f"{x['region_name']} {x['change_pp']:+.1f}%p" for x in rc["falling"]) or "없음"), "region"))
        f.append((f"지역 관심 · 상위 3개 읍면동 검색 쏠림: {rc['top3_share_pct']['base']}% → {rc['top3_share_pct']['recent']}%", "region"))
    except HTTPException:
        pass
    f.append((f"홍보 소재 · {s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수, 홍보 소재 후보): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in W["lift"][s][:3]), "lift"))
    f.append((f"홍보 소재 · {s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['region']}·{x['kind']})" for x in W["top"][s][:5]), "top"))
    ks = {x["sy"]: x for x in W["kind_share"] if x["season"] == s and x["sy"] in ys}
    if len(ks) > 1:
        k0, k1 = ks[ys[0]], ks[ys[-1]]
        f.append((f"홍보 소재 · {s} 관광지 유형 검색 비중 {ys[0]} → {ys[-1]}: " + ", ".join(f"{k} {k0[k]:.1f}→{k1[k]:.1f}%" for k in KINDS[:4]), "kind"))
    age = W["by_age"][s]
    if any(age.get(a) for a in AGES):
        f.append((f"홍보 대상 참고 · {s} 연령대별 검색 1위: " + ", ".join(f"{a} {age[a][0]}" for a in AGES if age.get(a)), "age"))
    try:
        cs = center_spots(conn, season=s, limit=5, start=start, end=end)["seasons"][s]
        if cs["top"]:
            f.append((f"실제 동선 · {s} 중심 관광지(내비게이션 동선의 중심, 방문객 수 아님) Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in cs["top"])
                      + (f" / {cs['span'][0]}→{cs['span'][1]} 순위가 오른 곳: " + ", ".join(f"{x['name']} {x['first_rank']}→{x['last_rank']}위" for x in cs["rising"][:3])
                         if cs["rising"] else ""), "center"))
            data["center_spots"] = cs["top"]
    except HTTPException:
        pass
    try:
        cr = card_region(conn, season=s, limit=5, start=start, end=end)["seasons"][s]
    except HTTPException:
        cr = {"top": []}
    if cr["top"]:
        top = [x for x in cr["regions"] if not x["is_airport"]][:3]
        f.append((f"실제 소비 · {s} 관광객 카드 매출 상위 지역(공항 용담2동 제외, 계절 평균): " + ", ".join(f"{x['region_name']} {x['sales_eok']:,.0f}억 원(주 업종 {x['main_industry']} {x['main_industry_pct']}%)" for x in top), "card"))
        rk = [x for x in cr["regions"] if x["search_rank"] and not x["is_airport"]]
        hid = max(rk, key=lambda x: x["gap"], default=None)
        low = min(rk, key=lambda x: x["gap"], default=None)
        if hid and low and hid["gap"] > 0 > low["gap"]:
            f.append((f"관심 vs 소비: {hid['region_name']}은 검색 {hid['search_rank']}위·카드 {hid['rank']}위(관심보다 돈을 더 씀), "
                      f"{low['region_name']}은 검색 {low['search_rank']}위·카드 {low['rank']}위(관심보다 돈을 덜 씀)", "gap"))
        data["card"] = top
    try:
        wk = weather_kind(conn, weather="avg_temp_c", age_group="전체", start=start, end=end)
        f.append((f"날씨 대응 · 날씨별 유형(12개월 평균): {wk['summary']}", "wkind"))
    except HTTPException:
        pass
    return f, data


def season_insight(conn, tab: str, season: str, question: str | None, start: str | None, end: str | None, preview: bool) -> dict:
    s0 = SEASON_KEYS.get(season, season)
    if s0 not in ("전체", *SEASONS):
        raise HTTPException(422, "season 은 봄·여름·가을·겨울·전체 (또는 spring·summer·autumn·winter) 중 하나로 주세요.")
    p = period(start, end)
    q = (question or "").strip()
    head = (f"분석 기간: {p[0]} ~ {p[1]}, 월별 자료만, 계절은 3개월 단위(겨울 = 12월이 속한 해, 2024 겨울 = 2024.12~2025.02), "
            f"기간 밖 달은 계산·비교에 넣지 않음, 코로나 = 2020-01~2023-12")
    data: dict[str, Any] = {}
    if s0 != "전체":   # 한 계절: 화면과 같은 집계값
        pairs, data = (_when_facts if tab == "when" else _where_facts)(conn, s0, start, end)
    elif tab == "when":   # 4계절 한눈에: 계절마다 한 줄 (기간 평균 + 처음 → 끝)
        mrows = monthly_rows(conn, p)
        summ, agg = season_summary(mrows), _season_agg(mrows)
        mv = lambda r: agg[(r["season_year"], r["season"])]["v"] / agg[(r["season_year"], r["season"])]["n"]  # noqa: E731  월평균
        pairs = []
        for s in SEASONS:
            rs = [r for r in summ if r["season"] == s and r["season_year"] in recent_years(s, p)]
            if not rs:
                pairs.append((f"{s}: 고른 기간 안에 자료 없음", "four")); continue
            a, b = rs[0], rs[-1]
            pairs.append((f"{s}: 기간 평균 월 {round(st.mean(mv(r) for r in rs)):,}명"
                          + (f", {a['season_year']} → {b['season_year']} {pct(mv(b), mv(a)):+.1f}%" if a is not b else ", 기간 안에 한 번뿐")
                          + f", 외국인 비중 {b['foreign_pct']}%", "four"))
            data[s] = {"first": a, "last": b}
    else:
        W = where_data(conn, SEASONS, p)
        pairs = []
        for s in SEASONS:
            pairs.append((f"{s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in W["top"][s][:5]), "top"))
            pairs.append((f"{s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in W["lift"][s][:3]), "lift"))
            data[s] = {"top": W["top"][s][:5], "lift": W["lift"][s][:3]}
    facts = [head] + [t for t, _ in pairs]
    task = (f"담당자 질문: \"{q}\" — 아래 숫자로만 이 질문에 답하고, 관광 기관이 할 일 2개를 제안해." if q
            else SEASON_ROLE_TASK[tab].format(s=s0 if s0 != "전체" else "4계절"))
    prompt = build_season_prompt(task, facts, WHERE_CAUTION if tab == "where" else "")
    params = {"tab": tab, "season": s0, "question": q or None, "start": p[0], "end": p[1]}
    if preview:
        out = answer(f"season-{tab}", params, data, prompt, True)
    else:   # 원문에서 basis(AI가 쓴 근거 번호)를 따로 읽으려고 직접 부름
        text = ai_client.generate(prompt)
        out = {"topic": f"season-{tab}", "params": params, "data": data, "prompt": prompt,
               "result": ai_client.parse_ai_result(text), "is_mock": text.startswith("[MOCK]")}
        out["result"]["basis"] = [n for n in _basis(text) if 1 <= n <= len(pairs)]
    EV = EV_WHEN if tab == "when" else EV_WHERE
    out["facts"] = facts
    out["evidence"] = [{"n": n, "text": t, "chart": EV[k][0], "label": EV[k][1], "opt": None, "bars": None} for n, (t, k) in enumerate(pairs, 1)]
    out["period"] = {"start": p[0], "end": p[1], "label": f"{p[0].replace('-', '.')}~{p[1].replace('-', '.')}", "compare": data.get("compare")}
    return out


SeasonAnyParam = Annotated[str, Query(description="봄 | 여름 | 가을 | 겨울 | 전체 (spring·summer·autumn·winter 도 됨)")]
QuestionParam = Annotated[str | None, Query(max_length=200, description="담당자 질문 (선택, 200자 이내). 비우면 기본 해설")]
PreviewParam = Annotated[bool, Query(description="true 면 AI를 부르지 않고 근거 숫자(facts)와 프롬프트만")]
INSIGHT_DESC = ("화면과 같은 집계값만 숫자 요약(facts)으로 만들어 교육용 AI 서버에 보냅니다(원본 행 X). question 을 주면 그 질문에 답하게 합니다. "
                "응답 = { result: { summary, risks, actions, parsed, truncated }, is_mock, facts, prompt, data }. preview=true 면 AI 없이 facts·prompt 만.")


@router.get("/insight", response_model=Insight, summary="계절 AI 인사이트 · 질문 (언제 왐서·어디 감나, tab 으로 고름)", description=INSIGHT_DESC)
def insight(conn: Conn, tab: Annotated[Literal["when", "where"], Query(description="when = 언제 왐서, where = 어디 감나")] = "when",
            season: SeasonAnyParam = "전체", question: QuestionParam = None, start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    return season_insight(conn, tab, season, question, start, end, preview)


@router.get("/insight/when", response_model=Insight, summary="'언제 왐서' 질문 API (question · season)", description=INSIGHT_DESC)
def insight_when(conn: Conn, season: SeasonAnyParam = "전체", question: QuestionParam = None,
                 start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    return season_insight(conn, "when", season, question, start, end, preview)


@router.get("/insight/where", response_model=Insight, summary="'어디 감나' 질문 API (question · season)", description=INSIGHT_DESC)
def insight_where(conn: Conn, season: SeasonAnyParam = "전체", question: QuestionParam = None,
                  start: StartParam = None, end: EndParam = None, preview: PreviewParam = False):
    return season_insight(conn, "where", season, question, start, end, preview)
