"""계절별 관광 추이 API (담당: 최글라라 · 대시보드 '언제 오나' · '어디 가나'). 명세: docs/04_API_명세.md

공통 규칙
- 기간 2018-01 ~ 2026-10. 계절 = 3~5 / 6~8 / 9~11 / 12~2, 겨울은 12월이 속한 해(계절연도 season_year, 2024.12~2025.02 = 2024 겨울, 김경철 계절 API와 같은 기준)
- 계절 비교는 1일 평균(per_day). 최근 = 2023~2025, 코로나 = 2020-02 ~ 2022-12
- season 파라미터: 전체 | 봄 | 여름 | 가을 | 겨울 (전체면 4계절 모두)

흐름: 팀 DB 조회 → 계절 집계 → JSON. /insight 는 집계값만 프롬프트에 넣어 교육용 AI 서버를 부름.
"""
import re
import statistics as st
from collections import defaultdict
from typing import Annotated, Any, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.db import get_conn
from app import ai_client
from app.routers.insights import Insight, answer

router = APIRouter(prefix="/api/season", tags=["계절별 관광 추이"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
SeasonParam = Annotated[Literal["전체", "봄", "여름", "가을", "겨울"], Query(description="전체 | 봄 | 여름 | 가을 | 겨울")]

SEASONS = ["봄", "여름", "가을", "겨울"]
START, END = "2018-01", "2026-10"
RECENT = (2023, 2025)
PERIODS = ["코로나 전", "코로나", "회복기"]  # 계절마다 period_of 로 나눔 (2019 겨울 ~ 2022 가을 = 코로나)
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


# 비교 기준 = 코로나 전 마지막 같은 계절. 봄·여름·가을은 2019,
# 겨울은 2018 (2019 겨울 = 2019.12~2020.02 에 코로나 시작 2020-02 가 섞여서)
BASE_YEAR = 2019


def base_sy(s: str) -> int:
    return BASE_YEAR - 1 if s == "겨울" else BASE_YEAR


def season_months(sy: int, s: str) -> list[str]:
    start = {"봄": 3, "여름": 6, "가을": 9, "겨울": 12}[s]
    return [f"{sy + (start + i - 1) // 12}-{(start + i - 1) % 12 + 1:02d}" for i in range(3)]


def period_of(sy: int, s: str) -> str:
    """계절 하나가 코로나 전 · 코로나 · 회복기 중 어디인지 (코로나 달이 하나라도 있으면 코로나)."""
    ms = season_months(sy, s)
    return "코로나" if any(is_covid(m) for m in ms) else "코로나 전" if ms[-1] < "2020-02" else "회복기"


def is_covid(ym: str) -> bool:
    return "2020-02" <= ym <= "2022-12"


def kind_of(name: str) -> str:
    return next((k for k, p in KIND_RULES if re.search(p, name)), "기타")


def pct(a: float | None, b: float | None) -> float | None:
    return round(100 * (a / b - 1), 1) if a is not None and b else None


def pick(season: str) -> list[str]:
    return SEASONS if season == "전체" else [season]


# ---------------------------------------------------------------------------
# 집계 (언제 오나)
# ---------------------------------------------------------------------------
def monthly_rows(conn) -> list[dict]:
    return conn.execute(
        """SELECT year_month, domestic_visitors, foreign_visitors, days_in_month FROM visitor_island_monthly
           WHERE year_month BETWEEN '2017-12' AND %(end)s ORDER BY 1""",
        {"end": END},
    ).fetchall()


def season_summary(rows: list[dict]) -> list[dict]:
    """계절연도 × 계절 요약 (팀 공통 필드 이름)."""
    agg: dict[tuple, dict] = {}
    for r in rows:
        y, m = int(r["year_month"][:4]), int(r["year_month"][5:])
        k = (season_year(y, m), season_of(m))
        o = agg.setdefault(k, {"v": 0, "f": 0, "d": 0, "n": 0})
        o["v"] += r["domestic_visitors"] + r["foreign_visitors"]; o["f"] += r["foreign_visitors"]; o["d"] += r["days_in_month"]; o["n"] += 1
    full_years = {sy for sy in {k[0] for k in agg} if all(agg.get((sy, s), {}).get("n") == 3 for s in SEASONS)}
    out = []
    for (sy, s), o in sorted(agg.items(), key=lambda x: (x[0][0], SEASONS.index(x[0][1]))):
        if sy < 2018:
            continue
        per_day = o["v"] / o["d"]
        prev, base = agg.get((sy - 1, s)), agg.get((base_sy(s), s))
        year_total = sum(agg[(sy, x)]["v"] for x in SEASONS) if sy in full_years else None
        out.append({
            "season_year": sy, "season": s, "per_day": round(per_day),
            "foreign_pct": round(100 * o["f"] / o["v"], 1),
            "share_pct": round(100 * o["v"] / year_total, 1) if year_total else None,
            "vs_prev_pct": pct(per_day, prev["v"] / prev["d"]) if prev and prev["n"] == 3 else None,
            "vs_2019_pct": pct(per_day, base["v"] / base["d"]) if base else None,
            "is_partial": o["n"] < 3,
        })
    return out


def weekday_index(conn) -> dict[str, list[int]]:
    wk: dict[str, dict[int, list]] = defaultdict(lambda: defaultdict(list))
    for r in conn.execute(
        "SELECT visit_date d, total_visitors v FROM visitor_island_daily WHERE visit_date BETWEEN '2017-12-01' AND '2026-10-31'"
    ):
        if not is_covid(r["d"].isoformat()[:7]):
            wk[season_of(r["d"].month)][r["d"].weekday()].append(r["v"])
    return {s: [round(100 * st.mean(g[w]) / st.mean([x for v in g.values() for x in v])) for w in range(7)] for s, g in wk.items()}


def season_weather(conn) -> dict[str, dict]:
    wea: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in conn.execute(
        """SELECT year_month ym, avg(avg_temp_c) t, avg(rain_mm) rn, avg(rain_days) rd FROM weather_station_monthly
           WHERE year_month BETWEEN '2017-12' AND %(end)s GROUP BY 1""",
        {"end": END},
    ):
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        if RECENT[0] <= season_year(y, m) <= RECENT[1]:
            for k, v in [("temp", r["t"]), ("rain", r["rn"]), ("rain_days", r["rd"])]:
                wea[season_of(m)][k].append(float(v))
    return {s: {"temp": round(st.mean(d["temp"]), 1), "rain": round(st.mean(d["rain"])), "rain_days": round(st.mean(d["rain_days"]), 1)} for s, d in wea.items()}


def period_per_day(rows: list[dict]) -> dict[str, list[dict]]:
    res = {}
    for s in SEASONS:
        lst = []
        for name in PERIODS:
            xs = [r for r in rows if season_of(int(r["year_month"][5:])) == s
                  and period_of(season_year(int(r["year_month"][:4]), int(r["year_month"][5:])), s) == name and r["year_month"] >= START]
            v = sum(r["domestic_visitors"] + r["foreign_visitors"] for r in xs); d = sum(r["days_in_month"] for r in xs)
            lst.append({"period": name, "per_day": round(v / d) if d else None})
        res[s] = lst
    return res


# ---------------------------------------------------------------------------
# 집계 (어디 가나)
# ---------------------------------------------------------------------------
def spot_agg(conn, region_name: str | None = None):
    rows = conn.execute(
        """SELECT p.year_month ym, d.year y, d.month m, p.age_group age, p.spot_name name, p.region_name region, p.search_count n
           FROM popular_spot_monthly p JOIN dim_month d USING (year_month)
           WHERE p.year_month BETWEEN %(start)s AND %(end)s""",
        {"start": START, "end": END},
    ).fetchall()
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    months: dict[tuple, set] = defaultdict(set)
    region_of: dict[str, str] = {}
    for r in rows:
        sy, s = season_year(r["y"], r["m"]), season_of(r["m"])
        agg[(sy, s, r["age"])][r["name"]] += r["n"]
        months[(sy, s)].add(r["ym"])
        region_of[r["name"]] = r["region"] or "-"
    return agg, months, region_of


# 어디 가나 비교 구간 = 언제 오나와 같은 세 구간 (period_of). 3개월이 다 있는 계절만 씀
#   코로나 전: 봄·여름·가을 2018~2019, 겨울 2018 (2017 겨울은 2018-01·02 뿐, 2019 겨울은 코로나)
#   회복기  : 2023 봄 ~ 자료가 3개월 다 있는 마지막 계절 (2026-10 기준 2026 여름, 2025 겨울)
# 구간마다 계절 수가 달라서 검색 수는 '계절 1개 평균'으로 비교함
def period_years(months: dict, s: str, period: str) -> list[int]:
    return [sy for sy in range(2017, 2027) if len(months.get((sy, s), ())) == 3 and period_of(sy, s) == period]


def period_label(years: list[int]) -> str:
    return "-" if not years else str(years[0]) if len(years) == 1 else f"{years[0]}~{years[-1]}"


def period_avg(agg, years: list[int], s: str, age: str = "전체") -> dict[str, float]:
    """그 구간 그 계절의 검색 수를 계절 1개 평균으로."""
    t: dict[str, float] = defaultdict(float)
    for sy in years:
        for n, v in agg[(sy, s, age)].items():
            t[n] += v / len(years)
    return t


def recent_sum(agg, s: str, age: str = "전체", months: dict | None = None) -> dict[str, float]:
    """회복기 그 계절 검색 수 (계절 1개 평균)."""
    return period_avg(agg, period_years(months, s, "회복기"), s, age)


def pre_sum(agg, s: str, age: str = "전체", months: dict | None = None) -> dict[str, float]:
    """코로나 전 그 계절 검색 수 (계절 1개 평균)."""
    return period_avg(agg, period_years(months, s, "코로나 전"), s, age)


def ranks(d: dict[str, float]) -> dict[str, int]:
    return {n: i + 1 for i, (n, _) in enumerate(sorted(d.items(), key=lambda x: -x[1]))}


def where_data(conn, seasons: list[str]) -> dict[str, Any]:
    agg, months, region_of = spot_agg(conn)
    kinds = {n: kind_of(n) for n in region_of}
    W: dict[str, Any] = {"kinds": KINDS}
    W["top"] = {s: [{"name": n, "n": round(v), "region": region_of[n], "kind": kinds[n]}
                    for n, v in sorted(recent_sum(agg, s, months=months).items(), key=lambda x: -x[1])[:10]] for s in seasons}
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in recent_sum(agg, s, months=months).items():
            allt[n] += v
    top60 = [n for n, _ in sorted(allt.items(), key=lambda x: -x[1])[:60]]
    tot_all = sum(allt[n] for n in top60)
    W["lift"] = {}
    for s in seasons:
        rs = recent_sum(agg, s, months=months); ts = sum(rs.get(n, 0) for n in top60)
        lst = [{"name": n, "lift": round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2), "region": region_of[n], "kind": kinds[n]} for n in top60 if rs.get(n, 0) > 0]
        W["lift"][s] = sorted(lst, key=lambda x: -x["lift"])[:6]
    W["by_age"] = {s: {a: [n for n, _ in sorted(recent_sum(agg, s, a, months).items(), key=lambda x: -x[1])[:3]] for a in AGES} for s in seasons}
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
        for sy in range(2018, 2027):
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

    W["region"] = {s: {"recent": region_share(s, period_years(months, s, "회복기")), "pre": region_share(s, period_years(months, s, "코로나 전"))} for s in seasons}
    # 코로나 전(2018~19, 겨울 2018) 그 계절 순위 · 구간 연도 (화면 '코로나 전 순위' 칸)
    W["rank_pre"] = {s: {x["name"]: r for x in W["top"][s] if (r := ranks(pre_sum(agg, s, months=months)).get(x["name"]))} for s in seasons}
    W["periods"] = {s: {p: period_years(months, s, p) for p in PERIODS} for s in SEASONS}
    W["spot_xy"] = {r["spot_name"]: [round(float(r["lat"]), 5), round(float(r["lon"]), 5)]
                    for r in conn.execute("SELECT spot_name, lat, lon FROM popular_spot WHERE lat IS NOT NULL")}
    W["towns"] = {}
    for r in conn.execute(
        """SELECT region_name n, avg(lat) la, avg(lon) lo FROM visitjeju_place
           WHERE region_name ~ '(읍|면)$' AND lat IS NOT NULL GROUP BY 1 HAVING count(*) >= 10"""
    ):
        la, lo = float(r["la"]), float(r["lo"])
        W["towns"][r["n"]] = [round(la + (33.37 - la) * 0.12, 4), round(lo + (126.55 - lo) * 0.08, 4)]  # 지도 글자 위치 (중심 쪽으로 조금)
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
    vs_2019_pct: float | None
    is_partial: bool


class WhenResponse(BaseModel):
    season: str
    summary: list[SeasonRow]
    monthly: list[dict[str, Any]]
    weekday: dict[str, list[int]]
    weather: dict[str, dict[str, float]]
    periods: dict[str, list[dict[str, Any]]]
    recent: list[int]


class RegionSpot(BaseModel):
    name: str
    kind: str
    search: int
    rank_in_region: int


class RegionResponse(BaseModel):
    region_name: str
    sigungu: str | None
    coastal_type: str | None
    season: str
    search_share_pct: float | None
    search_share_2019_pct: float | None
    spots: list[RegionSpot]
    kind_share: dict[str, float]
    weather: dict[str, float | None]


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
@router.get("/summary", response_model=list[SeasonRow], summary="계절연도 × 계절 요약 (1일 평균·비중·전년/코로나 전 대비, vs_2019_pct 의 겨울은 2018 겨울 기준)")
def summary(conn: Conn, season: SeasonParam = "전체"):
    return [r for r in season_summary(monthly_rows(conn)) if season == "전체" or r["season"] == season]


@router.get(
    "/when",
    response_model=WhenResponse,
    summary="'언제 오나' 화면 데이터",
    description="월별 입도객(2017-12 ~ 2026-10, 겨울 계산용 12월 포함), 계절 요약, 요일 지수(코로나 제외), 최근 3년 계절 날씨, 코로나 3구간 1일 평균.",
)
def when(conn: Conn, season: SeasonParam = "전체"):
    rows = monthly_rows(conn)
    ss = pick(season)
    wk, wea, per = weekday_index(conn), season_weather(conn), period_per_day(rows)
    return {
        "season": season,
        "summary": [r for r in season_summary(rows) if r["season"] in ss],
        "monthly": [{"ym": r["year_month"], "dom": r["domestic_visitors"], "fgn": r["foreign_visitors"], "days": r["days_in_month"]} for r in rows],
        "weekday": {s: wk[s] for s in ss if s in wk},
        "weather": {s: wea[s] for s in ss if s in wea},
        "periods": {s: per[s] for s in ss},
        "recent": list(RECENT),
    }


@router.get(
    "/where",
    summary="'어디 가나' 화면 데이터",
    description="인기관광지 검색(연령 전체·연령대별 Top 30) 기준: 계절 Top 10, 계절 특화도(lift), 연령대별 Top 3, 유형 비중, 순위 변화, 읍면동 비중, 관광지 좌표. 검색 수 기준이며 방문객 수가 아님.",
)
def where(conn: Conn, season: SeasonParam = "전체") -> dict[str, Any]:
    return {"season": season, "recent": list(RECENT), **where_data(conn, pick(season))}


@router.get("/region", response_model=RegionResponse, summary="지도에서 고른 읍면동: 그 계절 인기 관광지·유형·날씨")
def region(
    conn: Conn,
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["애월읍"])],
    season: SeasonParam = "전체",
):
    info = conn.execute(
        "SELECT d.sigungu, m.coastal_type FROM dim_region d LEFT JOIN marine_region_coastal_type m USING (region_name) WHERE d.region_name = %(r)s",
        {"r": region_name},
    ).fetchone()
    if info is None:
        raise HTTPException(status_code=404, detail=f"'{region_name}' 은(는) 제주 읍면동 43곳에 없습니다.")
    agg, months_, region_of = spot_agg(conn)
    ss = pick(season)

    def total(years, only_region):  # years: 계절 → 계절연도 목록
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            for sy in years(s):
                for n, v in agg[(sy, s, "전체")].items():
                    if not only_region or region_of[n] == region_name:
                        t[n] += v
        return t

    recent = lambda s: period_years(months_, s, "회복기")  # noqa: E731
    base = lambda s: period_years(months_, s, "코로나 전")  # noqa: E731
    rec_all, rec_reg = total(recent, False), total(recent, True)
    pre_all, pre_reg = total(base, False), total(base, True)
    share = lambda part, whole: round(100 * sum(part.values()) / sum(whole.values()), 1) if sum(whole.values()) else None  # noqa: E731
    spots = sorted(rec_reg.items(), key=lambda x: -x[1])
    ks: dict[str, float] = defaultdict(float)
    for n, v in spots:
        ks[kind_of(n)] += v
    tot = sum(ks.values())
    months = [m for m in range(1, 13) if season_of(m) in ss]
    w = conn.execute(
        """SELECT avg(avg_temp_c) t, avg(rain_mm) rn FROM weather_region_monthly
           WHERE region_name = %(r)s AND month = ANY(%(ms)s) AND year BETWEEN %(y0)s AND %(y1)s""",
        {"r": region_name, "ms": months, "y0": 2023, "y1": 2026},
    ).fetchone()
    return {
        "region_name": region_name, "sigungu": info["sigungu"], "coastal_type": info["coastal_type"], "season": season,
        "search_share_pct": share(rec_reg, rec_all), "search_share_2019_pct": share(pre_reg, pre_all),
        "spots": [{"name": n, "kind": kind_of(n), "search": round(v), "rank_in_region": i + 1} for i, (n, v) in enumerate(spots[:8])],
        "kind_share": {k: round(100 * v / tot, 1) for k, v in ks.items()} if tot else {},
        "weather": {"avg_temp_c": round(float(w["t"]), 1) if w["t"] is not None else None, "rain_mm": round(float(w["rn"])) if w["rn"] is not None else None},
    }


