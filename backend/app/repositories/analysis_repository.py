"""날씨 × 관광 결합 조회 (2026-12-22 최글라라, routers/analysis.py 에서 옮김). routers/analysis.py 와 routers/insights.py 가 함께 씁니다.

창 함수(OVER)와 상관계수(corr)를 DB에서 계산하는 조회라 아직 SQL 문장 그대로입니다 (psycopg conn). 넣는 열 이름은 라우터가 Literal 로 검사한 고정 목록뿐입니다.
"""
# 제주 전체 날씨 = 관측소 4곳 평균 (/api/weather/jeju/monthly 와 같은 방식)
JEJU_WEATHER_CTE = """
jeju_weather AS (
    SELECT year_month,
           AVG(avg_temp_c)  AS avg_temp_c,
           AVG(rain_mm)     AS rain_mm,
           AVG(rain_days)   AS rain_days,
           AVG(heatwave_days) AS heatwave_days,
           AVG(tropical_night_days) AS tropical_night_days,
           AVG(max_gust_ms) AS max_gust_ms,
           AVG(discomfort_index) AS discomfort_index
    FROM weather_station_monthly
    WHERE year_month BETWEEN %(start)s AND %(end)s
    GROUP BY year_month
)"""


def r1(col: str) -> str:
    return f"ROUND(({col})::numeric, 1)::float"


def pct(col: str) -> str:
    return f"ROUND((100 * ({col}))::numeric, 2)::float"


def r1(col: str) -> str:
    return f"ROUND(({col})::numeric, 1)::float"


def pct(col: str) -> str:
    return f"ROUND((100 * ({col}))::numeric, 2)::float"


# 소비 지표 (제주 전체, 월별, 담당: 김경철) → 서브쿼리 t(year_month, y)
# 금액은 달마다 날짜 수가 달라(2월 윤년 등) 하루 평균으로 바꿔 비교합니다. 비율은 그대로 씁니다.
_PER_DAY = "/ EXTRACT(DAY FROM (to_date(year_month, 'YYYY-MM') + INTERVAL '1 month - 1 day'))"
_BCCARD = (
    "SELECT year_month, SUM(spending_krw)::numeric {per_day} AS y "
    "FROM bccard_industry_spending_monthly WHERE consumer_type = '{consumer}' {industry} "
    "GROUP BY year_month"
)
SPENDING_TARGET_SQL = {
    "night_spending_ratio": (
        "SELECT year_month, night_spending_ratio::numeric AS y "
        "FROM datalab_night_spending_ratio_monthly WHERE visitor_type = '내국인'"
    ),
    "bccard_leisure": _BCCARD.format(per_day=_PER_DAY, consumer="내국인 관광객",
                                     industry="AND industry_name = '예술스포츠여가업'"),
    "bccard_lodging": _BCCARD.format(per_day=_PER_DAY, consumer="내국인 관광객",
                                     industry="AND industry_name = '숙박업'"),
    "bccard_food": _BCCARD.format(per_day=_PER_DAY, consumer="내국인 관광객",
                                  industry="AND industry_name = '음식점업'"),
    "bccard_resident": _BCCARD.format(per_day=_PER_DAY, consumer="도민", industry=""),
    # 데이터랩 관광 총소비 (신용카드 기반, 하루 평균)
    "tour_spending_domestic": (
        f"SELECT year_month, spending_krw::numeric {_PER_DAY} AS y FROM datalab_tour_spending_monthly "
        "WHERE visitor_type = '내국인' AND category = '관광총소비'"
    ),
    "tour_spending_foreign": (
        f"SELECT year_month, spending_krw::numeric {_PER_DAY} AS y FROM datalab_tour_spending_monthly "
        "WHERE visitor_type = '외국인' AND category = '관광총소비'"
    ),
}


def visitors_monthly(conn, start: str, end: str) -> list[dict]:
    """달마다 입도객 · 제주 날씨 · 같은 월 평균과의 차이"""
    return conn.execute(
        f"""
        WITH {JEJU_WEATHER_CTE},
        j AS (
            SELECT v.year_month, v.month, v.total_visitors, v.domestic_visitors, v.foreign_visitors,
                   v.daily_avg_visitors, w.avg_temp_c, w.rain_mm, w.rain_days, w.heatwave_days, w.max_gust_ms
            FROM visitor_island_monthly v
            JOIN jeju_weather w USING (year_month)
        )
        SELECT year_month,
               {r1("avg_temp_c")} AS avg_temp_c, {r1("rain_mm")} AS rain_mm, {r1("rain_days")} AS rain_days,
               {r1("heatwave_days")} AS heatwave_days, {r1("max_gust_ms")} AS max_gust_ms,
               total_visitors, domestic_visitors, foreign_visitors, daily_avg_visitors::float AS daily_avg_visitors,
               {pct("daily_avg_visitors / AVG(daily_avg_visitors) OVER m - 1")} AS visitors_vs_month_avg_pct,
               {r1("rain_mm - AVG(rain_mm) OVER m")} AS rain_vs_month_avg_mm
        FROM j
        WINDOW m AS (PARTITION BY month)
        ORDER BY year_month
        """,
        {"start": start, "end": end},
    ).fetchall()


