"""계절별 관광 추이 API (담당: 최글라라 · 대시보드 '언제 오나' · '어디 가나'). 명세: docs/04_API_명세.md

공통 규칙
- 기간 2018-01 ~ 2026-10. 계절 = 3~5 / 6~8 / 9~11 / 12~2, 겨울은 12월이 속한 해(계절연도 season_year, 2024.12~2025.02 = 2024 겨울, 김경철 계절 API와 같은 기준)
- 계절 비교는 1일 평균(per_day). 최근 = 2023~2025, 코로나 = 2020-02 ~ 2022-12
- season 파라미터: 전체 | 봄 | 여름 | 가을 | 겨울 (전체면 4계절 모두)
- start·end 파라미터(선택, 대시보드 기간 달력): '최근 3년(2023~2025)' 대신 이 기간 안에 온전히 든 계절로 계산.
  계절이 잘리지 않게 start 는 3·6·9·12월, end 는 2·5·8·11월 (김경철 계절 API와 같은 규칙). 코로나 전 비교 기준(2019·겨울 2018)은 그대로.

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
# 분석 기간 (대시보드 기간 달력). None = 기본 '최근 3년'
# ---------------------------------------------------------------------------
YM_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
StartParam = Annotated[str | None, Query(pattern=YM_PATTERN, description="분석 기간 시작 연월 (아무 달이나). 비우면 최근 3년", examples=["2023-03"])]
EndParam = Annotated[str | None, Query(pattern=YM_PATTERN, description="분석 기간 끝 연월 (아무 달이나). 비우면 최근 3년", examples=["2026-02"])]
Period = tuple[str, str] | None


def period(start: str | None, end: str | None) -> Period:
    if start is None and end is None:
        return None
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="start 와 end 를 함께 주세요.")
    if start > end:
        raise HTTPException(status_code=422, detail="start 가 end 보다 늦습니다.")
    # 2026-12-21 최글라라: 계절 단위·최소 1년 규칙을 없앰 → 고른 달 그대로 계산 (9월만 고르면 9월만)
    return (start, end)


def in_p(ym: str, p: Period) -> bool:
    """달(연월) 하나가 기간 안인지. 기간이 없으면 항상 True (기본 최근 3년은 recent_years 로 거름)."""
    return p is None or p[0] <= ym <= p[1]


def in_period(sy: int, s: str, p: Period) -> bool:
    """계절 하나(석 달) 중 한 달이라도 기간 안에 드는지. 계산은 기간 안의 달만 씀 (in_p 로 거른 행)."""
    if p is None:
        return True
    return any(p[0] <= m <= p[1] for m in season_months(sy, s))


def recent_years(s: str, p: Period) -> list[int]:
    """'최근'으로 볼 계절연도: 기본 2023~2025, 기간을 주면 그 기간 안에 온전히 든 계절연도."""
    if p is None:
        return list(range(RECENT[0], RECENT[1] + 1))
    return [sy for sy in range(2017, 2027) if in_period(sy, s, p)]


def recent_label(p: Period) -> list[int]:
    """응답의 recent: [시작 계절연도, 끝 계절연도] (기본 2023~2025, 2023-03 ~ 2026-02 와 같음)"""
    if p is None:
        return list(RECENT)
    return [season_year(int(x[:4]), int(x[5:])) for x in p]


# ---------------------------------------------------------------------------
# 집계 (언제 오나)
# ---------------------------------------------------------------------------
def monthly_rows(conn) -> list[dict]:
    return conn.execute(
        """SELECT year_month, domestic_visitors, foreign_visitors, days_in_month FROM visitor_island_monthly
           WHERE year_month BETWEEN '2017-12' AND %(end)s ORDER BY 1""",
        {"end": END},
    ).fetchall()


def _season_agg(rows: list[dict]) -> dict[tuple, dict]:
    agg: dict[tuple, dict] = {}
    for r in rows:
        y, m = int(r["year_month"][:4]), int(r["year_month"][5:])
        k = (season_year(y, m), season_of(m))
        o = agg.setdefault(k, {"v": 0, "f": 0, "d": 0, "n": 0})
        o["v"] += r["domestic_visitors"] + r["foreign_visitors"]; o["f"] += r["foreign_visitors"]; o["d"] += r["days_in_month"]; o["n"] += 1
    return agg


def season_summary(rows: list[dict], p: Period = None) -> list[dict]:
    """계절연도 × 계절 요약 (팀 공통 필드 이름).
    기간(p)을 주면 기간 안의 달만으로 계산 (is_partial = 기간 안에 석 달이 다 없음). 코로나 전 비교(vs_2019)만 기간 밖 자료를 씀."""
    agg_all = _season_agg(rows)
    agg = _season_agg([r for r in rows if in_p(r["year_month"], p)]) if p else agg_all
    full_years = {sy for sy in {k[0] for k in agg} if all(agg.get((sy, s), {}).get("n") == 3 for s in SEASONS)}
    out = []
    for (sy, s), o in sorted(agg.items(), key=lambda x: (x[0][0], SEASONS.index(x[0][1]))):
        if sy < 2018:
            continue
        per_day = o["v"] / o["d"]
        prev, base = agg.get((sy - 1, s)), agg_all.get((base_sy(s), s))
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


def weekday_index(conn, p: Period = None) -> dict[str, list[int]]:
    """요일 지수 (계절 평균 = 100, 코로나 제외). 기간(p)을 주면 그 기간 안의 날만 (2026-12-21 최글라라: 고른 기간 반영)."""
    wk: dict[str, dict[int, list]] = defaultdict(lambda: defaultdict(list))
    for r in conn.execute(
        "SELECT visit_date d, total_visitors v FROM visitor_island_daily WHERE visit_date BETWEEN '2017-12-01' AND '2026-10-31'"
    ):
        ym = r["d"].isoformat()[:7]
        if p is not None and not (p[0] <= ym <= p[1]):
            continue
        if not is_covid(ym):
            wk[season_of(r["d"].month)][r["d"].weekday()].append(r["v"])
    return {s: [round(100 * st.mean(g[w]) / st.mean([x for v in g.values() for x in v])) for w in range(7)] for s, g in wk.items()}


def season_weather(conn, p: Period = None) -> dict[str, dict]:
    wea: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in conn.execute(
        """SELECT year_month ym, avg(avg_temp_c) t, avg(rain_mm) rn, avg(rain_days) rd FROM weather_station_monthly
           WHERE year_month BETWEEN '2017-12' AND %(end)s GROUP BY 1""",
        {"end": END},
    ):
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        if season_year(y, m) in recent_years(season_of(m), p) and in_p(r["ym"], p):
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
def spot_agg(conn, region_name: str | None = None, p: Period = None):
    """인기관광지 검색 (계절연도, 계절, 연령) → 관광지 → 검색 수. 기간(p)을 주면 기간 안의 달만."""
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
        region_of[r["name"]] = r["region"] or "-"
        if not in_p(r["ym"], p):
            continue
        sy, s = season_year(r["y"], r["m"]), season_of(r["m"])
        agg[(sy, s, r["age"])][r["name"]] += r["n"]
        months[(sy, s)].add(r["ym"])
    return agg, months, region_of


def recent_sum(agg, s: str, age: str = "전체", p: Period = None) -> dict[str, float]:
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


def where_data(conn, seasons: list[str], p: Period = None) -> dict[str, Any]:
    agg, months, region_of = spot_agg(conn, p=p)
    agg0 = spot_agg(conn)[0] if p else agg   # 코로나 전 비교(pre)용: 기간 밖 자료
    kinds = {n: kind_of(n) for n in region_of}
    W: dict[str, Any] = {"kinds": KINDS}
    W["top"] = {s: [{"name": n, "n": round(v), "region": region_of[n], "kind": kinds[n]}
                    for n, v in sorted(recent_sum(agg, s, p=p).items(), key=lambda x: -x[1])[:10]] for s in seasons}
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in recent_sum(agg, s, p=p).items():
            allt[n] += v
    top60 = [n for n, _ in sorted(allt.items(), key=lambda x: -x[1])[:60]]
    tot_all = sum(allt[n] for n in top60)
    W["lift"] = {}
    for s in seasons:
        rs = recent_sum(agg, s, p=p); ts = sum(rs.get(n, 0) for n in top60)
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
        for sy in range(2018, 2027):
            d = agg.get((sy, s, "전체"))
            if not d or len(months[(sy, s)]) < 3:
                continue
            order = [n for n, _ in sorted(d.items(), key=lambda x: -x[1])]
            hist[sy] = {n: i + 1 for i, n in enumerate(order)}
        W["rank_hist"][s] = {x["name"]: {str(sy): h.get(x["name"]) for sy, h in hist.items()} for x in W["top"][s]}

    def region_share(s, years, src=agg):
        t: dict[str, float] = defaultdict(float)
        for sy in years:
            for n, v in src[(sy, s, "전체")].items():
                t[region_of[n]] += v
        tot = sum(t.values())
        return {k: round(100 * v / tot, 1) for k, v in t.items()} if tot else {}

    W["region"] = {s: {"recent": region_share(s, recent_years(s, p)), "pre": region_share(s, [base_sy(s)], agg0)} for s in seasons}
    # 코로나 전 대신 '기간 첫해 → 마지막 해'로 비교하는 화면용 (span = 기간 안에 석 달이 다 있는 계절연도)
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
def summary(conn: Conn, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    return [r for r in season_summary(monthly_rows(conn), p)
            if (season == "전체" or r["season"] == season) and in_period(r["season_year"], r["season"], p)]


@router.get(
    "/when",
    response_model=WhenResponse,
    summary="'언제 오나' 화면 데이터",
    description="월별 입도객(2017-12 ~ 2026-10, 겨울 계산용 12월 포함), 계절 요약, 요일 지수(코로나 제외), 최근 3년 계절 날씨, 코로나 3구간 1일 평균. "
                "start·end 를 주면 recent(최근으로 볼 계절연도)·요일 지수·날씨를 그 기간으로. 월별·계절 요약은 전체 그대로(화면이 기간 안만 골라 씀).",
)
def when(conn: Conn, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None):
    p = period(start, end)
    rows = monthly_rows(conn)
    ss = pick(season)
    wk, wea, per = weekday_index(conn, p), season_weather(conn, p), period_per_day(rows)
    return {
        "season": season,
        "summary": [r for r in season_summary(rows, p) if r["season"] in ss and in_period(r["season_year"], r["season"], p)],
        "monthly": [{"ym": r["year_month"], "dom": r["domestic_visitors"], "fgn": r["foreign_visitors"], "days": r["days_in_month"]} for r in rows],
        "weekday": {s: wk[s] for s in ss if s in wk},
        "weather": {s: wea[s] for s in ss if s in wea},
        "periods": {s: per[s] for s in ss},
        "recent": recent_label(p),
    }


@router.get(
    "/where",
    summary="'어디 가나' 화면 데이터",
    description="인기관광지 검색(연령 전체·연령대별 Top 30) 기준: 계절 Top 10, 계절 특화도(lift), 연령대별 Top 3, 유형 비중, 순위 변화, 읍면동 비중, 관광지 좌표. 검색 수 기준이며 방문객 수가 아님.",
)
def where(conn: Conn, season: SeasonParam = "전체", start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    return {"season": season, "recent": recent_label(p), **where_data(conn, pick(season), p)}


@router.get("/region", response_model=RegionResponse, summary="지도에서 고른 읍면동: 그 계절 인기 관광지·유형·날씨")
def region(
    conn: Conn,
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
    agg, _, region_of = spot_agg(conn, p=p)
    agg0 = spot_agg(conn)[0] if p else agg   # 코로나 전 비교용
    ss = pick(season)

    def total(years, only_region, src=agg):  # years: 계절 → 계절연도 목록
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            for sy in years(s):
                for n, v in src[(sy, s, "전체")].items():
                    if not only_region or region_of[n] == region_name:
                        t[n] += v
        return t

    recent = lambda s: recent_years(s, p)  # noqa: E731
    base = lambda s: [base_sy(s)]  # noqa: E731
    rec_all, rec_reg = total(recent, False), total(recent, True)
    pre_all, pre_reg = total(base, False, agg0), total(base, True, agg0)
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
        {"r": region_name, "ms": months, "y0": recent_label(p)[0], "y1": recent_label(p)[1]},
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
    for y in range(2018, 2027):  # 비교 기준(2019)은 기간 밖이어도 필요해서 전체를 계산한 뒤 아래에서 기간으로 자름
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
    base = next((x for x in years if x["year"] == BASE_YEAR), None)
    years = [x for x in years if start_year <= x["year"] <= end_year]
    full_years = [x for x in years if not x["is_partial"]]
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
def recovery(conn: Conn, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체",
             start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    rows = monthly_rows(conn)
    sea0 = season_totals(rows, visitor_type)   # 코로나 전 기준용 (기간 밖)
    sea = season_totals([r for r in rows if in_p(r["year_month"], p)], visitor_type) if p else sea0   # 기간 안의 달만
    pdv = lambda k: (sea[k] if k in sea else sea0[k])["v"] / (sea[k] if k in sea else sea0[k])["d"]  # noqa: E731
    out = []
    for s in pick(season):
        keys = sorted(k for k in sea if k[1] == s and k[0] >= 2018 and in_period(k[0], s, p))
        if not keys:
            raise HTTPException(status_code=404, detail=f"{start}~{end} 기간에 {s} 자료가 없습니다.")
        full = [k for k in keys if sea[k]["n"] == 3] or keys  # 기간 안에 석 달이 다 있는 계절이 없으면 일부만 있는 계절로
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
    summary="Q7 관심이 늘어난·줄어든 지역 (읍면동 검색 비중, 코로나 전 → 최근 3년)",
    description="인기관광지 검색 수를 읍면동별로 합쳐 제주 전체 중 비중(%)을 내고, 코로나 전(봄·여름·가을 2019, 겨울 2018)과 최근(2023~2025 또는 start~end)을 비교. "
                "compare=기간 처음 이면 기간 안 첫해와 마지막 해(석 달이 다 있는 계절)를 비교하고 span 에 그 연도를 줌. 상위 3개 지역 비중으로 쏠림 정도도 함께.",
)
def region_change(conn: Conn, season: SeasonParam = "전체", limit: Annotated[int, Query(ge=1, le=31)] = 5,
                  start: StartParam = None, end: EndParam = None,
                  compare: Annotated[Literal["코로나 전", "기간 처음"], Query(description="코로나 전 = 2019(겨울 2018) → 기간 평균, 기간 처음 = 기간 첫해 → 마지막 해")] = "코로나 전") -> dict[str, Any]:
    p = period(start, end)
    agg, months, region_of = spot_agg(conn, p=p)
    agg0 = spot_agg(conn)[0] if p else agg   # 코로나 전 비교용
    ss = pick(season)

    def share(years, src=agg):  # years: 계절 → 계절연도 목록
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            for y in years(s):
                for n, v in src[(y, s, "전체")].items():
                    if region_of[n] != "-":
                        t[region_of[n]] += v
        tot = sum(t.values())
        return {k: 100 * v / tot for k, v in t.items()} if tot else {}

    if compare == "기간 처음":
        span = {s: span_years(months, s, p) for s in ss}
        if not all(span.values()):
            raise HTTPException(404, "기간 안에 석 달이 다 있는 계절이 없습니다.")
        b, r = share(lambda s: span[s][:1]), share(lambda s: span[s][-1:])
    else:
        span = None
        b, r = share(lambda s: [base_sy(s)], agg0), share(lambda s: recent_years(s, p))
    items = sorted(({"region_name": k, "share_pct": round(r.get(k, 0), 1), "base_share_pct": round(b.get(k, 0), 1),
                     "change_pp": round(r.get(k, 0) - b.get(k, 0), 1)} for k in set(b) | set(r)), key=lambda x: -x["change_pp"])
    top3 = lambda d: round(sum(sorted(d.values(), reverse=True)[:3]), 1)  # noqa: E731
    return {
        "params": {"season": season, "base_year": BASE_YEAR, "recent": recent_label(p), "limit": limit, "compare": compare},
        "span": {s: [ys[0], ys[-1]] for s, ys in span.items()} if span else None,
        "top3_share_pct": {"base": top3(b), "recent": top3(r)},
        "rising": [x for x in items if x["change_pp"] > 0][:limit],
        "falling": sorted([x for x in items if x["change_pp"] < 0], key=lambda x: x["change_pp"])[:limit],
        "regions": sorted(items, key=lambda x: -x["share_pct"]),
        "note": SEARCH_NOTE,
    }


@router.get(
    "/spots",
    summary="Q9 계절마다 뜨는 관광지 (검색 Top + 계절 특화도)",
    description="최근 3년 그 계절 검색 Top. lift = 그 계절 검색 비중 ÷ 4계절 합계 비중 (그 연령대 4계절 합계 상위 60곳 기준). rank_2019 = 코로나 전 같은 계절 순위(겨울은 2018 겨울), is_new = 그때는 Top limit 밖.",
)
def spots(conn: Conn, season: SeasonParam = "전체", age_group: AgeParam = "전체",
          limit: Annotated[int, Query(ge=1, le=30)] = 10, start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    agg, _, region_of = spot_agg(conn, p=p)
    agg0 = spot_agg(conn)[0] if p else agg   # 코로나 전 순위용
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
        o19 = sorted(agg0[(base_sy(s), s, age_group)].items(), key=lambda x: -x[1])
        r19 = {n: i + 1 for i, (n, _) in enumerate(o19)}

        def row(n, v):
            lift = round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2) if n in top60 and ts else None
            return {"name": n, "region_name": region_of[n], "kind": kind_of(n), "search": round(v), "lift": lift,
                    "rank_2019": r19.get(n), "is_new": r19.get(n) is None or r19[n] > limit}

        top = [row(n, v) for n, v in sorted(rs.items(), key=lambda x: -x[1])[:limit]]
        rising = sorted((row(n, rs[n]) for n in top60 if rs.get(n, 0) > 0), key=lambda x: -(x["lift"] or 0))[:6]
        res[s] = {"top": top, "seasonal": rising}
    return {"params": {"season": season, "age_group": age_group, "limit": limit, "base_year": BASE_YEAR, "recent": recent_label(p)},
            "seasons": res, "note": SEARCH_NOTE + ". 관광지 유형(kind)은 이름으로 나눈 임시 분류"}


ATTRACTION_NOTE = ("한국관광 데이터랩 지역별 관광 현황 › 인기관광지 › 주요 유료관광지점 입장객(원자료 문화체육관광부 주요관광지점 입장객 통계). "
                   "검색 수가 아닌 실제 입장객. 입장객을 보고한 관광지 수가 해마다 달라 첫해 → 마지막 해 비교는 두 해 모두 있는 관광지만 더함")


# 유료관광지 이름 → 지도 좌표 (인기관광지 · 비짓제주 장소 이름과 맞춤. 이름이 다른 곳은 별칭)
ATTRACTION_ALIAS = {"한화아쿠아플라넷제주": "아쿠아플라넷", "마라해양도립공원": "마라도", "만장굴관광지": "만장굴",
                    "중문대포해안주상절리대": "주상절리대(중문대포해안)", "민속자연사박물관": "제주 민속자연사박물관",
                    "제주목관아지": "제주목관아", "서복전시관": "서복전시관.정방폭포", "제주돌문화공원": "돌문화 박물관"}


def attraction_xy(conn) -> dict[str, list[float]]:
    xy = {r["n"]: [float(r["la"]), float(r["lo"])] for r in conn.execute("SELECT place_name n, lat la, lon lo FROM visitjeju_place WHERE lat IS NOT NULL")}
    xy.update({r["n"]: [float(r["la"]), float(r["lo"])] for r in conn.execute("SELECT spot_name n, lat la, lon lo FROM popular_spot WHERE lat IS NOT NULL")})
    norm = lambda t: re.sub(r"\(.*?\)|\s", "", t)  # noqa: E731
    by_norm = {}
    for n in sorted(xy, key=len):
        by_norm.setdefault(norm(n), n)

    def find(name: str):
        k = ATTRACTION_ALIAS.get(name, name)
        if k in xy:
            return xy[k]
        if norm(k) in by_norm:
            return xy[by_norm[norm(k)]]
        hit = [n for nn, n in by_norm.items() if len(nn) >= 4 and (nn in norm(k) or norm(k) in nn)]
        return xy[min(hit, key=len)] if hit else None
    return find


def attraction_rows(conn) -> list[dict]:
    try:
        return conn.execute("""SELECT year_month ym, visitor_type vt, attraction_name n, visitors v
                               FROM datalab_paid_attraction_monthly""").fetchall()
    except psycopg.errors.UndefinedTable as e:
        raise HTTPException(503, "유료관광지 입장객 표가 아직 없습니다 (python etl/load_datalab_popular.py)") from e


@router.get(
    "/attractions",
    summary="유료관광지 실제 입장객: 계절연도별 추이 · 기간 Top · 첫해 → 마지막 해 (데이터랩, 2018~)",
    description="주요 유료관광지점 입장객(전체·내국인·외국인)을 계절로 묶음. yearly = 계절연도별 그 계절 합계(2018~, 코로나 구간 is_covid 표시), "
                "top = 기간(start~end, 기본 2023~2025) 계절 1개 평균 입장객 상위, rising·falling = 기간 첫해 → 마지막 해(석 달이 다 있는 계절) 변화율.",
)
def attractions(conn: Conn, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체",
                limit: Annotated[int, Query(ge=1, le=30)] = 5, start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    months: dict[tuple, set] = defaultdict(set)
    for r in attraction_rows(conn):
        if r["vt"] != visitor_type or not in_p(r["ym"], p):
            continue
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        k = (season_year(y, m), season_of(m))
        agg[k][r["n"]] += r["v"]
        months[k].add(r["ym"])
    res, find = {}, attraction_xy(conn)
    for s in pick(season):
        ys = span_years(months, s, p)          # 첫해 → 마지막 해 비교: 석 달이 다 있는 해만
        uy = use_years(months, s, p)           # 평균 Top: 없으면 기간 안 일부 달로
        avg: dict[str, float] = defaultdict(float)
        for sy in uy:
            for n, v in agg[(sy, s)].items():
                avg[n] += v / len(uy)
        a, b = (agg[(ys[0], s)], agg[(ys[-1], s)]) if ys else ({}, {})
        both = [n for n in b if a.get(n)]
        items = [{"name": n, "first": round(a[n]), "last": round(b[n]), "change_pct": pct(b[n], a[n])} for n in both]
        res[s] = {
            # 석 달이 다 찬 해가 없으면(짧은 기간) 일부 달만 있는 마지막 해 하나 → 첫해·마지막 해 비교 없음
            "span": [ys[0], ys[-1]] if ys else ([uy[-1], uy[-1]] if uy else None),
            "yearly": [{"season_year": sy, "visitors": round(sum(agg[(sy, s)].values())), "n_places": len(agg[(sy, s)]),
                        "months": len(months[(sy, s)]), "is_covid": period_of(sy, s) == "코로나"}
                       for sy in range(2017, 2027) if (sy, s) in agg],
            "top": [{"name": n, "visitors": round(v), "latlon": find(n)} for n, v in sorted(avg.items(), key=lambda x: -x[1])[:limit]],
            "rising": sorted((x for x in items if x["first"] >= 3000), key=lambda x: -(x["change_pct"] or 0))[:limit],
            "falling": sorted((x for x in items if x["first"] >= 3000), key=lambda x: x["change_pct"] or 0)[:limit],
            "total_change_pct": pct(sum(b[n] for n in both), sum(a[n] for n in both)), "n_both": len(both),
        }
    return {"params": {"season": season, "visitor_type": visitor_type, "limit": limit, "recent": recent_label(p)},
            "seasons": res, "note": ATTRACTION_NOTE}


# 2026-12-21 최글라라: '어디 감나' 실제 소비 지역 — BC카드 읍면동 매출 (검색 관심도와 비교)
CARD_NOTE = ("BC카드 읍면동·업종별 카드 매출(card_region_industry_sales, 2020-01~). 관광객 = '내국인 관광객'(지역 자료에는 외국인 없음). "
             "용담2동에는 제주국제공항이 있어 공항 소비가 섞임(is_airport). 검색 비중은 인기관광지 검색 수를 읍면동으로 합친 관심도")
AIRPORT = {"용담2동"}
ConsumerParam = Annotated[Literal["내국인 관광객", "도민"], Query(description="내국인 관광객 | 도민")]


def card_rows(conn, consumer: str) -> list[dict]:
    return conn.execute(
        """SELECT year_month ym, region_name rg, industry_name ind, SUM(sales_krw)::float8 krw
           FROM card_region_industry_sales WHERE consumer_type = %(c)s GROUP BY 1, 2, 3""", {"c": consumer}).fetchall()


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
    for r in card_rows(conn, consumer_type):
        if not in_p(r["ym"], p):
            continue
        y, m = int(r["ym"][:4]), int(r["ym"][5:])
        k = (season_year(y, m), season_of(m))
        agg[k][r["rg"]] += r["krw"]
        ind[k + (r["rg"],)][r["ind"]] += r["krw"]
        months[k].add(r["ym"])
    sagg, _, region_of = spot_agg(conn, p=p)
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
def weather_impact(conn: Conn, season: SeasonParam = "전체", visitor_type: VisitorParam = "전체",
                   start: StartParam = None, end: EndParam = None) -> dict[str, Any]:
    p = period(start, end)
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
    # 기대값(같은 연·월·요일 평균)은 전체 날로 만들고, 비교할 날만 기간으로 자름
    sel = [r for r in days if season_of(r["d"].month) in ss and (p is None or p[0] <= r["d"].isoformat()[:7] <= p[1])]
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
    return {"params": {"season": season, "visitor_type": visitor_type, "start": start, "end": end}, "total_days": len(sel), "conditions": out,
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


SEASON_ROLE = ("너는 제주 관광 데이터 분석가야. 제주관광공사 같은 관광 기관 담당자가 정책·마케팅을 정할 수 있게, "
               "계절에 따라 제주 관광(입도객, 찾는 관광지, 실제 입장객·소비 지역)이 어떻게 달라지는지 쉽게 설명해.")
SEASON_CAUTION = ("주의: 2020-02 ~ 2022-12는 코로나 구간이라 수준이 낮다. 진행 중인 계절은 일부 달만 있다. 원인(방학·연휴·항공편·환율 등)은 단정하지 말고, "
                  "아래 숫자에 없는 내용은 지어내지 마. 질문에 답할 숫자가 없으면 '이 화면 자료로는 알 수 없다'고 말해.")
WHERE_CAUTION = (" 검색 수는 관심도이지 방문객 수가 아니다. 카드 매출은 BC카드 '내국인 관광객'만(지역 자료에 외국인 없음)이고, "
                 "용담2동에는 제주국제공항이 있어 공항 소비가 섞인다. 유료관광지 입장객은 보고한 관광지 수가 해마다 다르다.")
SEASON_KEYS = {"spring": "봄", "summer": "여름", "autumn": "가을", "winter": "겨울", "all": "전체"}
DOW = ["월", "화", "수", "목", "금", "토", "일"]


def build_season_prompt(task: str, facts: list[str], caution: str = "") -> str:
    return "\n".join([SEASON_ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *[f"- {f}" for f in facts], "",
                      SEASON_CAUTION + caution, "", ai_client.OUTPUT_RULE])


SEASON_ROLE_TASK = {
    "when": "제주에 관광객이 언제 많이 오고, 그 계절 분포가 코로나 전과 비교해 어떻게 바뀌었는지 해설하고, 비수기 대책을 제안해.",
    "where": "계절마다 사람들이 제주에서 어떤 관광지를 찾고(검색) 실제로 어디에 가고 돈을 쓰는지(입장객·카드) 해설하고, 계절별 홍보 방향을 제안해.",
}


def _when_facts(conn, s: str, start: str | None, end: str | None) -> tuple[list[str], dict]:
    """언제 왐서 한 계절: 화면과 같은 집계값 (2026-12-21 최글라라, 질문 API용으로 넓힘)"""
    p = period(start, end)
    rows = monthly_rows(conn)
    # 2026-12-21 최글라라: 고른 기간 안의 계절연도만 (기간 밖 해로 대신하지 않음 · 진행 중인 계절은 '(일부)'로 표시)
    summ = [r for r in season_summary(rows, p) if r["season"] == s]   # 기간 안의 달만으로 계산
    yrs = recent_years(s, p)
    rec = [r for r in summ if r["season_year"] in yrs]
    if not rec:
        return [f"{s}: 고른 기간 안에 {s} 자료가 없음 (다른 계절을 고르거나 기간을 넓혀야 함)"], {}
    a, b = rec[0], rec[-1]
    lab = lambda r: f"{r['season_year']}{' (기간 안 일부 달만)' if r['is_partial'] else ''}"  # noqa: E731
    if a is b:
        f = [f"{s} 하루 평균 입도객: {lab(b)} {b['per_day']:,}명 · 기간 안에 이 계절이 한 해뿐이라 증감 비교 없음, 외국인 비중 {b['foreign_pct']}%"]
    else:
        f = [f"{s} 하루 평균 입도객: {lab(a)} {a['per_day']:,}명 → {lab(b)} {b['per_day']:,}명 ({pct(b['per_day'], a['per_day']):+.1f}%), "
             + (f"{b['season_year']} 전년 대비 {b['vs_prev_pct']:+.1f}%, " if b["vs_prev_pct"] is not None else "")
             + f"외국인 비중 {a['foreign_pct']}% → {b['foreign_pct']}%"]
    if a is not b and a["share_pct"] is not None and b["share_pct"] is not None:
        f.append(f"1년(계절연도) 중 {s} 비중: {a['season_year']} {a['share_pct']}% → {b['season_year']} {b['share_pct']}%")
    per = {x["period"]: x["per_day"] for x in period_per_day(rows)[s]}
    f.append(f"{s} 하루 평균 시기별: 코로나 전 {per['코로나 전']:,} → 코로나 {per['코로나']:,} → 회복기 {per['회복기']:,}명")
    rv = recovery(conn, season=s, visitor_type="전체", start=start, end=end)["seasons"][0]   # 기간 안 자료가 있으니 404 없음
    f.append(f"{rv['latest_season_year']} {s} 회복률(코로나 전 {rv['base_season_year']} {s} = 100): {rv['recovery_pct']}%")
    # 계절 안 달별 하루 평균 (분석 기간 안 계절연도)
    ms = defaultdict(list)
    for r in rows:
        y, m = int(r["year_month"][:4]), int(r["year_month"][5:])
        if season_of(m) == s and season_year(y, m) in [x["season_year"] for x in rec] and in_p(r["year_month"], p):
            ms[m].append((r["domestic_visitors"] + r["foreign_visitors"]) / r["days_in_month"])
    if ms:
        f.append(f"{s} 달별 하루 평균: " + ", ".join(f"{m}월 {round(st.mean(v)):,}명" for m, v in ms.items()))
    wk = weekday_index(conn, p).get(s)
    if wk:
        hi, lo = max(range(7), key=lambda i: wk[i]), min(range(7), key=lambda i: wk[i])
        f.append(f"{s} 요일별(평균 요일 = 100): 가장 많은 {DOW[hi]}요일 {wk[hi]}, 가장 적은 {DOW[lo]}요일 {wk[lo]}")
    wi = weather_impact(conn, season=s, visitor_type="전체", start=start, end=end)
    cs = [c for c in wi["conditions"] if c["days"] >= 10]
    if cs:
        f.append(f"{s} 날씨가 나쁜 날 입도객(같은 연·월·요일 평균 대비): " + ", ".join(f"{c['label']} {c['days']}일 {c['vs_expected_pct']:+.1f}%" for c in cs))
    w = season_weather(conn, p).get(s)
    if w:
        f.append(f"{s} 평균기온 {w['temp']}℃, 월 강수량 {w['rain']}mm, 비 온 날 월 {w['rain_days']}일")
    # 비수기 깊이는 달력 연도 단위 → 6월이 기간 안에 드는 해만 (기간과 대부분 겹치는 해). 기간이 짧아 그런 해가 없으면 생략
    cy = [y for y in range(2018, 2027) if (p or ("2023-03", "2026-02"))[0] <= f"{y}-06" <= (p or ("2023-03", "2026-02"))[1]]
    op = offpeak(conn, visitor_type="전체", start_year=cy[0], end_year=cy[-1]) if cy else {"years": []}
    oy = [x for x in op["years"] if not x["is_partial"]] or op["years"]
    if len(oy) > 1:
        f.append(f"1년 중 가장 붐비는 달 ÷ 가장 한산한 달(비수기 깊이): {oy[0]['year']} {oy[0]['peak_low_ratio']}배 → {oy[-1]['year']} {oy[-1]['peak_low_ratio']}배")
    elif oy:
        f.append(f"1년 중 가장 붐비는 달 ÷ 가장 한산한 달(비수기 깊이): {oy[0]['year']}{' (1~10월)' if oy[0]['is_partial'] else ''} {oy[0]['peak_low_ratio']}배")
    return f, {"first": a, "last": b, "periods": per, "recovery_pct": rv["recovery_pct"], "weather_days": cs}


def _where_facts(conn, s: str, start: str | None, end: str | None) -> tuple[list[str], dict]:
    """어디 감나 한 계절: 검색(관심) · 지역 관심 변화 · 유료관광지 입장객 · BC카드 소비 지역"""
    p = period(start, end)
    W = where_data(conn, [s], p)
    f = [f"{s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['region']}·{x['kind']})" for x in W["top"][s][:5]),
         f"{s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in W["lift"][s][:3])]
    ys = W["span"][s]
    ks = {x["sy"]: x for x in W["kind_share"] if x["season"] == s and x["sy"] in ys}
    if len(ks) > 1:
        k0, k1 = ks[ys[0]], ks[ys[-1]]
        f.append(f"{s} 관광지 유형 검색 비중 {ys[0]} → {ys[-1]}: " + ", ".join(f"{k} {k0[k]:.1f}→{k1[k]:.1f}%" for k in KINDS[:4]))
    age = W["by_age"][s]
    f.append(f"{s} 연령대별 검색 1위: " + ", ".join(f"{a} {age[a][0]}" for a in AGES if age.get(a)))
    try:
        rc = region_change(conn, season=s, limit=3, start=start, end=end, compare="기간 처음")
        f.append(f"읍면동 검색 비중 변화({ys[0]}→{ys[-1]}): 늘어난 곳 " + (", ".join(f"{x['region_name']} {x['change_pp']:+.1f}%p" for x in rc["rising"]) or "없음")
                 + " / 줄어든 곳 " + (", ".join(f"{x['region_name']} {x['change_pp']:+.1f}%p" for x in rc["falling"]) or "없음")
                 + f" / 상위 3개 지역 쏠림 {rc['top3_share_pct']['base']}% → {rc['top3_share_pct']['recent']}%")
    except HTTPException:
        rc = None
    data: dict[str, Any] = {"top": W["top"][s][:5], "lift": W["lift"][s][:3]}
    try:
        at = attractions(conn, season=s, visitor_type="전체", limit=3, start=start, end=end)["seasons"][s]
        if at["top"]:
            f.append(f"{s} 유료관광지 실제 입장객 Top 3(계절 평균): " + ", ".join(f"{x['name']} {x['visitors']:,}명" for x in at["top"])
                     + (f", 입장객 합계 {at['span'][0]}→{at['span'][1]} {at['total_change_pct']:+.1f}%" if at["total_change_pct"] is not None and at["span"][0] != at["span"][1] else ""))
            data["attractions"] = at["top"]
    except HTTPException:
        pass
    cr = card_region(conn, season=s, limit=5, start=start, end=end)["seasons"][s]
    if cr["top"]:
        top = [x for x in cr["regions"] if not x["is_airport"]][:3]
        f.append(f"{s} 관광객 카드 매출 상위 지역(공항 용담2동 제외, 계절 평균): " + ", ".join(f"{x['region_name']} {x['sales_eok']:,.0f}억 원(주 업종 {x['main_industry']} {x['main_industry_pct']}%)" for x in top))
        f.append(f"{s} 관광객 카드 매출 업종 비중: " + ", ".join(f"{x['industry']} {x['share_pct']}%" for x in cr["industries"][:3])
                 + (f", 합계 {cr['span'][0]}→{cr['span'][1]} {cr['total_change_pct']:+.1f}%" if cr["total_change_pct"] is not None else ""))
        rk = [x for x in cr["regions"] if x["search_rank"] and not x["is_airport"]]
        hid = max(rk, key=lambda x: x["gap"], default=None)
        low = min(rk, key=lambda x: x["gap"], default=None)
        if hid and low and hid["gap"] > 0 > low["gap"]:
            f.append(f"검색 순위와 카드 매출 순위 차이: {hid['region_name']}은 검색 {hid['search_rank']}위·카드 {hid['rank']}위(관심보다 돈을 더 씀), "
                     f"{low['region_name']}은 검색 {low['search_rank']}위·카드 {low['rank']}위(관심보다 돈을 덜 씀)")
        data["card"] = top
    return f, data


def season_insight(conn, tab: str, season: str, question: str | None, start: str | None, end: str | None, preview: bool) -> dict:
    s0 = SEASON_KEYS.get(season, season)
    if s0 not in ("전체", *SEASONS):
        raise HTTPException(422, "season 은 봄·여름·가을·겨울·전체 (또는 spring·summer·autumn·winter) 중 하나로 주세요.")
    p = period(start, end)
    q = (question or "").strip()
    facts: list[str] = [f"분석 기간: {'최근 3년' if p is None else f'{p[0]} ~ {p[1]}'}(계절연도 {recent_label(p)[0]}~{recent_label(p)[1]}), 계절은 3개월 단위(겨울 = 12월이 속한 해, 2024 겨울 = 2024.12~2025.02)이고 기간 밖 달은 계산에 넣지 않음, "
                        f"코로나 = 2020-02~2022-12"]
    data: dict[str, Any] = {}
    if s0 != "전체":   # 한 계절: 화면과 같은 집계값을 넉넉히
        f, data = (_when_facts if tab == "when" else _where_facts)(conn, s0, start, end)
        facts += f
    elif tab == "when":   # 4계절 한눈에: 계절마다 한 줄
        rows = monthly_rows(conn)
        summ = season_summary(rows, p)   # 기간 안의 달만
        per = period_per_day(rows)
        for s in SEASONS:
            rs = [r for r in summ if r["season"] == s and r["season_year"] in recent_years(s, p)]
            if not rs:
                facts.append(f"{s}: 고른 기간 안에 자료 없음")
                continue
            last = rs[-1]
            pp_ = {x["period"]: x["per_day"] for x in per[s]}
            cmp_ = ", ".join(x for x in [f"전년 대비 {last['vs_prev_pct']:+.1f}%" if last["vs_prev_pct"] is not None else "",
                                         f"2019 대비 {last['vs_2019_pct']:+.1f}%" if last["vs_2019_pct"] is not None else ""] if x)
            facts.append(f"{s}: 분석 기간 1일 평균 {round(st.mean(r['per_day'] for r in rs)):,}명, {last['season_year']} {s}{' (기간 안 일부 달만)' if last['is_partial'] else ''} {last['per_day']:,}명"
                         + (f" ({cmp_})" if cmp_ else "") + f", 외국인 비중 {last['foreign_pct']}%, 코로나 전 {pp_['코로나 전']:,} → 코로나 {pp_['코로나']:,} → 회복기 {pp_['회복기']:,}명/일")
            data[s] = {"last": last, "periods": per[s]}
    else:
        W = where_data(conn, SEASONS, p)
        for s in SEASONS:
            facts.append(f"{s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in W["top"][s][:5]))
            facts.append(f"{s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in W["lift"][s][:3]))
            data[s] = {"top": W["top"][s][:5], "lift": W["lift"][s][:3]}
    task = (f"담당자 질문: \"{q}\" — 아래 숫자로만 이 질문에 답하고, 관광 기관이 할 일을 제안해." if q
            else SEASON_ROLE_TASK[tab] + (f" ({s0} 기준)" if s0 != "전체" else ""))
    prompt = build_season_prompt(task, facts, WHERE_CAUTION if tab == "where" else "")
    out = answer(f"season-{tab}", {"tab": tab, "season": s0, "question": q or None, "recent": recent_label(p)}, data, prompt, preview)
    out["facts"] = facts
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
