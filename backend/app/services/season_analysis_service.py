"""두 탭(누게 오맨·뭐에 쓰젠)의 데이터 분석: 추세 · 평소와 다른 달 · 두 해 비교 (2026-12-23 김경철).

숫자는 모두 여기서 계산하고 AI 는 이 결과를 글로 풀기만 합니다 (AI 서버가 꺼져 있어도 이 분석은 나옴).

평소와 다른 달을 찾는 방법
  예상값 = 그 해의 수준 × 그 달의 계절 높낮이. 둘 다 고른 기간 안 자료의 중앙값으로 구함(한두 달이 튀어도 덜 흔들림).
  실제값이 예상값과 10% 넘게, 그리고 평소 흔들림(MAD)의 2.5배 넘게 다르면 '평소와 다른 달'.
  같은 달이 기간 안에 3번 이상 있어야 판단함(두 번뿐이면 어느 쪽이 튄 것인지 알 수 없음).
'함께 나타난 것'은 그 달에 같은 방향으로 움직인 자료일 뿐 원인이 아닙니다.
"""
import math
from collections import defaultdict
from statistics import median

from sqlalchemy.orm import Session

from app.repositories import season_context_repository as ctx_repo
from app.repositories import spending_season_repository as spend_repo
from app.repositories import visitor_season_repository as visitor_repo
from app.schemas.season import (
    AnalysisAnomaly, AnalysisCompare, AnalysisCompareRow, AnalysisHeadline, AnalysisIndustry, AnalysisIndustryTrend, AnalysisPoint, AnalysisTrend,
    AnalysisUnusual, SeasonAnalysisResponse,
)
from app.services import visitor_season_service as visitor_svc
from app.services.season_calc import COVID, SEASONS, group_by_season_year, season_of
from app.services.spending_season_service import flow_word

MIN_SAME_MONTH = 3
MIN_DIFF = 10.0             # %
MIN_SPREAD = 2.5            # 평소 흔들림의 몇 배
FOREIGN_OPEN = "2023-01"    # 2020~2022년은 외국인이 거의 끊겨 '평소'를 정할 수 없음
FOREIGN_SPEND_JUMP = "2026-03"   # 데이터랩 외국인 소비 집계 기준 변화 의심 (routers/season.py FOREIGN_JUMP 와 같은 달)
MAX_ITEMS = 4
MAX_INDUSTRIES = 3          # 업종별 추세에서 늘어난·줄어든 업종을 몇 개까지
MIN_INDUSTRY = 0.005        # 전체 하루 소비의 0.5%보다 작은 변화는 뺌 (금액이 아주 작은 업종의 큰 % 를 막음)
AIR_NOTE = "소비 금액과 업종 비중은 항공운송(항공권 결제)을 뺀 값입니다. 해마다 잡히는 금액이 크게 달라 추세를 흐리기 때문입니다."

# 설날·추석 당일 (달력 사실, 팀 DB 에는 명절 표가 없음)
SEOLLAL = {2020: "01-25", 2021: "02-12", 2022: "02-01", 2023: "01-22", 2024: "02-10", 2025: "01-29", 2026: "02-17"}
CHUSEOK = {2020: "10-01", 2021: "09-21", 2022: "09-10", 2023: "09-29", 2024: "09-17", 2025: "10-06", 2026: "09-25"}

# 탭마다 보는 값: (이름, 월별 행의 열쇠, 단위)
SERIES = {
    "who": [("내국인", "dv", "명"), ("외국인", "fv", "명")],
    "what": [("내국인", "ds", "원"), ("외국인", "fs", "원")],
}
NOUN = {"who": "방문객", "what": "관광 소비"}


# ── 글자 모양 ──
def amount(v: float, unit: str) -> str:
    if unit == "원":
        return f"{v / 1e8:,.0f}억 원" if v >= 1e10 else f"{v / 1e8:,.1f}억 원" if v >= 1e8 else f"{v / 1e4:,.0f}만 원" if v >= 1e7 else f"{v / 1e4:,.1f}만 원"
    if unit == "명":
        return f"{v / 1e4:,.1f}만 명" if v >= 1e4 else f"{v:,.0f}명"
    return f"{v:,.1f}{unit}"


