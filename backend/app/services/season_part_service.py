"""'그래서' 자리의 AI 인사이트: 화면 한 칸의 주제 하나만 보고 날씨와 관광이 함께 움직였는지 읽어 줌 (2026-12-23 최글라라). DB를 모릅니다.

화면 전체 해설(season_insight_service.py)과 다른 점: 고른 기간 · 계절 · 종합 비교 스위치 · 고른 유형 조건에서 '그 칸의 숫자'만 근거로 보냅니다.
- 언제 왐서: mon 달과 해마다 · wx 어떤 날씨와 관계있나 · plan 어느 달에 무엇을
- 어디 감나: spots 검색 ↔ 동선 · age 연령대 · card 관심과 소비 · kind 찾는 유형 · wkind 날씨에 따라 바뀌는 유형
wc = correlation_service.weather_correlation 결과 {months, visitors, factors[{key, label, unit, values, by_season}]}
"""
import re
from collections import defaultdict
from collections.abc import Callable
from math import sqrt
from statistics import mean, median
from typing import Any

from app.services import insight_service, season_place_service as place_svc, season_weather_service as weather_svc
from app.services import season_where_service as where_svc
from app.services.correlation_service import ALL, MIN_N, correlate
from app.services.season_calc import SEASONS, season_of
from app.services.season_insight_service import SEASON_CAUTION, SEASON_ROLE, WHERE_CAUTION, period_line
from app.services.season_period import NoData, Period, is_covid, span_years
from app.services.season_where_service import AGES, KINDS, Search, kind_of

Facts = list[str]
Series = dict[str, float]   # {연월: 값}
Items = list[tuple[str, Series]]   # 날씨와 짝지어 볼 것: (이름, 월별 값)
Rel = tuple[str, dict[str, tuple]]   # (이름, {날씨: (그대로 r, 우연 기준, 같은 달끼리 r, 우연 기준)})

WHEN_PARTS = ("mon", "wx", "plan")
WHERE_PARTS = ("spots", "age", "card", "kind", "wkind")
TOPIC = {
    "mon": "{s} 달마다 입도객이 평소보다 많고 적었던 것과 그달 날씨", "wx": "{s}에 입도객과 관계있는 날씨",
    "plan": "{s} 달마다 붐빔·한산함과 조심할 날씨", "spots": "{s}에 많이 검색한 관광지·동선 중심 관광지와 날씨",
    "age": "{s} 연령대별로 찾는 관광지와 날씨", "card": "{s} 동네별 관심(검색)과 카드 소비, 그리고 날씨",
    "kind": "{s}에 찾는 관광지 유형과 날씨", "wkind": "날씨에 따라 {k} 검색 비중이 달라지는지",
}
TASK = ("화면의 한 칸 '{t}'만 보고 해석해 줘: ① 어떤 날씨일 때 관광(입도객·검색·소비)이 어떻게 달랐는지 ② 우연일 수 있는 크기인지, 같은 달끼리 비교해도 남는 관계인지. "
        "상관을 원인처럼 쓰지 마. 관계가 약하면 약하다고 말해. 상관계수 숫자 대신 '함께 늘었다·줄었다·뚜렷하지 않다'로 쉽게 풀어 써.")
TONE = {   # 답이 마음에 안 들 때 '다시 묻기'로 고르는 조건 (화면: 더 쉽게 · 할 일 위주로 · 근거 숫자만으로)
    "easy": " 통계 용어를 쓰지 말고 처음 보는 사람도 알 수 있는 쉬운 말로 써.",
    "todo": " summary 는 기관이 언제·어디서·무엇을 준비할지 중심으로 써.",
    "numbers": " 근거 데이터에 적힌 숫자만 그대로 옮겨 써. 계산하거나 어림한 숫자는 쓰지 마.",
}
MAX_CHARS = 1000   # 해석 글의 최대 길이 (화면은 그 칸 안에서 스크롤)
OUTPUT_RULE = (
    "반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마. 전체 답은 1,000자 이내.\n"
    '{"basis": [해석에 쓴 근거 데이터 번호 2~4개], "summary": "해석 4~7문장, 700자 이내. 첫 문장에 결론", '
    '"actions": ["기관이 할 일 한 문장(60자 이내)", "두 번째 할 일"]}\n'
    "basis 는 위 [근거 데이터]의 [번호] 중 실제로 쓴 것. actions 는 2개. "
    "문장 안에는 영어 단어·키 이름·코드·기호와 [번호]를 쓰지 말고 한국어로만 써."
)
LONG_RULE = "\n\n아주 중요: 계산 과정 없이 바로 JSON만. summary는 700자를 넘기지 마."
TOPIC_WX = ("avg_temp_c", "rain_days", "max_gust_ms", "heatwave_days", "freezing_days")   # 검색·소비와 짝지을 날씨 (그 계절에 뜻이 있는 것만)