# ---------------------------------------------------------------------------
# 기관 질문 API (v3 대시보드). 비교 기준 = 코로나 전 마지막 같은 계절 (base_sy: 겨울 2018, 나머지 2019)
# Q1 offpeak · Q2 recovery · Q7 region-change · Q9 spots · Q11 weather-impact · Q12 weather-kind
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
    description="달력 연도별 월 1일 평균 입도객의 최대·최소 달과 배수(peak_low_ratio), 겨울(그해 1·2·12월) 비중. 배수가 커질수록 성수기·비수기 차이가 큼. 2026은 1~10월만이라 is_partial.",
)
def offpeak(conn: Conn, visitor_type: VisitorParam = "전체",
            start_year: Annotated[int, Query(ge=2018, le=2026)] = 2018,
            end_year: Annotated[int, Query(ge=2018, le=2026)] = 2026) -> dict[str, Any]:
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    rows = monthly_rows(conn)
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
    base = next((x for x in years if x["year"] == BASE_YEAR), None)
    latest = full_years[-1] if full_years else None
    return {
        "params": {"visitor_type": visitor_type, "start_year": start_year, "end_year": end_year, "base_year": BASE_YEAR},
        "years": years, "base": base, "latest": latest,
        "ratio_change": round(latest["peak_low_ratio"] - base["peak_low_ratio"], 2) if base and latest else None,
        "note": "달력 연도 기준(1~12월), 월 1일 평균 입도객. 2020~2022는 코로나 구간",
    }