def ym_ko(ym: str) -> str:
    return f"{ym[:4]}년 {int(ym[5:])}월"


def pct_text(v: float) -> str:
    return f"{v:+.1f}%"


def _in_covid(ym: str) -> bool:
    return COVID[0] <= ym <= COVID[1]


# ── 평소와 다른 달 ──
def expected(rows: list[dict]) -> dict[str, float]:
    """rows: {year_month, v} → 달마다 예상값 = 그 해 수준 × 그 달의 계절 높낮이 (로그 값의 중앙값을 번갈아 뺌)."""
    xs = {r["year_month"]: math.log(r["v"]) for r in rows if r["v"] and r["v"] > 0}
    month: dict[str, float] = dict.fromkeys({t[5:] for t in xs}, 0.0)
    year: dict[str, float] = dict.fromkeys({t[:4] for t in xs}, 0.0)
    for _ in range(30):
        month = {m: median(v - year[t[:4]] for t, v in xs.items() if t[5:] == m) for m in month}
        year = {y: median(v - month[t[5:]] for t, v in xs.items() if t[:4] == y) for y in year}
    return {t: math.exp(month[t[5:]] + year[t[:4]]) for t in xs}


def unusual(rows: list[dict]) -> tuple[list[dict], set[str]]:
    """→ (평소와 다른 달 [{year_month, value, expected, diff_pct}] 크게 다른 순, 판단할 수 있었던 달)."""
    exp = expected(rows)
    val = {r["year_month"]: r["v"] for r in rows if r["year_month"] in exp}
    count: dict[str, int] = defaultdict(int)
    for t in val:
        count[t[5:]] += 1
    judged = {t for t in val if count[t[5:]] >= MIN_SAME_MONTH}
    if not judged:
        return [], judged
    logs = {t: math.log(val[t] / exp[t]) for t in val}
    spread = 1.4826 * median(abs(logs[t]) for t in judged)
    out = [{"year_month": t, "value": val[t], "expected": exp[t], "diff_pct": round(100 * (val[t] / exp[t] - 1), 1)}
           for t in judged if abs(val[t] / exp[t] - 1) * 100 >= MIN_DIFF and abs(logs[t]) >= MIN_SPREAD * spread]
    return sorted(out, key=lambda x: -abs(math.log(x["value"] / x["expected"]))), judged


def _others(series: dict[str, float], ym: str) -> float | None:
    """고른 기간 안 다른 해 같은 달의 평균."""
    xs = [v for t, v in series.items() if t[5:] == ym[5:] and t != ym]
    return sum(xs) / len(xs) if xs else None


def holiday_reason(ym: str, up: bool, foreign: bool) -> str | None:
    """설(1·2월)·추석(9·10월)이 이 달에 있었는지. 늘었으면 '있었음', 줄었으면 '다른 달에 있었음'만 같은 방향."""
    y, m = int(ym[:4]), ym[5:]
    for name, days, months in (("설·춘절" if foreign else "설", SEOLLAL, ("01", "02")), ("추석", CHUSEOK, ("09", "10"))):
        if m not in months or y not in days or (foreign and name == "추석"):
            continue
        hm, hd = days[y].split("-")
        if (hm == m) == up:
            return f"{name}({int(hm)}월 {int(hd)}일)이 " + ("이 달에 있었음" if up else f"이 달이 아니라 {int(hm)}월에 있었음")
    return None