def region_spending_monthly(conn, start: str, end: str, region_name: str | None, consumer_type: str | None) -> list[dict]:
    """읍면동 × 달 카드 매출과 그 읍면동 날씨"""
    return conn.execute(
        f"""
        WITH s AS (
            SELECT year_month, region_name, SUM(sales_krw)::bigint AS sales_krw
            FROM card_region_industry_sales
            WHERE year_month BETWEEN %(start)s AND %(end)s
              AND (%(region)s::text   IS NULL OR region_name   = %(region)s)
              AND (%(consumer)s::text IS NULL OR consumer_type = %(consumer)s)
            GROUP BY year_month, region_name
        )
        SELECT s.year_month, s.region_name, w.sigungu,
               w.avg_temp_c::float AS avg_temp_c, w.rain_mm::float AS rain_mm,
               w.rain_days, w.heatwave_days, s.sales_krw,
               {pct("s.sales_krw::numeric / AVG(s.sales_krw) OVER (PARTITION BY s.region_name, w.month) - 1")}
                   AS sales_vs_month_avg_pct
        FROM s
        JOIN weather_region_monthly w USING (year_month, region_name)
        ORDER BY s.year_month, w.sigungu, w.adm_cd
        """,
        {"start": start, "end": end, "region": region_name, "consumer": consumer_type},
    ).fetchall()


def correlation(conn, weather: str, target: str, start: str, end: str, region_name: str | None) -> dict:
    """날씨 × 관광 지표 상관계수 {n, r_raw 그대로, r_seasonal_adjusted 같은 월 평균을 뺀 값}"""
    params = {"start": start, "end": end, "region": region_name}
    # weather·target 은 Literal 로 검사한 고정 목록이라 SQL에 넣어도 안전
    if target == "card_sales":
        sql = f"""
        WITH s AS (
            SELECT year_month, region_name, SUM(sales_krw)::numeric AS y
            FROM card_region_industry_sales
            WHERE year_month BETWEEN %(start)s AND %(end)s
              AND (%(region)s::text IS NULL OR region_name = %(region)s)
            GROUP BY year_month, region_name
        ),
        j AS (
            SELECT s.y, w.{weather}::numeric AS x, w.month, s.region_name
            FROM s JOIN weather_region_monthly w USING (year_month, region_name)
        ),
        a AS (
            SELECT x, y,
                   y / NULLIF(AVG(y) OVER g, 0) - 1 AS y_dev,
                   x - AVG(x) OVER g AS x_dev
            FROM j WINDOW g AS (PARTITION BY region_name, month)
        )
        SELECT COUNT(*)::int AS n, corr(x, y) AS r_raw, corr(x_dev, y_dev) AS r_adj FROM a
        """
    elif target in SPENDING_TARGET_SQL:
        sql = f"""
        WITH {JEJU_WEATHER_CTE},
        t AS ({SPENDING_TARGET_SQL[target]}),
        j AS (
            SELECT t.y, w.{weather}::numeric AS x, right(t.year_month, 2) AS month
            FROM t JOIN jeju_weather w USING (year_month)
        ),
        a AS (
            SELECT x, y,
                   y / NULLIF(AVG(y) OVER g, 0) - 1 AS y_dev,
                   x - AVG(x) OVER g AS x_dev
            FROM j WINDOW g AS (PARTITION BY month)
        )
        SELECT COUNT(*)::int AS n, corr(x, y) AS r_raw, corr(x_dev, y_dev) AS r_adj FROM a
        """
    else:
        y_col = {
            "visitors": "v.daily_avg_visitors",
            "domestic_visitors": "v.domestic_visitors::numeric / v.days_in_month",
            "foreign_visitors": "v.foreign_visitors::numeric / v.days_in_month",
        }[target]
        sql = f"""
        WITH {JEJU_WEATHER_CTE},
        j AS (
            SELECT {y_col} AS y, w.{weather}::numeric AS x, v.month
            FROM visitor_island_monthly v JOIN jeju_weather w USING (year_month)
        ),
        a AS (
            SELECT x, y,
                   y / NULLIF(AVG(y) OVER g, 0) - 1 AS y_dev,
                   x - AVG(x) OVER g AS x_dev
            FROM j WINDOW g AS (PARTITION BY month)
        )
        SELECT COUNT(*)::int AS n, corr(x, y) AS r_raw, corr(x_dev, y_dev) AS r_adj FROM a
        """
    row = conn.execute(sql, params).fetchone()
    r3 = lambda v: None if v is None else round(float(v), 3)  # noqa: E731
    return {"n": row["n"], "r_raw": r3(row["r_raw"]), "r_seasonal_adjusted": r3(row["r_adj"])}