@router.get(
    "/recovery",
    summary="Q2 코로나 전 대비 계절별 회복률",
    description="계절마다 가장 최근의 완전한 계절(3개월 모두)의 1일 평균을 코로나 전 마지막 같은 계절(base_season_year: 봄·여름·가을 2019, 겨울 2018)과 비교. recovery_pct 100 = 코로나 전 수준.",
)
def recovery(conn: Conn, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체") -> dict[str, Any]:
    rows = monthly_rows(conn)
    sea = season_totals(rows, visitor_type)
    pdv = lambda k: sea[k]["v"] / sea[k]["d"]  # noqa: E731
    out = []
    for s in pick(season):
        keys = sorted(k for k in sea if k[1] == s and k[0] >= 2018)
        full = [k for k in keys if sea[k]["n"] == 3]
        last, prev, base = full[-1], (full[-1][0] - 1, s), (base_sy(s), s)
        out.append({
            "season": s, "latest_season_year": last[0], "base_season_year": base[0], "per_day": round(pdv(last)), "base_per_day": round(pdv(base)),
            "recovery_pct": round(100 * pdv(last) / pdv(base), 1),
            "vs_prev_pct": pct(pdv(last), pdv(prev)) if prev in sea and sea[prev]["n"] == 3 else None,
            "series": [{"season_year": k[0], "per_day": round(pdv(k)), "recovery_pct": round(100 * pdv(k) / pdv(base), 1), "is_partial": sea[k]["n"] < 3} for k in keys],
        })
    out.sort(key=lambda x: x["recovery_pct"])
    return {"params": {"season": season, "visitor_type": visitor_type, "base_year": BASE_YEAR}, "seasons": out,
            "slowest": out[0]["season"], "note": "1일 평균 입도객 기준. 겨울 = 12월이 속한 해(2024 겨울 = 2024.12~2025.02), 겨울 비교 기준은 2018 겨울"}


@router.get(
    "/region-change",
    summary="Q7 관심이 늘어난·줄어든 지역 (읍면동 검색 비중, 코로나 전 2018~19 → 회복기 2023~26)",
    description="인기관광지 검색 수를 읍면동별로 합쳐 제주 전체 중 비중(%)을 내고, 코로나 전(봄·여름·가을 2018~2019, 겨울 2018)과 회복기(2023 ~ 3개월이 다 있는 마지막 계절)를 비교. 계절 1개 평균으로 더해 구간 길이 차이를 없앰. 상위 3개 지역 비중으로 쏠림 정도도 함께.",
)
def region_change(conn: Conn, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=31)] = 5) -> dict[str, Any]:
    agg, months, region_of = spot_agg(conn)
    ss = pick(season)

    def share(years):  # years: 계절 → 계절연도 목록. 계절 1개 평균으로 더해 구간 길이 차이를 없앰
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            ys = years(s)
            for y in ys:
                for n, v in agg[(y, s, "전체")].items():
                    if region_of[n] != "-":
                        t[region_of[n]] += v / len(ys)
        tot = sum(t.values())
        return {k: 100 * v / tot for k, v in t.items()} if tot else {}

    b, r = share(lambda s: period_years(months, s, "코로나 전")), share(lambda s: period_years(months, s, "회복기"))
    items = sorted(({"region_name": k, "share_pct": round(r.get(k, 0), 1), "base_share_pct": round(b.get(k, 0), 1),
                     "change_pp": round(r.get(k, 0) - b.get(k, 0), 1)} for k in set(b) | set(r)), key=lambda x: -x["change_pp"])
    top3 = lambda d: round(sum(sorted(d.values(), reverse=True)[:3]), 1)  # noqa: E731
    return {
        "params": {"season": season, "limit": limit},
        "periods": {s: {p: period_years(months, s, p) for p in ("코로나 전", "회복기")} for s in ss},
        "top3_share_pct": {"base": top3(b), "recent": top3(r)},
        "rising": [x for x in items if x["change_pp"] > 0][:limit],
        "falling": sorted([x for x in items if x["change_pp"] < 0], key=lambda x: x["change_pp"])[:limit],
        "regions": sorted(items, key=lambda x: -x["share_pct"]),
        "note": SEARCH_NOTE,
    }