def _mover(rows: list[dict], ym: str, up: bool, exp_total: float) -> tuple[str, float] | None:
    """어느 항목(국적·업종) 때문에 벌어졌나: 실제값 − (그 달 전체의 예상값 × 다른 해 같은 달의 비중)이 같은 방향으로 가장 큰 항목."""
    by: dict[str, dict[str, float]] = defaultdict(dict)
    total: dict[str, float] = defaultdict(float)
    for r in rows:
        if r["v"] is not None:
            by[r["k"]][r["year_month"]] = r["v"]
            total[r["year_month"]] += r["v"]
    years = [t for t in total if t[5:] == ym[5:] and t != ym and total[t]]
    if not years or ym not in total:
        return None
    diff = [(k, s.get(ym, 0) - exp_total * sum(s.get(t, 0) / total[t] for t in years) / len(years)) for k, s in by.items()]
    diff = [d for d in diff if (d[1] > 0) == up and d[1]]
    return max(diff, key=lambda d: abs(d[1])) if diff else None


def reasons(ym: str, up: bool, foreign: bool, unit: str, ctx: dict[str, dict], parts: list[dict], part_name: str,
            exp_total: float, visitors: dict[str, float] | None = None) -> list[str]:
    """그 달에 같은 방향으로 함께 나타난 것 (없으면 빈 목록). visitors = 소비 탭에서 그 달 방문객의 예상 대비 %."""
    out = []
    if _in_covid(ym):
        out.append("코로나 기간(2020~2023년)에 든 달")
    if h := holiday_reason(ym, up, foreign):
        out.append(h)
    if visitors and ym in visitors and (visitors[ym] > 0) == up and abs(visitors[ym]) >= 3:
        out.append(f"{'외국인' if foreign else '내국인'} 방문객도 예상보다 {pct_text(visitors[ym])}")
    col = lambda k: {t: c[k] for t, c in ctx.items() if k in c}  # noqa: E731
    now, fl = ctx.get(ym, {}), col("flights")
    if "flights" in now and (o := _others(fl, ym)):
        d = 100 * (now["flights"] / o - 1)
        if (d > 0) == up and abs(d) >= 3:
            out.append(f"항공편이 다른 해 같은 달보다 {pct_text(d)}")
    if foreign and "cruise" in now and (o := _others(col("cruise"), ym)):
        d = 100 * (now["cruise"] / o - 1)
        if (d > 0) == up and abs(d) >= 20:
            out.append(f"크루즈 외국인 승객이 다른 해 같은 달보다 {pct_text(d)}")
    if "rain_days" in now and (o := _others(col("rain_days"), ym)) is not None:
        d = now["rain_days"] - o
        if (d < 0) == up and abs(d) >= 3:
            out.append(f"비 온 날이 다른 해 같은 달보다 {abs(d):.0f}일 {'적음' if d < 0 else '많음'}")
    if mv := _mover(parts, ym, up, exp_total):
        out.append(f"{part_name} 중에는 {mv[0]} {'방문객이' if part_name == '국적' else '소비가'} 평소 몫보다 가장 많이 {'늘어남' if up else '줄어듦'}")
    return out


# ── 추세 ──
def _covid_season(p: dict) -> bool:
    return p["start_month"] <= COVID[1] and p["end_month"] >= COVID[0]


def trend_item(name: str, unit: str, pts: list[dict], value) -> AnalysisTrend | None:
    """pts: 석 달이 다 찬 이 계절의 해마다 합계 → 하루 평균 값의 흐름 한 마디. 해가 하나뿐이면 text 가 비어 있음."""
    xs = [(p, value(p)) for p in pts]
    if not xs:
        return None
    vals = [v for _, v in xs]
    w = flow_word(vals, 0.02 * sum(vals) / len(vals))
    return AnalysisTrend(
        name=name, text=w[0] if w else "", direction=w[1] if w else 0,
        points=[AnalysisPoint(season_year=p["season_year"], value=round(v, 1), text=amount(v, unit), covid=_covid_season(p)) for p, v in xs],
    )


# ── 업종별 추세 (뭐에 쓰젠) ──
def _eok(v: float) -> str:
    """업종끼리 바로 견주게 모두 '억 원' (1억보다 작으면 소수 둘째 자리까지)."""
    return f"{v / 1e8:,.1f}억 원" if v >= 1e8 else f"{v / 1e8:.2f}억 원"