# ── 공통 계산 ──
def _won(n: float) -> str:
    return f"{round(n):,}명"


def _r(x: float | None) -> str:
    return "계산 불가" if x is None else f"{x:+.2f}"


def _month(ym: str) -> str:
    return f"{ym[:4]}년 {int(ym[5:])}월"


def _values(f: dict, months: list[str]) -> Series:
    return {m: v for m, v in zip(months, f["values"]) if v is not None}


def _season_months(months: list[str], s: str) -> list[str]:
    return [m for m in months if s in (ALL, season_of(int(m[5:])))]


def _top_factors(wc: dict, s: str, n: int) -> list[dict]:
    """그 계절 달만으로 낸 r 이 큰 날씨부터"""
    ok = [f for f in wc["factors"] if f["by_season"].get(s, {}).get("raw") is not None]
    return sorted(ok, key=lambda f: -abs(f["by_season"][s]["raw"]))[:n]


def visitor_r(wc: dict, s: str, n: int = 4) -> Facts:
    """입도객 × 날씨 상관 한 줄"""
    fs = _top_factors(wc, s, n)
    name = "종합(기간 안 모든 달)" if s == ALL else f"{s} 달만"
    if not fs:
        return [f"{name} 입도객 × 날씨 상관: 달이 {MIN_N}달보다 적어 계산하지 않음"]
    c = fs[0]["by_season"][s]
    return [f"{name} 입도객 × 날씨 상관 r({c['n']}달, 절댓값이 {c['chance']}보다 작으면 우연일 수 있음, 그대로 / 같은 달끼리 비교): "
            + ", ".join(f"{f['label']} {_r(f['by_season'][s]['raw'])} / {_r(f['by_season'][s]['same_month'])}" for f in fs)]


def series_r(name: str, series: Series, wc: dict, s: str) -> str | None:
    """검색 수·카드 매출 같은 월별 값 × 날씨 상관 (그 계절 달만). 달이 모자라면 None"""
    out, n, chance = [], 0, None
    for f in wc["factors"]:
        if f["key"] in TOPIC_WX and s in f["by_season"]:
            c = correlate(series, _values(f, wc["months"]), s)
            if c["raw"] is not None:
                n, chance = c["n"], c["chance"]
                out.append((abs(c["raw"]), f"{f['label']} {_r(c['raw'])} / {_r(c['same_month'])}"))
    if not out:
        return None
    return f"{name} × 날씨 상관 r({s} {n}달, 절댓값이 {chance}보다 작으면 우연일 수 있음, 그대로 / 같은 달끼리 비교): " + ", ".join(t for _, t in sorted(out, reverse=True)[:3])


def _all_series_r(items: Items, what: str, wc: dict, s: str) -> Facts:
    fs = [t for name, v in items if (t := series_r(name + what, v, wc, s))]
    return fs or [f"날씨와의 상관: 기간 안 {s} 자료가 {MIN_N}달보다 적어 계산하지 않음"]


# ── 언제 왐서 ──
def _same_month_base(v: Series, months: list[str]) -> Series | None:
    """달마다 '평소' = 같은 달 평균 (코로나 달은 뺌, 두 해가 안 되면 코로나 달도). 같은 달이 한 번뿐이면 None. 화면(when.js monthBoard)과 같은 기준"""
    out = {}
    for m in months:
        same = [x for x in months if x[5:] == m[5:]]
        clean = [x for x in same if not is_covid(x)]
        use = clean if len(clean) > 1 else same
        if len(use) < 2:
            return None
        out[m] = mean(v[x] for x in use)
    return out