@router.get(
    "/spots",
    summary="Q9 계절마다 뜨는 관광지 (검색 Top + 계절 특화도)",
    description="회복기(2023~26) 그 계절 검색 Top (search = 계절 1개 평균). lift = 그 계절 검색 비중 ÷ 4계절 합계 비중 (그 연령대 4계절 합계 상위 60곳 기준). rank_2019 = 코로나 전(이름은 그대로, 값은 2018~19 · 겨울 2018 평균) 같은 계절 순위, is_new = 그때는 Top limit 밖.",
)
def spots(conn: Conn, season: SeasonParam = "전체", age_group: AgeParam = "전체",
          limit: Annotated[int, Query(ge=1, le=30)] = 10) -> dict[str, Any]:
    agg, months, region_of = spot_agg(conn)
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in recent_sum(agg, s, age_group, months).items():
            allt[n] += v
    top60 = set(sorted(allt, key=lambda n: -allt[n])[:60])
    tot_all = sum(allt[n] for n in top60)
    res = {}
    for s in pick(season):
        rs = recent_sum(agg, s, age_group, months)
        ts = sum(rs.get(n, 0) for n in top60)
        r19 = ranks(pre_sum(agg, s, age_group, months))

        def row(n, v):
            lift = round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2) if n in top60 and ts else None
            return {"name": n, "region_name": region_of[n], "kind": kind_of(n), "search": round(v), "lift": lift,
                    "rank_2019": r19.get(n), "is_new": r19.get(n) is None or r19[n] > limit}

        top = [row(n, v) for n, v in sorted(rs.items(), key=lambda x: -x[1])[:limit]]
        rising = sorted((row(n, rs[n]) for n in top60 if rs.get(n, 0) > 0), key=lambda x: -(x["lift"] or 0))[:6]
        res[s] = {"top": top, "seasonal": rising, "periods": {p: period_years(months, s, p) for p in ("코로나 전", "회복기")}}
    return {"params": {"season": season, "age_group": age_group, "limit": limit},
            "seasons": res, "note": SEARCH_NOTE + ". 관광지 유형(kind)은 이름으로 나눈 임시 분류"}