def _signed(v: float) -> str:
    return ("+" if v > 0 else "-") + _eok(abs(v))


def industry_trend(who: str, pts: list[dict], rows: list[dict]) -> AnalysisIndustryTrend | None:
    """어떤 업종이 이 계절 소비를 움직였나: 처음 해 → 마지막 해 하루 평균이 많이 늘고 줄어든 업종 (금액 순).
    pts = 석 달이 다 찬 이 계절의 해들, rows = {year_month, k 업종, v 소비}. 해가 하나뿐이면 None."""
    if len(pts) < 2:
        return None
    day: dict[str, list[float]] = {}
    for i, p in enumerate(pts):
        for r in rows:
            if p["start_month"] <= r["year_month"] <= p["end_month"]:
                day.setdefault(r["k"], [0.0] * len(pts))[i] += (r["v"] or 0) / p["days"]
    if not day:
        return None

    def points(vals):
        return [AnalysisPoint(season_year=p["season_year"], value=round(v, 1), text=_eok(v), covid=_covid_season(p)) for p, v in zip(pts, vals)]

    def item(k):
        a, b = day[k][0], day[k][-1]
        q = 100 * (b / a - 1) if a else None
        return AnalysisIndustry(name=k, change=round(b - a, 1), change_text=_signed(b - a), change_pct=None if q is None else round(q, 1), points=points(day[k]),
                                pct_text="처음 해엔 없음" if q is None else f"{b / a:,.0f}배" if q >= 900 else f"{q:+.0f}%")
    total = [sum(v[i] for v in day.values()) for i in range(len(pts))]
    diff = lambda k: day[k][-1] - day[k][0]  # noqa: E731
    big = sorted((k for k in day if abs(diff(k)) >= MIN_INDUSTRY * total[-1]), key=diff)
    return AnalysisIndustryTrend(
        who=who, total=points(total), change_text=_signed(total[-1] - total[0]),
        up=[item(k) for k in reversed(big) if diff(k) > 0][:MAX_INDUSTRIES], down=[item(k) for k in big if diff(k) < 0][:MAX_INDUSTRIES],
    )


# ── 두 해 비교 ──
def _row(name: str, a: float, b: float, unit: str, pp: bool = False, note: str = "") -> AnalysisCompareRow:
    d = b - a if pp else (100 * (b / a - 1) if a else None)
    d = None if d is None else round(d, 1) + 0.0   # -0.0 → 0.0
    return AnalysisCompareRow(
        name=name, base=amount(a, unit), target=amount(b, unit), note=note,
        change=None if note else d, change_text="비교 안 함" if note or d is None else f"{d:+.1f}{'%p' if pp else '%'}",
    )


def _share_movers(db: Session, dim: str, a: dict, b: dict, s: str) -> list[tuple[str, float, float]]:
    """두 계절의 비중(%)이 가장 크게 늘고 줄어든 항목 [(이름, 앞, 뒤)]."""
    def share(p):
        rows = visitor_repo.segment_rows(db, dim, p["start_month"], p["end_month"])
        items = visitor_svc.segments(dim, p["start_month"], p["end_month"], rows, {}).items if rows else []
        return {i.name: getattr(i.share_pct, s) for i in items if getattr(i.share_pct, s) is not None}
    x, y = share(a), share(b)
    ks = sorted((k for k in x if k in y and not k.startswith("기타")), key=lambda k: y[k] - x[k])
    if not ks:
        return []
    return [(k, x[k], y[k]) for k in dict.fromkeys([ks[-1], ks[0]]) if abs(y[k] - x[k]) >= 0.1]