def _month_order(v: Series, ms: list[str]) -> tuple[Series | None, Series, list[str]]:
    """(평소 값, 달마다 평소보다 몇 %, 평소보다 많이 온 달부터). 순서는 코로나 달을 뺌"""
    base, avg = _same_month_base(v, ms), mean(v[m] for m in ms)
    dev = {m: 100 * (v[m] / (base[m] if base else avg) - 1) for m in ms}
    pool = [m for m in ms if not is_covid(m)]
    return base, dev, sorted(pool if len(pool) > 1 else ms, key=lambda m: -dev[m])


def mon_facts(s: str, wc: dict, compare: bool) -> Facts:
    v = dict(zip(wc["months"], wc["visitors"]))
    ms = _season_months(wc["months"], s)
    if not ms:
        return [f"고른 기간 안에 {s} 자료가 없음"]
    avg, total = mean(v[m] for m in ms), mean(v.values())
    base, dev, order = _month_order(v, ms)
    f = [f"{s} 월평균 입도객 {_won(avg)} ({len(ms)}달)" + (f", 기간 안 모든 달 평균 {_won(total)}보다 {100 * (avg / total - 1):+.1f}%" if len(v) > len(ms) else "")]
    label = "같은 달 평균" if base else f"{s} 평균"
    top = _top_factors(wc, s, 3)
    for title, m in (("가장 많이", order[0]), ("가장 적게", order[-1])) if len(order) > 1 else (("하나뿐인", order[0]),):
        wx = []
        for x in top:
            w = _values(x, wc["months"])
            same = [w[k] for k in ms if k in w and (not base or k[5:] == m[5:])]
            if m in w and same:
                wx.append(f"{x['label']} {w[m]:.1f}{x['unit']}({label} {mean(same):.1f}{x['unit']})")
        f.append(f"{label}보다 {title} 온 달: {_month(m)} {_won(v[m])}, {dev[m]:+.1f}%" + (" · 그달 날씨 " + ", ".join(wx) if wx else ""))
    f += visitor_r(wc, s)
    return f + (_calendar(wc, v, total) + visitor_r(wc, ALL) if compare else [])


def _calendar(wc: dict, v: Series, total: float) -> Facts:
    """종합 비교: 1~12월 평균이 기간 평균보다 얼마나 많고 적은가"""
    by = {m: [v[k] for k in v if int(k[5:]) == m] for m in range(1, 13)}
    return ["종합 비교, 1~12월 월평균 입도객이 기간 평균보다: " + ", ".join(f"{m}월 {100 * (mean(a) / total - 1):+.1f}%" for m, a in by.items() if a)]


def _half_months(f: dict, wc: dict, s: str) -> tuple[list[str], list[str]] | None:
    """그 날씨가 (약한 절반 달, 강한 절반 달). 가운데 값과 같은 달은 뺌"""
    w = _values(f, wc["months"])
    ms = [m for m in _season_months(wc["months"], s) if m in w]
    if len(ms) < 4:
        return None
    mid = median(w[m] for m in ms)
    lo, hi = [m for m in ms if w[m] < mid], [m for m in ms if w[m] > mid]
    return None if len(lo) < 2 or len(hi) < 2 else (lo, hi)


def _half_means(f: dict, wc: dict, s: str) -> tuple[float, float, int, int] | None:
    """그 날씨가 약한 절반 달 / 강한 절반 달의 평균 입도객과 달 수 (가운데 값과 같은 달은 뺌). 화면(when.js half)과 같은 계산"""
    if (h := _half_months(f, wc, s)) is None:
        return None
    v = dict(zip(wc["months"], wc["visitors"]))
    lo, hi = [v[m] for m in h[0]], [v[m] for m in h[1]]
    return mean(lo), mean(hi), len(lo), len(hi)


def _halves(f: dict, wc: dict, s: str) -> str | None:
    h = _half_means(f, wc, s)
    return h and f"{f['label']} 값이 작은 {h[2]}달 평균 {_won(h[0])} → 큰 {h[3]}달 평균 {_won(h[1])} ({100 * (h[1] / h[0] - 1):+.1f}%)"