DATALAB_NOTE = ("한국관광 데이터랩 지역별 관광 현황 › 인기관광지. 인기관광지 = 모바일 내비게이션 목적지 검색 수(월별 Top 100, 공항·항구 등 교통시설 뺌), "
                "입장객 = 주요 유료관광지점 실제 입장객(문화체육관광부 집계). 코로나 전 2018~19(겨울 2018) → 회복기 2023~, 3개월이 다 있는 계절만, 계절 1개 평균")


def datalab_rows(conn, sql: str) -> list[dict]:
    try:
        return conn.execute(sql).fetchall()
    except psycopg.errors.UndefinedTable as e:
        raise HTTPException(503, "데이터랩 인기관광지 표가 아직 없습니다 (python etl/load_datalab_popular.py)") from e


def season_agg(rows: list[dict], key: str) -> tuple[dict, dict]:
    """월별 행 → (계절연도, 계절, key 값)별 {이름: 합계}, 그 칸의 달 목록."""
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    months: dict[tuple, set] = defaultdict(set)
    for r in rows:
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        k = (season_year(y, m), season_of(m), r[key])
        agg[k][r["n"]] += r["v"]
        months[k].add(r["ym"])
    return agg, months


def by_period(agg: dict, months: dict, s: str, kind: str, period: str) -> tuple[dict[str, float], list[int]]:
    ys = [sy for sy in range(2017, 2027) if len(months.get((sy, s, kind), ())) == 3 and period_of(sy, s) == period]
    t: dict[str, float] = defaultdict(float)
    for sy in ys:
        for n, v in agg[(sy, s, kind)].items():
            t[n] += v / len(ys)
    return t, ys