def compare(db: Session, tab: str, s: str, a: dict, b: dict, years: list[int], ctx: dict[str, dict]) -> AnalysisCompare:
    """같은 계절 두 해(a → b)를 나란히. a·b 는 계절 합계 {days, dv, fv, ds, fs, price, …}."""
    day = lambda p, k: p[k] / p["days"]  # noqa: E731
    jump = "집계 기준 변화 의심" if b["end_month"] >= FOREIGN_SPEND_JUMP else ""
    rows = []
    if tab == "who":
        tot = [p["dv"] + p["fv"] for p in (a, b)]
        rows += [
            _row("하루 평균 방문객", tot[0] / a["days"], tot[1] / b["days"], "명"),
            _row("내국인", day(a, "dv"), day(b, "dv"), "명"), _row("외국인", day(a, "fv"), day(b, "fv"), "명"),
            _row("외국인 비율", 100 * a["fv"] / tot[0], 100 * b["fv"] / tot[1], "%", pp=True),
        ]
        for dim, label in (("country", "외국인 중"), ("purpose", "방문 목적"), ("travel_type", "여행 형태"), ("age", "연령")):
            rows += [_row(f"{label} {k}", x, y, "%", pp=True) for k, x, y in _share_movers(db, dim, a, b, s)]
    else:
        price = b["price"] / a["price"] if a["price_months"] == 3 and b["price_months"] == 3 and a["price"] else None
        for name, sp, v, note in (("내국인", "ds", "dv", ""), ("외국인", "fs", "fv", jump)):
            rows += [_row(f"{name} 하루 소비", day(a, sp), day(b, sp), "원", note=note), _row(f"{name} 1인당 소비", a[sp] / a[v], b[sp] / b[v], "원", note=note)]
            if price:
                rows.append(_row(f"{name} 하루 소비, 물가 빼면", day(a, sp), day(b, sp) / price, "원", note=note))
        ind = _industry_movers(db, a, b)
        rows += [_row(f"내국인 소비 중 {k}", x, y, "%", pp=True) for k, x, y in ind]
    wet = [round(sum(c["rain_days"] for t, c in ctx.items() if p["start_month"] <= t <= p["end_month"] and "rain_days" in c)) for p in (a, b)]
    if all(wet):
        rows.append(AnalysisCompareRow(name="비 온 날(관측소 4곳 평균)", base=f"{wet[0]}일", target=f"{wet[1]}일", change=wet[1] - wet[0],
                                       change_text=f"{wet[1] - wet[0]:+d}일", note=""))
    return AnalysisCompare(years=years, base=a["season_year"], target=b["season_year"], covid=[p["season_year"] for p in (a, b) if _covid_season(p)], rows=rows,
                           note=AIR_NOTE if tab == "what" else "")


def _industry_movers(db: Session, a: dict, b: dict) -> list[tuple[str, float, float]]:
    """내국인 관광 소비 중 업종(중분류) 비중이 가장 크게 늘고 줄어든 것."""
    def share(p):
        t: dict[str, float] = defaultdict(float)
        for r in ctx_repo.industry_mid_monthly(db, "내국인", p["start_month"], p["end_month"]):
            t[r["k"]] += r["v"] or 0
        tot = sum(t.values())
        return {k: 100 * v / tot for k, v in t.items()} if tot else {}
    x, y = share(a), share(b)
    ks = sorted((k for k in x if k in y), key=lambda k: y[k] - x[k])
    return [(k, x[k], y[k]) for k in dict.fromkeys([ks[-1], ks[0]]) if abs(y[k] - x[k]) >= 0.1] if ks else []


# ── 모으기 ──
def usable(rows: list[dict], key: str) -> list[dict]:
    """외국인은 '평소'를 정할 수 있는 달만 (2020~2022년 입국 끊김, 2026-03 이후 소비 집계 변화 의심 제외)."""
    lo = FOREIGN_OPEN if key[0] == "f" else ""
    hi = FOREIGN_SPEND_JUMP if key == "fs" else "9999"
    return [{"year_month": r["year_month"], "v": r[key]} for r in rows if lo <= r["year_month"] < hi]