ASK_WX = (("폭염", "heatwave_days"), ("열대야", "tropical_night_days"), ("장마", "monsoon_days"), ("비 온", "rain_days"), ("비 오", "rain_days"), ("강수", "rain_days"), ("바람", "max_gust_ms"), ("영하", "freezing_days"))   # 질문에 나온 말 → 날씨


def question_facts(s: str, wc: dict, question: str | None) -> Facts:
    """질문에 날씨 이름이 있으면 '그 날씨가 많았던 달 · 적었던 달이 어떤 달인지'. 함께 나타난 것만 말하고 원인은 정하지 않음"""
    key = next((k for word, k in ASK_WX if word in (question or "")), None)
    f = next((x for x in wc["factors"] if x["key"] == key and s in x["by_season"]), None)
    h = f and _half_months(f, wc, s)
    if not h:
        return []
    v, w = dict(zip(wc["months"], wc["visitors"])), _values(f, wc["months"])
    show = lambda ms: ", ".join(f"{_month(m)}({f['label']} {w[m]:.1f}{f['unit']}, {_won(v[m])})" for m in ms)  # noqa: E731
    out = [f"질문한 날씨 · {_halves(f, wc, s)}", f"질문한 날씨 · {f['label']} 많은 달: {show(h[1])}", f"질문한 날씨 · {f['label']} 적은 달: {show(h[0])}"]
    clean = [m for m in _season_months(wc["months"], s) if m in w and not is_covid(m)]
    pairs = [(a, b) for a in clean for b in clean if a[5:] == b[5:] and int(b[:4]) == int(a[:4]) + 1]
    if pairs:
        out.append("질문한 날씨 · 코로나 뒤 같은 달끼리: " + " / ".join(f"{_month(a)} → {_month(b)} {f['label']} {w[a]:.1f}{f['unit']} → {w[b]:.1f}{f['unit']}, 입도객 {100 * (v[b] / v[a] - 1):+.1f}%" for a, b in pairs))
    return out + ["질문한 날씨 · 휴가철·방학·연휴·축제·항공편 자료는 이 근거에 없음. 이유로 말할 때는 '가능성'으로만"]


def wx_facts(s: str, wc: dict, compare: bool) -> Facts:
    f = visitor_r(wc, s, 5)
    f += [f"{s} 입도객 비교 · {t}" for x in _top_factors(wc, s, 4) if (t := _halves(x, wc, s))]
    if compare:
        f += visitor_r(wc, ALL, 5)
        f += [f"종합 입도객 비교 · {t}" for x in _top_factors(wc, ALL, 2) if (t := _halves(x, wc, ALL))]
    return f


def plan_facts(s: str, wc: dict, compare: bool) -> Facts:
    v = dict(zip(wc["months"], wc["visitors"]))
    if not v:
        return ["고른 기간 안에 자료가 없음"]
    total = mean(v.values())
    by: dict[int, list[str]] = defaultdict(list)
    for m in wc["months"]:
        by[int(m[5:])].append(m)
    f = []
    for mo, ks in sorted(by.items(), key=lambda x: (x[0] % 12, x[0])):
        if not compare and season_of(mo) != s:
            continue
        d = 100 * (mean(v[k] for k in ks) / total - 1)
        keys = ("rain_days", "max_gust_ms", {"여름": "heatwave_days", "겨울": "freezing_days"}.get(season_of(mo)))
        wx = [f"{x['label']} {mean(a):.1f}{x['unit']}" for x in wc["factors"] if x["key"] in keys and (a := [w for k, w in _values(x, wc["months"]).items() if k in ks])]
        f.append(f"{mo}월({len(ks)}해 평균) 입도객 {_won(mean(v[k] for k in ks))}, 기간 평균보다 {d:+.1f}% ({'붐비는 달' if d >= 5 else '한산한 달' if d <= -5 else '보통'})" + (" · " + ", ".join(wx) if wx else ""))
    return f + visitor_r(wc, s) + (visitor_r(wc, ALL) if compare else [])