@router.get(
    "/datalab-spots",
    summary="Q9-2 외지인·현지인이 찾는 곳과 유료관광지 실제 입장객 (데이터랩, 2018~2026)",
    description="데이터랩 인기관광지(내비게이션 검색 Top 100, 전체·현지인·외지인)와 주요 유료관광지점 입장객(전체·내국인·외국인)을 "
                "코로나 전(봄·여름·가을 2018~19, 겨울 2018)과 회복기(2023~, 3개월이 다 있는 계절)로 비교. 값은 계절 1개 평균. "
                "yearly = 계절연도별 그 계절 입장객 합계(입장객을 보고한 관광지 수가 해마다 달라 n_places 를 같이 봄).",
)
def datalab_spots(conn: Conn, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=30)] = 10) -> dict[str, Any]:
    nav, nav_m = season_agg(datalab_rows(conn, """SELECT year_month ym, visitor_type vt, spot_name n, search_count v
        FROM datalab_popular_spot_monthly WHERE coalesce(category, '') <> '교통시설'"""), "vt")
    paid, paid_m = season_agg(datalab_rows(conn, """SELECT year_month ym, visitor_type vt, attraction_name n, visitors v
        FROM datalab_paid_attraction_monthly"""), "vt")
    res = {}
    for s in pick(season):
        spots, periods = {}, {}
        for vt in ("전체", "외지인", "현지인"):
            rec, ry = by_period(nav, nav_m, s, vt, "회복기")
            pre, py = by_period(nav, nav_m, s, vt, "코로나 전")
            rp = ranks(pre)
            spots[vt] = [{"name": n, "search": round(v), "rank_pre": rp.get(n), "is_new": rp.get(n) is None or rp[n] > limit}
                         for n, v in sorted(rec.items(), key=lambda x: -x[1])[:limit]]
            periods[vt] = {"코로나 전": py, "회복기": ry}
        # 외지인 Top 에 있고 현지인 Top 엔 없는 곳 (관광객이 주로 찾는 곳)
        loc = {x["name"] for x in spots["현지인"]}
        spots["외지인만"] = [x["name"] for x in spots["외지인"] if x["name"] not in loc]
        att = {}
        for vt in ("전체", "내국인", "외국인"):
            rec, ry = by_period(paid, paid_m, s, vt, "회복기")
            pre, py = by_period(paid, paid_m, s, vt, "코로나 전")
            both = [n for n in rec if pre.get(n)]
            items = [{"name": n, "visitors": round(rec[n]), "visitors_pre": round(pre[n]), "change_pct": pct(rec[n], pre[n])} for n in both]
            yearly = []
            for sy in range(2017, 2027):
                k = (sy, s, vt)
                if k in paid:
                    yearly.append({"season_year": sy, "visitors": round(sum(paid[k].values())), "n_places": len(paid[k]),
                                   "months": len(paid_m[k]), "period": period_of(sy, s)})
            att[vt] = {
                "top": sorted(items, key=lambda x: -x["visitors"])[:limit],
                "rising": sorted((x for x in items if x["visitors"] >= 3000), key=lambda x: -(x["change_pct"] or 0))[:5],
                "falling": sorted((x for x in items if x["visitors_pre"] >= 3000), key=lambda x: x["change_pct"] or 0)[:5],
                "total_both_pct": pct(sum(rec[n] for n in both), sum(pre[n] for n in both)),
                "n_both": len(both), "yearly": yearly, "periods": {"코로나 전": py, "회복기": ry},
            }
        res[s] = {"spots": spots, "periods": periods, "attractions": att}
    return {"params": {"season": season, "limit": limit}, "seasons": res,
            "note": DATALAB_NOTE + ". total_both_pct = 두 구간 모두 입장객이 있는 관광지만 더해 비교(보고 관광지 수 변화 영향 제거)"}