def _unusual_items(db: Session, tab: str, s: str, rows: list[dict], ctx: dict, start: str, end: str) -> AnalysisAnomaly:
    items, judged, skipped = [], set(), []
    in_season = lambda t: season_of(int(t[5:])) == s  # noqa: E731
    for name, key, unit in SERIES[tab]:
        foreign, mine = key[0] == "f", usable(rows, key)
        got, ok = unusual(mine)
        ok = {t for t in ok if in_season(t)}
        judged |= ok
        if len(ok) < sum(1 for r in rows if in_season(r["year_month"])):
            skipped.append(name)
        got = [g for g in got if in_season(g["year_month"])]
        if not got:
            continue
        visitors = None
        if tab == "what":
            v = usable(rows, "fv" if foreign else "dv")
            e = expected(v)
            visitors = {r["year_month"]: 100 * (r["v"] / e[r["year_month"]] - 1) for r in v if r["year_month"] in e}
            parts, part_name = ctx_repo.industry_mid_monthly(db, name, start, end), "업종"
        else:
            parts, part_name = (ctx_repo.country_monthly(db, start, end), "국적") if foreign else ([], "")
        keep = {r["year_month"] for r in mine}
        parts = [p for p in parts if p["year_month"] in keep]
        for g in got:
            up = g["diff_pct"] > 0
            items.append(AnalysisUnusual(
                year_month=g["year_month"], who=name, value=amount(g["value"], unit), expected=amount(g["expected"], unit), diff_pct=g["diff_pct"],
                text=f"{ym_ko(g['year_month'])} {name} {NOUN[tab]} {amount(g['value'], unit)}, 평소대로라면 약 {amount(g['expected'], unit)} ({pct_text(g['diff_pct'])})",
                together=reasons(g["year_month"], up, foreign, unit, ctx, parts, part_name, g["expected"], visitors),
            ))
    # 코로나 기간의 달은 뒤로: 담당자에게는 그 뒤의 달이 더 쓸모 있음
    items.sort(key=lambda i: (_in_covid(i.year_month), -abs(math.log(1 + i.diff_pct / 100))))
    if not judged:
        note = f"같은 달이 {MIN_SAME_MONTH}번 이상 있어야 '평소'를 정할 수 있어 이 기간으로는 판단하지 않습니다. 기간을 3년 이상으로 넓혀 보세요."
    else:
        note = "" if items else f"{s}에는 평소와 크게 다른 달이 없습니다."
        if skipped:
            note = (note + " " if note else "") + f"{'·'.join(skipped)} 일부 달은 비교할 해가 모자라거나(3번 미만) 자료 기준이 달라 판단에서 뺐습니다."
    return AnalysisAnomaly(items=items[:MAX_ITEMS], more=max(0, len(items) - MAX_ITEMS), judged_months=len(judged), note=note)


def monthly(db: Session, start: str, end: str) -> list[dict]:
    """월별 방문객·소비·외식 물가 (기간 안)."""
    rows = spend_repo.visitor_spending_monthly(db, start, end, with_price=True)
    return [dict(r, price_months=1 if r["price_n"] else 0, price=r["price"] or 0.0) for r in rows]


def season_points(rows: list[dict], s: str | None = None) -> list[dict]:
    """석 달이 다 찬 계절연도별 합계."""
    pts = group_by_season_year(rows, ["dv", "fv", "ds", "fs", "price", "price_months"])
    return [p for p in pts if p["is_complete"] and (s is None or p["season"] == s)]