# ── 어디 감나 ──
def _monthly_by(rows: list[dict], key: Callable[[dict], str | None]) -> dict[str, Series]:
    """검색 행을 이름표마다 {연월: 검색 수} 로"""
    out: dict[str, Series] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        if (k := key(r)) is not None:
            out[k][r["ym"]] += r["n"]
    return out


def spots_facts(s: str, sr: Search, search: list[dict], center: list[dict], wc: dict) -> tuple[Facts, Items]:
    top = where_svc.where_data(sr, [s])["top"][s][:5]
    if not top:
        return [f"고른 기간 안에 {s} 검색 자료가 없음"], []
    f = [f"{s} 검색 Top 5(관심도): " + ", ".join(f"{x['name']}({x['kind']}) {x['n']:,}회" for x in top)]
    cs = place_svc.center_spots(center, s, 5, sr.p)["seasons"][s]["top"]
    if cs:
        both = [x["name"] for x in top if x["name"] in {c["name"] for c in cs}]
        f.append(f"{s} 동선 중심 Top 5(내비게이션, 방문객 수 아님): " + ", ".join(x["name"] for x in cs) + f" · 둘 다 든 곳: {', '.join(both) or '없음'}")
    by = _monthly_by([r for r in search if r["age"] == "전체"], lambda r: r["name"])
    items = [(x["name"], by[x["name"]]) for x in top]
    return f + _all_series_r(items, " 검색 수", wc, s), items


def age_facts(s: str, sr: Search, search: list[dict], wc: dict) -> tuple[Facts, Items]:
    age = where_svc.where_data(sr, [s])["by_age"][s]
    f = [f"{s} 연령대별 검색 Top 3: " + " / ".join(f"{a} {', '.join(age[a])}" for a in AGES if age[a])] if any(age.values()) else [f"고른 기간 안에 {s} 연령대 자료가 없음"]
    by = _monthly_by(search, lambda r: r["age"] if r["age"] in AGES else None)
    items = [(a, by[a]) for a in AGES if a in by]
    return f + _all_series_r(items, " 검색 수", wc, s), items


def card_facts(s: str, sr: Search, cards: list[dict], wc: dict) -> tuple[Facts, Items]:
    rs = [x for x in place_svc.card_region(cards, sr, s, "내국인 관광객", 5)["seasons"][s]["regions"] if not x["is_airport"]]
    if not rs:
        return [f"고른 기간 안에 {s} 지역 카드 자료가 없음"], []
    f = [f"{s} 카드 매출 상위 동네(공항 용담2동 제외): " + ", ".join(f"{x['region_name']} {x['sales_eok']:,.0f}억 원({x['main_industry']} {x['main_industry_pct']}%)" for x in rs[:4])]
    rk = [x for x in rs if x["search_rank"]]
    if len(rk) >= 4:
        hid, low = max(rk, key=lambda x: x["gap"]), min(rk, key=lambda x: x["gap"])
        f.append(f"관심과 소비 순위 차이: {hid['region_name']} 검색 {hid['search_rank']}위·카드 {hid['rank']}위, {low['region_name']} 검색 {low['search_rank']}위·카드 {low['rank']}위")
    sales: dict[str, Series] = defaultdict(lambda: defaultdict(float))
    airport = place_svc.AIRPORT
    for r in cards:
        if r["region"] not in airport:
            sales["제주 전체(공항 제외)"][r["ym"]] += r["krw"]
            sales[r["region"]][r["ym"]] += r["krw"]
    items = [(n, sales[n]) for n in ["제주 전체(공항 제외)", *[x["region_name"] for x in rs[:3]]]]
    return f + _all_series_r(items, " 카드 매출", wc, s), items


def _kind_share(search: list[dict]) -> dict[str, Series]:
    """유형 → {연월: 그달 전체 검색 중 비중(%)}"""
    by, tot = _monthly_by(search, lambda r: kind_of(r["name"])), defaultdict(float)
    for r in search:
        tot[r["ym"]] += r["n"]
    return {k: {m: 100 * by[k].get(m, 0) / t for m, t in tot.items() if t} for k in KINDS}