WEATHER_CONDITIONS = {
    # 이름: (설명, 날씨 값 키, 기준) — 제주 관측소 4곳 평균 강수·최고기온, 4곳 중 최대 순간풍속
    "rain": ("비 온 날 (강수 1mm 이상)", "rain", 1),
    "heavy_rain": ("많은 비 (강수 30mm 이상)", "rain", 30),
    "strong_wind": ("강풍 (최대 순간풍속 20m/s 이상)", "gust", 20),
    "heat": ("폭염 (최고기온 33℃ 이상)", "tmax", 33),
}


@router.get(
    "/weather-impact",
    summary="Q11 어떤 날씨에 관광객이 얼마나 빠지나",
    description="그날 입도객을 '같은 연·월·요일 평균'(기대값)과 비교. 날씨는 제주 관측소 4곳 평균(순간풍속은 4곳 중 최대). 코로나 구간(2020-02 ~ 2022-12)과 빈칸을 채운 날은 뺌. 기간 2018-01-01 ~ 2026-10-31.",
)
def weather_impact(conn: Conn, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체") -> dict[str, Any]:
    wd = {r["d"]: r for r in conn.execute(
        """SELECT obs_date d, avg(rain_mm) rain, max(max_gust_ms) gust, avg(max_temp_c) tmax FROM weather_station_daily
           WHERE obs_date BETWEEN '2018-01-01' AND '2026-10-31' GROUP BY 1""")}
    days = [r for r in conn.execute(
        """SELECT visit_date d, domestic_visitors, foreign_visitors FROM visitor_island_daily
           WHERE visit_date BETWEEN '2018-01-01' AND '2026-10-31' AND NOT coalesce(is_interpolated, false)""")
        if not is_covid(r["d"].isoformat()[:7]) and r["d"] in wd]
    cell: dict[tuple, list] = defaultdict(list)
    for r in days:
        cell[(r["d"].year, r["d"].month, r["d"].weekday())].append(visitors_of(r, visitor_type))
    base = {k: st.mean(v) for k, v in cell.items()}
    ss = pick(season)
    sel = [r for r in days if season_of(r["d"].month) in ss]
    out = []
    for name, (label, key, th) in WEATHER_CONDITIONS.items():
        hit, miss = [], []
        for r in sel:
            b = base[(r["d"].year, r["d"].month, r["d"].weekday())]
            if not b:
                continue
            dev = 100 * (visitors_of(r, visitor_type) / b - 1)
            v = wd[r["d"]][key]
            (hit if v is not None and float(v) >= th else miss).append(dev)
        out.append({
            "condition": name, "label": label, "days": len(hit),
            "vs_expected_pct": round(st.mean(hit), 1) if hit else None,
            "others_vs_expected_pct": round(st.mean(miss), 1) if miss else None,
            "difference_pct": round(st.mean(hit) - st.mean(miss), 1) if hit and miss else None,
        })
    return {"params": {"season": season, "visitor_type": visitor_type}, "total_days": len(sel), "conditions": out,
            "note": "같은 연·월·요일 평균 대비 %. 날이 적은 조건(days 10일 미만)은 참고만. 공휴일 효과는 빠지지 않음"}


WEATHER_KIND_METRIC = {"avg_temp_c": ("평균기온", "℃", 5), "rain_mm": ("월 강수량", "mm", 100), "max_gust_ms": ("최대 순간풍속", "m/s", 5)}


@router.get(
    "/weather-kind",
    summary="Q12 날씨에 따라 찾는 관광지 유형이 바뀌나",
    description="월별 날씨(제주 관측소 4곳 평균)와 관광지 유형별 검색 비중(코로나 제외 2018~2026). r_season = 12개월 평균끼리 상관(계절 패턴), r_dev = 같은 달 평균 대비 편차끼리 상관(계절 효과를 뺀 값). per_step_pp = 날씨가 한 단계(step) 오를 때 비중이 몇 %p 달라지는지 (12개월 평균 기준 직선 기울기).",
)
def weather_kind(conn: Conn,
                 weather: Annotated[Literal["avg_temp_c", "rain_mm", "max_gust_ms"], Query(description="날씨 지표")] = "avg_temp_c",
                 age_group: AgeParam = "전체") -> dict[str, Any]:
    label, unit, step = WEATHER_KIND_METRIC[weather]
    wm = {r["ym"]: float(r["v"]) for r in conn.execute(
        f"SELECT year_month ym, avg({weather}) v FROM weather_station_monthly WHERE year_month BETWEEN %(s)s AND %(e)s GROUP BY 1",
        {"s": START, "e": END}) if r["v"] is not None}
    ks: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in conn.execute(
        "SELECT year_month ym, spot_name n, search_count c FROM popular_spot_monthly WHERE age_group = %(a)s AND year_month BETWEEN %(s)s AND %(e)s",
        {"a": age_group, "s": START, "e": END}):
        ks[r["ym"]][kind_of(r["n"])] += r["c"]
    yms = sorted(ym for ym in ks if ym in wm and not is_covid(ym))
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
        "params": {"weather": weather, "age_group": age_group}, "label": label, "unit": unit, "step": step,
        "months": list(range(1, 13)), "monthly_weather": [round(v, 1) for v in wprof], "n_months": len(yms), "kinds": res,
        "summary": f"{label}이 {step}{unit} 오를 때 {top['kind']} 검색 비중 {top['per_step_pp']:+.1f}%p (12개월 평균 기준)"
                   + ("" if top["r_dev"] is not None and abs(top["r_dev"]) >= 0.2 and (top["r_dev"] > 0) == (top["per_step_pp"] > 0)
                      else " · 다만 계절 효과를 빼면 관계가 약하거나 반대라, 날씨보다 계절(휴가철)이 겹친 결과로 봐야 함"),
        "note": "r_season 은 계절이 함께 움직인 결과가 섞여 있음. r_dev 가 0에 가까우면 날씨 자체보다 계절(방학·휴가) 영향일 수 있음. " + SEARCH_NOTE,
    }