def analyze(db: Session, tab: str, s: str, start: str, end: str, base: int | None = None, target: int | None = None) -> SeasonAnalysisResponse | None:
    """추세 · 평소와 다른 달 · 두 해 비교 + 한 줄 요약(headlines). 석 달이 다 찬 이 계절이 없으면 None."""
    rows = monthly(db, start, end)
    pts = season_points(rows, s)
    if not pts:
        return None
    ctx = ctx_repo.context_monthly(db, start, end)
    trends = []
    if tab == "who":
        trends.append(trend_item("전체", "명", pts, lambda p: (p["dv"] + p["fv"]) / p["days"]))
    for name, key, unit in SERIES[tab]:
        ok = [p for p in pts if key != "fs" or p["end_month"] < FOREIGN_SPEND_JUMP]
        trends.append(trend_item(name, unit, ok, lambda p, k=key: p[k] / p["days"]))
    trends = [t for t in trends if t]
    industries = [] if tab == "who" else [t for t in (
        industry_trend(name, [p for p in pts if key != "fs" or p["end_month"] < FOREIGN_SPEND_JUMP], ctx_repo.industry_mid_monthly(db, name, start, end))
        for name, key, _ in SERIES[tab]) if t]
    odd = _unusual_items(db, tab, s, rows, ctx, start, end)
    by = {p["season_year"]: p for p in pts}
    years, cmp_ = sorted(by), None
    if len(years) >= 2:
        a, b = base or years[0], target or years[-1]
        if a in by and b in by and a < b:
            cmp_ = compare(db, tab, s, by[a], by[b], years, ctx)
    return SeasonAnalysisResponse(tab=tab, season=s, start=start, end=end, headlines=headlines(tab, s, trends, odd, cmp_),
                                  trend=trends, industries=industries, unusual=odd, compare=cmp_)


def headlines(tab: str, s: str, trends: list[AnalysisTrend], odd: AnalysisAnomaly, cmp_: AnalysisCompare | None) -> list[AnalysisHeadline]:
    """화면에 바로 보이는 자동 인사이트 (AI 없이 계산한 문장)."""
    out = []
    said = [t for t in trends if t.text and t.name != "전체"]
    if said:
        ys = said[0].points
        out.append(AnalysisHeadline(kind="trend", text=f"{ys[0].season_year}→{ys[-1].season_year} {s} {NOUN[tab]}: " + " · ".join(
            f"{t.name} {t.text} ({t.points[0].text} → {t.points[-1].text})" for t in said)))
    if odd.items:
        i = odd.items[0]
        out.append(AnalysisHeadline(kind="anomaly", text=i.text + (" · 함께 나타난 것: " + ", ".join(i.together[:2]) if i.together else "")))
    if cmp_:
        # 비중(%p)만: 증감률은 위 추세 줄에 이미 있음
        shares = [r for r in cmp_.rows if r.change is not None and r.change_text.endswith("%p") and r.name != "외국인 비율"]
        if shares:
            up, dn = max(shares, key=lambda r: r.change), min(shares, key=lambda r: r.change)
            out.append(AnalysisHeadline(kind="compare", text=f"{cmp_.base}→{cmp_.target} {s} 비중 변화: 가장 늘어난 것은 {up.name}({up.base} → {up.target})"
                                        + (f", 가장 줄어든 것은 {dn.name}({dn.base} → {dn.target})" if dn.change < 0 else "")))
    return out


# ── AI 근거 문장 ──
def trend_facts(a: SeasonAnalysisResponse) -> list[str]:
    said = [t for t in a.trend if t.text]
    if not said:
        return []
    cov = " (2020~2023년은 코로나 기간)" if any(p.covid for t in said for p in t.points) else ""
    return [f"추세({a.season}마다 하루 평균 {NOUN[a.tab]}{cov}): " + " / ".join(
        f"{t.name} " + " → ".join(f"{p.season_year} {p.text}" for p in t.points) + f" = {t.text}" for t in said)]


def industry_facts(a: SeasonAnalysisResponse) -> list[str]:
    """뭐에 쓰젠 '업종별 추세' 근거: 내국인·외국인마다 한 줄."""
    out = []
    for g in a.industries:
        cov = ", 2020~2023년은 코로나 기간" if any(p.covid for p in g.total) else ""
        seq = lambda ps: " → ".join(f"{p.season_year} {p.text}" for p in ps)  # noqa: E731
        say = lambda xs: ", ".join(f"{i.name} {seq(i.points)}({i.change_text}, {i.pct_text})" for i in xs) or "없음"  # noqa: E731
        out.append(f"{g.who} 업종별 추세({a.season} 하루 평균, 항공운송 제외{cov}): 전체 {seq(g.total)}({g.change_text}) / "
                   f"금액이 많이 늘어난 업종 {say(g.up)} / 많이 줄어든 업종 {say(g.down)}")
    return out


