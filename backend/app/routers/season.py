"""계절별 관광 추이 API (담당: 최글라라 · 대시보드 '언제 오나' · '어디 가나'). 명세: docs/04_API_명세.md

공통 규칙
- 기간 2018-01 ~ 2026-10. 계절 = 3~5 / 6~8 / 9~11 / 12~2, 12월은 다음 해 겨울(계절연도 season_year)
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
PERIODS = [("코로나 전", 2018, 2019), ("코로나", 2020, 2022), ("회복기", 2023, 2026)]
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
    return y + 1 if m == 12 else y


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
        prev, base = agg.get((sy - 1, s)), agg.get((2019, s))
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
        for name, a, b in PERIODS:
            xs = [r for r in rows if season_of(int(r["year_month"][5:])) == s and a <= season_year(int(r["year_month"][:4]), int(r["year_month"][5:])) <= b]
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


def recent_sum(agg, s: str, age: str = "전체") -> dict[str, float]:
    t: dict[str, float] = defaultdict(float)
    for sy in range(RECENT[0], RECENT[1] + 1):
        for n, v in agg[(sy, s, age)].items():
            t[n] += v
    return t


def where_data(conn, seasons: list[str]) -> dict[str, Any]:
    agg, months, region_of = spot_agg(conn)
    kinds = {n: kind_of(n) for n in region_of}
    W: dict[str, Any] = {"kinds": KINDS}
    W["top"] = {s: [{"name": n, "n": round(v), "region": region_of[n], "kind": kinds[n]}
                    for n, v in sorted(recent_sum(agg, s).items(), key=lambda x: -x[1])[:10]] for s in seasons}
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in recent_sum(agg, s).items():
            allt[n] += v
    top60 = [n for n, _ in sorted(allt.items(), key=lambda x: -x[1])[:60]]
    tot_all = sum(allt[n] for n in top60)
    W["lift"] = {}
    for s in seasons:
        rs = recent_sum(agg, s); ts = sum(rs.get(n, 0) for n in top60)
        lst = [{"name": n, "lift": round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2), "region": region_of[n], "kind": kinds[n]} for n in top60 if rs.get(n, 0) > 0]
        W["lift"][s] = sorted(lst, key=lambda x: -x["lift"])[:6]
    W["by_age"] = {s: {a: [n for n, _ in sorted(recent_sum(agg, s, a).items(), key=lambda x: -x[1])[:3]] for a in AGES} for s in seasons}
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

    W["region"] = {s: {"recent": region_share(s, range(RECENT[0], RECENT[1] + 1)), "pre": region_share(s, [2019])} for s in seasons}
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
@router.get("/summary", response_model=list[SeasonRow], summary="계절연도 × 계절 요약 (1일 평균·비중·전년/2019 대비)")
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
    agg, _, region_of = spot_agg(conn)
    ss = pick(season)

    def total(years, only_region):
        t: dict[str, float] = defaultdict(float)
        for s in ss:
            for sy in years:
                for n, v in agg[(sy, s, "전체")].items():
                    if not only_region or region_of[n] == region_name:
                        t[n] += v
        return t

    rec_all, rec_reg = total(range(RECENT[0], RECENT[1] + 1), False), total(range(RECENT[0], RECENT[1] + 1), True)
    pre_all, pre_reg = total([2019], False), total([2019], True)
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
        {"r": region_name, "ms": months, "y0": RECENT[0], "y1": RECENT[1]},
    ).fetchone()
    return {
        "region_name": region_name, "sigungu": info["sigungu"], "coastal_type": info["coastal_type"], "season": season,
        "search_share_pct": share(rec_reg, rec_all), "search_share_2019_pct": share(pre_reg, pre_all),
        "spots": [{"name": n, "kind": kind_of(n), "search": round(v), "rank_in_region": i + 1} for i, (n, v) in enumerate(spots[:8])],
        "kind_share": {k: round(100 * v / tot, 1) for k, v in ks.items()} if tot else {},
        "weather": {"avg_temp_c": round(float(w["t"]), 1) if w["t"] is not None else None, "rain_mm": round(float(w["rn"])) if w["rn"] is not None else None},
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
    facts: list[str] = [f"기간 2018-01 ~ 2026-10, 계절은 3개월 단위(12월은 다음 해 겨울), 최근 = {RECENT[0]}~{RECENT[1]}, 코로나 = 2020-02~2022-12"]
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
            if 2019 in sh and 2025 in sh:
                facts.append(f"{s}이 1년 중 차지하는 비중: 2019 {sh[2019]}% → 2025 {sh[2025]}%")
            data[s] = {"last": last, "periods": per[s]}
    else:
        W = where_data(conn, ss)
        for s in ss:
            facts.append(f"{s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in W["top"][s][:5]))
            facts.append(f"{s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in W["lift"][s][:4]))
            ks = [x for x in W["kind_share"] if x["season"] == s and RECENT[0] <= x["sy"] <= RECENT[1]]
            if ks:
                facts.append(f"{s} 관광지 유형 검색 비중(최근 3년 평균): " + ", ".join(f"{k} {st.mean(x[k] for x in ks):.1f}%" for k in KINDS[:4]))
            data[s] = {"top": W["top"][s][:5], "lift": W["lift"][s][:4]}
        facts.append("검색 수 기준이라 실제 방문객 수가 아님")
    prompt = build_season_prompt(SEASON_ROLE_TASK[tab], facts)
    return answer(f"season-{tab}", {"tab": tab, "season": season}, data, prompt, preview)