SEASON_ROLE = "너는 제주 관광 데이터 분석가야. 계절에 따라 제주 관광(입도객, 찾는 관광지)이 어떻게 달라지는지 관광업계 실무자에게 쉽게 설명해."
SEASON_CAUTION = "주의: 2020-02 ~ 2022-12는 코로나 구간이라 수준이 낮다. 진행 중인 계절은 일부 달만 있다. 원인(방학·연휴·항공편·환율 등)은 단정하지 말고, 아래 숫자에 없는 내용은 지어내지 마."


def build_season_prompt(task: str, facts: list[str]) -> str:
    return "\n".join([SEASON_ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *[f"- {f}" for f in facts], "", SEASON_CAUTION, "", ai_client.OUTPUT_RULE])


SEASON_ROLE_TASK = {
    "when": "제주에 관광객이 언제 많이 오고, 그 계절 분포가 코로나 전과 비교해 어떻게 바뀌었는지 해설하고, 비수기 대책을 제안해.",
    "where": "계절마다 사람들이 제주에서 어떤 관광지를 찾는지(검색 기준) 해설하고, 계절별 추천 코스나 홍보 방향을 제안해.",
}


@router.get(
    "/insight",
    response_model=Insight,
    summary="계절 AI 인사이트 ('인사이트 생성' 버튼)",
    description="화면과 같은 집계값만 프롬프트에 넣어 교육용 AI 서버를 부릅니다. preview=true 면 AI 없이 집계값·프롬프트만.",
)
def insight(
    conn: Conn,
    tab: Annotated[Literal["when", "where"], Query(description="when = 언제 오나, where = 어디 가나")] = "when",
    season: SeasonParam = "전체",
    preview: Annotated[bool, Query(description="true 면 AI를 부르지 않음")] = False,
):
    ss = pick(season)
    facts: list[str] = [f"기간 2018-01 ~ 2026-10, 계절은 3개월 단위(겨울 = 12월이 속한 해, 2024 겨울 = 2024.12~2025.02), 2019 대비 값의 겨울은 2018 겨울과 비교, 최근 = {RECENT[0]}~{RECENT[1]}, 코로나 = 2020-02~2022-12"]
    data: dict[str, Any] = {}
    if tab == "when":
        rows = monthly_rows(conn)
        summ = season_summary(rows)
        per = period_per_day(rows)
        for s in ss:
            full = [r for r in summ if r["season"] == s and not r["is_partial"]]
            last = full[-1]
            rec = [r["per_day"] for r in full if RECENT[0] <= r["season_year"] <= RECENT[1]]
            p = {x["period"]: x["per_day"] for x in per[s]}
            facts.append(
                f"{s}: 최근 3년 1일 평균 {round(st.mean(rec)):,}명, {last['season_year']} {s} {last['per_day']:,}명 (전년 대비 {last['vs_prev_pct']:+.1f}%, 2019 대비 {last['vs_2019_pct']:+.1f}%), "
                f"외국인 비중 {last['foreign_pct']}%, 코로나 전 {p['코로나 전']:,} → 코로나 {p['코로나']:,} → 회복기 {p['회복기']:,}명/일"
            )
            sh = {r["season_year"]: r["share_pct"] for r in summ if r["season"] == s and r["share_pct"] is not None}
            if 2018 in sh and 2025 in sh:  # 계절연도 2018(2018.03~2019.02) = 코로나 전 마지막 온전한 1년
                facts.append(f"{s}이 1년(계절연도) 중 차지하는 비중: 2018 {sh[2018]}% → 2025 {sh[2025]}%")
            data[s] = {"last": last, "periods": per[s]}
    else:
        W = where_data(conn, ss)
        for s in ss:
            facts.append(f"{s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in W["top"][s][:5]))
            facts.append(f"{s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in W["lift"][s][:4]))
            ks = [x for x in W["kind_share"] if x["season"] == s and x["sy"] in W["periods"][s]["회복기"]]
            if ks:
                facts.append(f"{s} 관광지 유형 검색 비중(회복기 {period_label(W['periods'][s]['회복기'])} 평균): " + ", ".join(f"{k} {st.mean(x[k] for x in ks):.1f}%" for k in KINDS[:4]))
            data[s] = {"top": W["top"][s][:5], "lift": W["lift"][s][:4]}
        facts.append("검색 수 기준이라 실제 방문객 수가 아님")
    prompt = build_season_prompt(SEASON_ROLE_TASK[tab], facts)
    return answer(f"season-{tab}", {"tab": tab, "season": season}, data, prompt, preview)