def unusual_facts(a: SeasonAnalysisResponse) -> list[str]:
    return [f"평소와 다른 달: {i.text} · 함께 나타난 것(원인 아님): " + (", ".join(i.together) if i.together else "팀 자료에서 찾지 못함") for i in a.unusual.items] \
        or [f"평소와 다른 달: {a.unusual.note}"]


def compare_facts(a: SeasonAnalysisResponse) -> list[str]:
    if not a.compare:
        return []
    c = a.compare
    cov = f", 코로나 기간 포함({'·'.join(map(str, c.covid))})" if c.covid else ""
    head = f"두 해 비교({c.base} {a.season} → {c.target} {a.season}{cov}): "
    say = lambda r: f"{r.name} {r.base} → {r.target}({r.note or r.change_text})"  # noqa: E731
    num = [r for r in c.rows if not r.change_text.endswith("%p")]
    pp = [r for r in c.rows if r.change_text.endswith("%p")]
    return [head + ", ".join(map(say, xs)) for xs in (num, pp) if xs]


def month_fact(db: Session, start: str, end: str, ym: str) -> str:
    """질문에 나온 달 하나의 숫자 (평소와 크게 다르지 않아도 답할 수 있게)."""
    if not start <= ym <= end:
        return f"질문한 {ym_ko(ym)}은 고른 기간({start}~{end}) 밖이라 자료를 보내지 않음"
    rows = monthly(db, start, end)
    ctx, out = ctx_repo.context_monthly(db, start, end), []
    for tab in ("who", "what"):
        for name, key, unit in SERIES[tab]:
            mine = {r["year_month"]: r["v"] for r in usable(rows, key)}
            if ym in mine:
                o = _others(mine, ym)
                out.append(f"{name} {NOUN[tab]} {amount(mine[ym], unit)}" + (f"(다른 해 같은 달 평균 {amount(o, unit)}, {pct_text(100 * (mine[ym] / o - 1))})" if o else ""))
    for k, label, unit in (("flights", "항공편", "편"), ("rain_days", "비 온 날", "일")):
        s = {t: c[k] for t, c in ctx.items() if k in c}
        if ym in s:
            o = _others(s, ym)
            out.append(f"{label} {s[ym]:,.0f}{unit}" + (f"(다른 해 같은 달 평균 {o:,.0f}{unit})" if o else ""))
    hol = [f"{n} {int(d[y][:2])}월 {int(d[y][3:])}일" for n, d in (("설", SEOLLAL), ("추석", CHUSEOK)) if (y := int(ym[:4])) in d]
    return f"질문한 달 {ym_ko(ym)}: " + ", ".join(out) + f" · {ym[:4]}년 명절: {', '.join(hol)}"


def season_table_fact(db: Session, start: str, end: str) -> str:
    """네 계절의 하루 평균 방문객·소비 (다른 계절과 비교하는 질문용)."""
    acc: dict[str, dict[str, float]] = {}
    for r in monthly(db, start, end):
        a = acc.setdefault(season_of(r["month"]), defaultdict(float))
        for k in ("dv", "fv", "ds"):
            a[k] += r[k]
        a["n"] += r["days_in_month"]
    return f"네 계절 비교({start}~{end} 하루 평균): " + " / ".join(
        f"{s} 내국인 {amount(a['dv'] / a['n'], '명')}·외국인 {amount(a['fv'] / a['n'], '명')}·내국인 관광 소비 {amount(a['ds'] / a['n'], '원')}"
        for s in SEASONS if (a := acc.get(s)))