def _kind_avg(sr: Search, s: str) -> dict[str, float]:
    """석 달이 다 있는 해들의 평균 비중 (없으면 있는 해). 화면(where.js kindAvg)과 같은 기준"""
    ks = [x for x in where_svc.where_data(sr, [s])["kind_share"]]
    ys = span_years(sr.months, s, sr.p)
    use = [x for x in ks if x["sy"] in ys] or ks
    return {k: mean(x[k] for x in use) for k in KINDS} if use else {}


def kind_facts(s: str, sr: Search, search: list[dict], wc: dict, compare: bool) -> tuple[Facts, Items]:
    a = _kind_avg(sr, s)
    if not a:
        return [f"고른 기간 안에 {s} 검색 자료가 없음"], []
    top = sorted(KINDS, key=lambda k: -a[k])[:4]
    f = [f"{s} 관광지 유형별 검색 비중: " + ", ".join(f"{k} {a[k]:.1f}%" for k in top)]
    if compare and all(q := {x: _kind_avg(sr, x) for x in SEASONS}.values()):
        f.append("종합(4계절 평균) 비중: " + ", ".join(f"{k} {mean(x[k] for x in q):.1f}%" for k in top))
    share = _kind_share([r for r in search if r["age"] == "전체"])
    items = [(k, share[k]) for k in top[:3]]
    return f + _all_series_r(items, " 검색 비중", wc, s), items


def wkind_facts(kind: str | None, search: list[dict], wx: dict[str, dict], p: Period) -> tuple[Facts, list[Rel]]:
    """유형 하나 × 날씨 3가지 (코로나 뒤 달만, 화면과 같은 계산)"""
    rows, f = [r for r in search if r["age"] == "전체"], []
    try:
        res = [weather_svc.weather_kind(rows, wx, w, "전체", p) for w in weather_svc.WEATHER_KIND_METRIC]
    except NoData as e:
        return [str(e)], []
    k = kind or max(res[0]["kinds"], key=lambda x: mean(x["monthly_share_pct"]))["kind"]
    one = [next(x for x in d["kinds"] if x["kind"] == k) for d in res]
    sh = one[0]["monthly_share_pct"]
    hi, lo = max(sh), min(sh)
    f.append(f"{k} 검색 비중은 {sh.index(hi) + 1}월에 가장 많고({hi}%) {sh.index(lo) + 1}월에 가장 적음({lo}%), 코로나 뒤 {res[0]['n_months']}달")
    f += [f"{k} 검색 비중 × {d['label']} 상관 r: 1~12월 흐름끼리 {_r(x['r_season'])}, 같은 달끼리 비교 {_r(x['r_dev'])} (같은 달끼리 값이 0에 가까우면 날씨보다 휴가철·꽃철 영향일 수 있음)" for d, x in zip(res, one)]
    rel = {d["label"]: (x["r_season"], round(1.96 / sqrt(12), 2), x["r_dev"], round(1.96 / sqrt(d["n_months"]), 2)) for d, x in zip(res, one) if x["r_season"] is not None}
    return f, [(k, rel)]


# ── AI 없이 숫자로 만든 해석 (AI가 늦거나 안 될 때 화면이 대신 보여 줌, 2026-12-23) ──
WHAT = {"spots": " 검색", "age": " 검색", "card": " 카드 매출", "kind": " 검색 비중", "wkind": " 검색 비중"}   # 이름 뒤에 붙이는 말
COUNT = {"spots": "곳", "card": "곳", "age": "개 연령대", "kind": "개 유형"}   # 몇 곳 중 몇 곳
SUBJECT = {"spots": "관광지 검색", "age": "연령대별 검색", "card": "카드 매출", "kind": "유형별 검색 비중"}


def _josa(word: str, a: str, b: str) -> str:
    """받침이 있으면 a, 없으면 b (괄호 안은 빼고 봄)"""
    last = re.sub(r"\([^)]*\)", "", word).strip()[-1]
    return word + (a if "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 else b)


def _is(value: str) -> str:
    """'14.0일이에요' · '3.9m/s예요'"""
    return value + ("이에요" if value.endswith(("일", "시간")) else "예요")


def _high(label: str, wc: dict) -> str:
    """값이 큰 달을 부르는 말. 화면(when.js hiW)과 같음"""
    unit = next((f["unit"] for f in wc.get("factors", []) if f["label"] == label), "mm" if "강수" in label else "℃")
    return "높은" if unit in ("℃", "m/s", "%") else "많은"


def relations(items: Items, wc: dict, s: str, keys: tuple[str, ...] | None = None) -> list[Rel]:
    """이름마다 날씨별 상관. keys 를 주면 그 날씨만"""
    out = []
    for name, series in items:
        one = {}
        for f in wc["factors"]:
            if s in f["by_season"] and (keys is None or f["key"] in keys):
                c = correlate(series, _values(f, wc["months"]), s)
                if c["raw"] is not None:
                    one[f["label"]] = (c["raw"], c["chance"], c["same_month"], c["chance"])
        out.append((name, one))
    return out


def plain(part: str, s: str, compare: bool, wc: dict, rels: list[Rel]) -> str | None:
    """상관 숫자를 정해진 규칙으로 문장으로 바꿈. 상관을 낼 달이 모자라면 None.
    ① 우연 수준을 넘은 이름이 가장 많은 날씨 하나를 고름 (같은 달끼리 비교해도 남는 것 먼저) ② 같은 달끼리도 그런지 ③ 그 날씨의 실제 값"""
    rels = [(n, r) for n, r in rels if r]
    if not rels:
        return None
    scope = ALL if compare and part in WHEN_PARTS else s
    who = "코로나 뒤 달로 보면" if part == "wkind" else "기간 전체로 보면" if scope == ALL else f"{s}엔"
    groups: dict[tuple[str, int], list[tuple[str, float, bool]]] = defaultdict(list)
    for name, r in rels:
        for label, (raw, c1, same, c2) in r.items():
            if abs(raw) >= c1:
                sign = 1 if raw > 0 else -1
                groups[label, sign].append((name, abs(raw), same is not None and same * sign >= c2))
    if not groups:
        subject = "입도객" if part in WHEN_PARTS else f"{rels[0][0]} 검색 비중" if part == "wkind" else SUBJECT[part]
        return f"{who} {_josa(subject, '과', '와')} 뚜렷하게 함께 움직인 날씨가 없어요. 날씨만 보고 정하기보다 다른 이유도 함께 살펴보세요."
    (label, sign), hit = max(groups.items(), key=lambda g: (sum(x[2] for x in g[1]), len(g[1]), mean(x[1] for x in g[1])))
    stay, what, cnt = [n for n, _, ok in hit if ok], WHAT.get(part, ""), COUNT.get(part, "개")
    names = lambda xs: "·".join(xs[:3]) + (f" 등 {len(xs)}{cnt}" if len(xs) > 3 else "")  # noqa: E731
    head = f"{who} {_josa(label, '이', '가')} {_high(label, wc)} 달일수록 {_josa(names([n for n, *_ in hit]) + what, '이', '가')} 함께 {'늘었' if sign > 0 else '줄었'}"
    if not stay:
        text = head + "지만, 같은 달끼리 비교하면 뚜렷하지 않아 휴가철 같은 계절 영향일 수 있어요."
    elif len(stay) == len(hit):
        text = head + "고, 같은 달끼리 비교해도 그래요."
    else:
        text = head + f"어요. 같은 달끼리 비교해도 그런 것은 {names(stay)}{'이에요' if _josa(names(stay), '1', '0')[-1] == '1' else '예요'}."
    if len(rels) > len(hit):
        text += f" ({len(rels)}{cnt} 중 {len(hit)}{cnt[0]})"
    return text + (f" {d}" if part in WHEN_PARTS and (d := _detail(part, scope, label, wc)) else "")


def _detail(part: str, scope: str, label: str, wc: dict) -> str | None:
    """고른 날씨의 실제 값 한 문장: mon 가장 적게 온 달 · wx 반씩 나눈 달 · plan 한산한 달과 붐비는 달"""
    f = next(x for x in wc["factors"] if x["label"] == label)
    v, w, u = dict(zip(wc["months"], wc["visitors"])), _values(f, wc["months"]), f["unit"]
    ms = [m for m in _season_months(wc["months"], scope) if m in w]
    if part == "wx":
        h = _half_means(f, wc, scope)
        return h and f"{_josa(label, '이', '가')} {_high(label, wc)} 절반의 달은 나머지 절반보다 입도객이 {abs(100 * (h[1] / h[0] - 1)):.1f}% {'많' if h[1] > h[0] else '적'}았어요."
    if part == "mon":
        base, dev, order = _month_order(v, ms)
        low = order[-1]
        usual = mean(w[m] for m in ms if not base or m[5:] == low[5:])
        return f"평소보다 가장 적게 온 {_month(low)}({dev[low]:+.1f}%)의 {_josa(label, '은', '는')} {w[low]:.1f}{u}, 평소엔 " + _is(f"{usual:.1f}{u}") + "."
    by: dict[int, list[str]] = defaultdict(list)
    for m in ms:
        by[int(m[5:])].append(m)
    if len(by) < 2:
        return None
    rank = sorted(by, key=lambda m: mean(v[k] for k in by[m]))
    a, b = rank[0], rank[-1]
    return f"가장 한산한 {a}월의 {_josa(label, '은', '는')} {mean(w[k] for k in by[a]):.1f}{u}, 가장 붐비는 {b}월은 " + _is(f"{mean(w[k] for k in by[b]):.1f}{u}") + "."


# ── 답 만들기 ──
def _cap(text: str) -> str:
    """AI가 길이를 어겨도 1,000자 안에서 끝난 문장까지만"""
    if len(text) <= MAX_CHARS:
        return text
    cut = text[:MAX_CHARS]
    end = max(cut.rfind(x) for x in (". ", "요.", "다."))
    return cut[:end + 2].strip() if end > 0 else cut


def n_months(part: str, s: str, compare: bool, wc: dict) -> int:
    """날씨와의 관계를 읽는 데 쓴 달 수. 종합 비교는 날씨 상관도 모든 달로 내는 언제 왐서 칸에서만 기간 전체로 셈"""
    return len(_season_months(wc["months"], ALL if compare and part in WHEN_PARTS else s))


def n_kind_months(search: list[dict], wx: dict[str, dict]) -> int:
    """wkind 칸은 계절이 아니라 코로나 뒤 모든 달을 씀"""
    return len({r["ym"] for r in search if not is_covid(r["ym"])} & set(wx))


def insight(part: str, s: str, compare: bool, kind: str | None, p: Period, facts: Facts, months: int, text: str | None, preview: bool,
            before_ai: Callable[[], None], tone: str | None = None) -> dict[str, Any]:
    """그 칸의 근거 → 프롬프트 → AI 답. before_ai = AI를 부르기 직전에 할 일 (라우터가 DB 세션 닫기를 넘김)
    달이 MIN_N 보다 적으면 관계를 말할 수 없으므로 AI를 부르지 않고 result = None (화면이 기간을 넓혀 달라고 안내)
    text = AI 없이 숫자로 만든 해석. AI가 3초 안에 답하지 않거나 실패하면 화면이 이것을 보여 줌"""
    topic = TOPIC[part].format(s=s, k=kind or "관광지 유형")
    lines = [period_line(p), *facts]
    if part in WHERE_PARTS and part != "wkind" and where_svc.has_gap(p):   # wkind 는 코로나 뒤(2024~) 달만 씀
        lines.append(where_svc.GAP_NOTE)
    prompt = insight_service.numbered_prompt(SEASON_ROLE, TASK.format(t=topic) + TONE.get(tone or "", ""), lines, SEASON_CAUTION + (WHERE_CAUTION if part in WHERE_PARTS else ""), OUTPUT_RULE)
    before_ai()
    params = {"part": part, "season": s, "compare": compare, "kind": kind, "tone": tone, "start": p[0], "end": p[1]}
    data = {"months": months, "min_months": MIN_N, "plain": text if months >= MIN_N else None}
    out = insight_service.answer_with_evidence(f"season-part-{part}", params, data, prompt, lines, preview or months < MIN_N, LONG_RULE)
    if out["result"]:
        out["result"]["summary"] = _cap(out["result"]["summary"])
    out["period"] = {"start": p[0], "end": p[1], "label": f"{p[0].replace('-', '.')}~{p[1].replace('-', '.')}"}
    return out
