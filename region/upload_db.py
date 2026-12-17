"""clean_data.py 로 정리한 CSV를 팀 PostgreSQL(jeju_db)에 올린다.

팀 규칙
  - 테이블 이름 앞에 데이터 종류 (visitor_island_*, beach_*, visitjeju_*, marine_*)
  - 컬럼 이름은 영어, 한국어 설명은 COMMENT
  - 공통 키: year_month ('2025-08' 형식), region_name (행정 읍면동 이름, 예: 노형동)
  - 올릴 때마다 data_update_log 테이블에 누가, 무엇을, 왜 올렸는지 남김 (날씨 테이블과 같은 방식)
  - 이미 있는 테이블은 DROP 하지 않고 TRUNCATE 후 다시 넣음 → 팀이 건 외래키·자료형 유지 (docs/02_ERD.md, 2026-12-15 적용)
    새 테이블만 CREATE 하고, 이때 FOREIGN_KEYS 의 외래키를 건다. 기준표(dim_month, dim_region)가 먼저 있어야 함

사용법
  python region/upload_db.py --dry-run                                  # DB에 접속하지 않고 올릴 내용만 확인
  python region/upload_db.py --by hong --note "입도 관광객·해수욕장·여행장소 첫 업로드"
  python region/upload_db.py --by hong --note "..." --only visitor_island_monthly
  인기관광지: clean_data.py → geocode_spots.py (카카오 좌표) 다음에 --only popular_spot popular_spot_monthly

접속 정보는 .env 의 PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD 를 읽는다 (.env.example 참고).
"""
import argparse
import os
import sys

import pandas as pd
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 저장소 최상위
DATA = os.path.join(ROOT, "data")

# 테이블 이름 → (CSV, 테이블 설명, [(DB 컬럼, CSV 컬럼, 타입, 설명)], 기본키)
TABLES = {
    "visitor_island_monthly": (
        "jeju_visitors_monthly.csv",
        "제주 월별 입도 관광객 (2016-01~2026-10). 출처: 제주 월간 입도 관광객 통계",
        [
            ("year_month", "연월", "char(7)", "연월, 팀 공통 키 (형식 YYYY-MM)"),
            ("year", "연도", "integer", "연도"),
            ("month", "월", "integer", "월"),
            ("season", "계절", "text", "계절 (봄 3~5월, 여름 6~8월, 가을 9~11월, 겨울 12~2월)"),
            ("domestic_visitors", "내국인방문객수", "integer", "내국인 입도 관광객 수 (명)"),
            ("foreign_visitors", "외국인방문객수", "integer", "외국인 입도 관광객 수 (명)"),
            ("total_visitors", "전체방문객수", "integer", "전체 입도 관광객 수 (명) = 내국인 + 외국인"),
            ("days_in_month", "일수", "integer", "그 달의 일수"),
            ("daily_avg_visitors", "일평균방문객수", "numeric(10,1)", "일평균 입도 관광객 수 (명) = 전체 / 일수. 달마다 일수가 달라 생기는 차이 보정용"),
            ("foreign_ratio", "외국인비율", "numeric(6,4)", "외국인 비율 (0~1) = 외국인 / 전체"),
            ("yoy_change_rate", "전년동월대비증감률", "numeric(8,4)", "전년 같은 달 대비 전체 관광객 증감률 (0.1 = 10% 증가). 2016년은 비교 대상이 없어 빈칸"),
        ],
        ["year_month"],
    ),
    "visitor_island_daily": (
        "jeju_visitors_daily_clean.csv",
        "제주 일별 입도 관광객 (2016-01-01~2026-10-31). 원본의 빈 날은 앞뒤 날짜로 선형 보간. "
        "월 합계는 월별 통계(visitor_island_monthly)와 평균 0.6% 정도 다르므로 월 단위 분석에는 월별 테이블을 쓸 것",
        [
            ("visit_date", "날짜", "date", "날짜"),
            ("year_month", "연월", "char(7)", "연월, 팀 공통 키 (형식 YYYY-MM)"),
            ("weekday", "요일", "text", "요일 (월~일)"),
            ("domestic_visitors", "내국인방문객수", "integer", "내국인 입도 관광객 수 (명)"),
            ("foreign_visitors", "외국인방문객수", "integer", "외국인 입도 관광객 수 (명)"),
            ("total_visitors", "전체방문객수", "integer", "전체 입도 관광객 수 (명) = 내국인 + 외국인"),
            ("is_interpolated", "보간여부", "boolean", "원본이 빈칸이라 앞뒤 날짜로 채운 날이면 true"),
            ("total_fixed", "원본합계오류", "boolean", "원본의 전체 값이 내국인+외국인과 달라 다시 계산한 날이면 true"),
        ],
        ["visit_date"],
    ),
    "beach_info": (
        "jeju_beaches_info.csv",
        "제주 지정 해수욕장 12곳의 시설 정보. 출처: 제주특별자치도 해수욕장정보 (2016~2025년 동안 값 변화 없음)",
        [
            ("beach_name", "해변명", "text", "해수욕장 이름"),
            ("sigungu", "행정시", "text", "행정시 (제주시/서귀포시)"),
            ("region_name", "읍면동", "text", "해수욕장이 있는 행정 읍면동, 팀 공통 키"),
            ("sand_area_m2", "백사장면적_m2", "integer", "백사장 면적 (㎡)"),
            ("sand_length_m", "백사장길이_m", "integer", "백사장 길이 (m)"),
            ("toilet_count", "화장실_동", "integer", "화장실 수 (동)"),
            ("shower_count", "샤워장", "integer", "샤워장 수"),
            ("water_fountain_count", "식수대", "integer", "식수대 수"),
            ("parking_spaces", "주차장_대", "integer", "주차 가능 대수"),
        ],
        ["beach_name"],
    ),
    "beach_visitor_yearly": (
        "jeju_beaches_yearly.csv",
        "제주 해수욕장별 연간 이용객 수 (2016~2026). 연 단위 데이터라 year_month 가 없음. "
        "2016~2025는 공공데이터 원본, 2026은 언론 보도 수치(반올림, 12곳 중 5곳만 공개 / 전체 160만6천여명). "
        "월정 2016~2020은 원본이 0이라 미집계로 보고 빈칸 처리",
        [
            ("year", "연도", "integer", "연도"),
            ("beach_name", "해변명", "text", "해수욕장 이름"),
            ("sigungu", "행정시", "text", "행정시 (제주시/서귀포시)"),
            ("region_name", "읍면동", "text", "해수욕장이 있는 행정 읍면동, 팀 공통 키"),
            ("visitors", "이용객수", "integer", "연간 이용객 수 (명, 개장 기간 집계). 빈칸이면 미집계·미공개"),
            ("is_missing", "결측여부", "boolean", "이용객 수를 알 수 없으면 true (원본 0명 미집계, 2026 미공개)"),
            ("is_approx", "근사치여부", "boolean", "보도된 반올림 값(예: 70만여명 → 700000)이면 true"),
            ("source", "출처", "text", "데이터 출처"),
        ],
        ["year", "beach_name"],
    ),
    "marine_visitor_monthly": (
        "jeju_marine_visitors_monthly.csv",
        "제주 연안(해양관광)/비연안 월별 외지인 방문자 (2018-12~2026-11, 96개월). "
        "출처: 한국관광 데이터랩 '연안' 방문자 수 추이 [외지인방문자]. "
        "읍면동별로 센 값이라 같은 사람이 여러 읍면동에 가면 각각 집계될 수 있음 → 입도 관광객 수와 직접 비교하지 말고 추세 비교용",
        [
            ("year_month", "연월", "char(7)", "연월, 팀 공통 키 (형식 YYYY-MM)"),
            ("visitor_group", "구분", "text", "지역 구분: 연안 도시 / 연안 어촌 / 연안 전체 / 비연안 / 제주 전체 / 전국 연안 "
                                            "(어느 읍면동이 어디에 속하는지는 marine_region_coastal_type)"),
            ("region_count", "읍면동수", "integer", "구분에 속한 읍면동(전국 연안은 시군구 등 지자체) 수"),
            ("avg_visitors", "평균방문자수", "numeric(12,1)", "구분 안 읍면동의 평균 외지인 방문자 수 (명, 데이터랩 원본 값)"),
            ("total_visitors", "총방문자수", "bigint", "평균방문자수 × 읍면동수 (명)"),
        ],
        ["year_month", "visitor_group"],
    ),
    "marine_visitor_region_yearly": (
        "jeju_marine_visitors_region_yearly.csv",
        "제주 읍면동별 1년(12월~이듬해 11월) 외지인 방문자 수 (기준연도 2019~2026). "
        "출처: 한국관광 데이터랩 '연안' 방문자 수 히트맵. 같은 zip의 월별 추이 합계와 일치하는 것만 사용",
        [
            ("base_year", "기준연도", "integer", "기간이 끝나는 해 (예: 2026 = 2025-12~2026-11)"),
            ("period_start", "기간시작", "text", "집계 시작 연월 (YYYY-MM)"),
            ("period_end", "기간끝", "text", "집계 끝 연월 (YYYY-MM)"),
            ("sigungu", "행정시", "text", "행정시 (제주시/서귀포시)"),
            ("region_name", "읍면동", "text", "행정 읍면동, 팀 공통 키"),
            ("coastal_type", "연안구분", "text", "데이터랩 연안 구분: 연안 도시 / 연안 어촌 / 비연안"),
            ("visitors", "방문자수", "bigint", "기간 동안 외지인 방문자 수 합계 (명)"),
        ],
        ["base_year", "region_name"],
    ),
    "marine_region_coastal_type": (
        "jeju_region_coastal_type.csv",
        "제주 43개 읍면동의 연안 구분 (한국관광 데이터랩 기준, 2019~2026 동안 변화 없음). "
        "날씨·소비 등 다른 읍면동 데이터를 연안/비연안으로 묶을 때 region_name 으로 연결",
        [
            ("region_name", "읍면동", "text", "행정 읍면동, 팀 공통 키"),
            ("sigungu", "행정시", "text", "행정시 (제주시/서귀포시)"),
            ("coastal_type", "연안구분", "text", "연안 도시(17) / 연안 어촌(12) / 비연안(14)"),
        ],
        ["region_name"],
    ),
    "visitjeju_place": (
        "jeju_places_summary.csv",
        "VISIT JEJU 여행일정에 사용자가 입력한 장소를 장소별로 집계 (2018~2025 입력). "
        "언급횟수는 인기도 참고용. 주소는 사용자 입력이라 부정확할 수 있으니 위치는 위도·경도 기준. "
        "행정시·읍면동은 좌표를 행정동 경계(vuski/admdongkor ver20261001)에 대 보고 판정",
        [
            ("place_name", "장소명", "text", "장소 이름 (띄어쓰기만 다른 이름은 하나로 묶음, 공항 별칭은 제주국제공항으로 통일)"),
            ("mention_count", "언급횟수", "integer", "여행일정에 입력된 횟수"),
            ("sigungu", "행정시", "text", "행정시 (제주시/서귀포시), 좌표 기준"),
            ("region_name", "읍면동", "text", "행정 읍면동, 팀 공통 키. 좌표가 들어가는 행정동 경계로 판정. "
                                          "바다 위 좌표는 1.5km 이내면 가장 가까운 읍면동, 더 멀면 빈칸"),
            ("adm_cd", "행정동코드", "varchar(10)", "행정동 코드 (행정안전부 10자리, 날씨 테이블 adm_cd 와 같음)"),
            ("region_method", "읍면동_판정", "text", "읍면동 판정 방법: '경계 안' 또는 '가장 가까운 경계'(좌표가 바다 등 경계 밖). 빈칸이면 판정 못 함"),
            ("boundary_dist_m", "경계거리_m", "integer", "좌표에서 판정된 읍면동 경계까지 거리 (m). 경계 안이면 0. 클수록 좌표가 바다 쪽"),
            ("lat", "위도", "double precision", "위도 (입력값들의 중앙값)"),
            ("lon", "경도", "double precision", "경도 (입력값들의 중앙값)"),
            ("jibun_address", "대표주소_지번", "text", "대표 지번주소 (중앙값 좌표에 가장 가까운 입력의 주소)"),
            ("road_address", "대표주소_도로명", "text", "대표 도로명주소 (좌표와 어긋나는 경우가 있음)"),
            ("first_entered_at", "최초입력", "timestamp", "처음 입력된 시각"),
            ("last_entered_at", "최근입력", "timestamp", "마지막으로 입력된 시각"),
        ],
        ["place_name"],
    ),
    "popular_spot": (
        "jeju_popular_spots.csv",
        "제주 인기관광지 189곳 (월별 검색 순위 30위 안에 한 번이라도 든 곳, 2018-01~2026-10). 관광지 1곳당 1행, 지도용 좌표 포함. "
        "읍면동은 주소를 확인해 만든 대응표(region/spot_region.py) 기준, 좌표는 카카오 로컬 키워드 검색 결과",
        [
            ("spot_name", "관광지명", "text", "관광지 표준명 (popular_spot_monthly.spot_name 과 연결)"),
            ("category", "분류", "text", "원본 분류 (관광명소, 레저/스포츠, 문화생활시설 등)"),
            ("sigungu", "시군구", "text", "행정시 (제주시/서귀포시)"),
            ("region_name", "읍면동", "text", "행정 읍면동, 팀 공통 키. 주소 기준 대응표 값. 여러 읍면동에 걸친 곳은 대표 입구 기준. 1곳(클럽L제주CC) 빈칸"),
            ("adm_cd", "행정동코드", "varchar(10)", "행정동 코드 (dim_region.adm_cd 와 같음)"),
            ("months_ranked", "순위권_개월수", "integer", "연령대 '전체' 순위 30위 안에 든 개월 수 (전체 106개월)"),
            ("best_rank", "최고순위", "integer", "연령대 '전체' 기준 가장 높은 순위. 빈칸이면 연령대별 순위에만 든 곳"),
            ("total_search_count", "전체_검색건수합계", "integer", "연령대 '전체' 검색건수 합계 (순위권에 든 달만, 인기도 비교용)"),
            ("first_ranked", "처음_순위권", "char(7)", "처음 순위권에 든 연월 (연령대 무관)"),
            ("last_ranked", "마지막_순위권", "char(7)", "마지막으로 순위권에 든 연월 (연령대 무관)"),
            ("lat", "위도", "double precision", "위도 (카카오 로컬 검색). 빈칸 3곳은 카카오에서 못 찾음"),
            ("lon", "경도", "double precision", "경도 (카카오 로컬 검색)"),
            ("kakao_place_name", "카카오_장소명", "text", "좌표를 가져온 카카오 장소 이름 (관광지명과 표기가 다를 수 있음)"),
            ("kakao_address", "카카오_주소", "text", "카카오 지번주소"),
            ("kakao_road_address", "카카오_도로명", "text", "카카오 도로명주소"),
            ("kakao_category", "카카오_분류", "text", "카카오 장소 분류"),
            ("region_by_coord", "읍면동_좌표", "text", "카카오 좌표를 행정동 경계에 대 본 읍면동 (region_name 과 다르면 좌표가 경계 근처라는 뜻, 3곳)"),
        ],
        ["spot_name"],
    ),
    "popular_spot_monthly": (
        "jeju_popular_spots_monthly.csv",
        "제주 인기관광지 월별 검색 순위 (2018-01~2026-10, 106개월 × 연령대 6개 × 30위). "
        "동점은 같은 순위(1,2,2,4…). 같은 곳의 다른 이름은 spot_name 으로 통일하고 원래 이름은 spot_name_raw 에 남김",
        [
            ("year_month", "연월", "char(7)", "연월, 팀 공통 키 (형식 YYYY-MM)"),
            ("year", "연도", "integer", "연도"),
            ("month", "월", "integer", "월"),
            ("season", "계절", "text", "계절 (봄 3~5월, 여름 6~8월, 가을 9~11월, 겨울 12~2월)"),
            ("age_group", "연령대", "text", "연령대: 전체 / 20대 / 30대 / 40대 / 50대 / 60대이상"),
            ("rank", "순위", "integer", "그 달·연령대의 검색 순위 (1~30, 동점은 같은 순위)"),
            ("spot_name", "관광지명", "text", "관광지 표준명 (popular_spot 과 연결)"),
            ("spot_name_raw", "관광지명_원본", "text", "원본 관광지명 (예: 엘리시안CC → spot_name 엘리시안제주CC)"),
            ("category", "분류", "text", "분류 (관광지마다 하나로 통일)"),
            ("sigungu", "시군구", "text", "행정시 (제주시/서귀포시)"),
            ("region_name", "읍면동", "text", "행정 읍면동, 팀 공통 키 (popular_spot.region_name 과 같음)"),
            ("adm_cd", "행정동코드", "varchar(10)", "행정동 코드 (dim_region.adm_cd 와 같음)"),
            ("search_count", "검색건수", "integer", "그 관광지의 검색 건수"),
            ("total_search_count", "전체검색건수", "integer", "그 달·연령대의 전체 검색 건수"),
            ("search_ratio", "검색비율", "numeric(6,4)", "검색비율 (0~1) = 검색건수 / 전체검색건수"),
        ],
        ["year_month", "age_group", "spot_name_raw"],  # 2025-08 20대에 코난비치·코난해변이 둘 다 있어 표준명으로는 겹침
    ),
}

# 외래키: 테이블 → [(컬럼, 참조 테이블, 참조 컬럼)]. 새로 만들 때만 건다 (팀 ERD, docs/02_ERD.md)
FOREIGN_KEYS = {
    "popular_spot": [("region_name", "dim_region", "region_name"), ("adm_cd", "dim_region", "adm_cd")],
    "popular_spot_monthly": [("year_month", "dim_month", "year_month"),
                             ("spot_name", "popular_spot", "spot_name"),
                             ("region_name", "dim_region", "region_name"),
                             ("adm_cd", "dim_region", "adm_cd")],
}


def load_table(name):
    csv, _, cols, pk = TABLES[name]
    text_cols = {src: str for _, src, typ, _ in cols if typ in ("text", "char(7)") or typ.startswith("varchar")}
    df = pd.read_csv(os.path.join(DATA, csv), encoding="utf-8-sig", dtype=text_cols)  # 코드가 숫자로 읽히지 않게
    missing = [src for _, src, _, _ in cols if src not in df.columns]
    if missing:
        sys.exit(f"{csv} 에 없는 컬럼: {missing}  (clean_data.py 를 먼저 실행하세요)")
    df = df[[src for _, src, _, _ in cols]]
    df.columns = [c for c, _, _, _ in cols]
    for c, _, typ, _ in cols:
        if typ in ("integer", "bigint"):  # 빈칸이 있으면 pandas 가 실수(625300.0)로 읽으므로 정수로 되돌림
            df[c] = df[c].astype("Int64")
    if df.duplicated(pk).any():
        sys.exit(f"{name}: 기본키 {pk} 가 중복됨")
    if "year_month" in df and not df["year_month"].astype(str).str.fullmatch(r"\d{4}-\d{2}").all():
        sys.exit(f"{name}: year_month 형식이 YYYY-MM 이 아님")
    df = df.astype(object).where(df.notna(), None)  # NaN → NULL
    return df


def upload(names, by, note, force):
    import psycopg
    from psycopg import sql

    load_dotenv(os.path.join(ROOT, ".env"))
    need = ["PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD"]
    if not all(os.getenv(k) for k in need):
        sys.exit(f".env 에 빈 값이 있습니다: {[k for k in need if not os.getenv(k)]}")

    with psycopg.connect(connect_timeout=10) as conn, conn.cursor() as cur:  # 접속 정보는 PG* 환경변수
        # 팀 공통 읍면동 목록: 읍면동 기준표 dim_region (없으면 예전 연결표 region_weather_station)
        regions = None
        for ref in ("dim_region", "region_weather_station"):
            cur.execute("SELECT to_regclass(%s)", (f"public.{ref}",))
            if cur.fetchone()[0]:
                cur.execute(sql.SQL("SELECT region_name FROM {}").format(sql.Identifier("public", ref)))
                regions = {r[0] for r in cur.fetchall()}
                break

        cur.execute(
            "CREATE TABLE IF NOT EXISTS public.data_update_log ("
            "id serial PRIMARY KEY, updated_at timestamptz NOT NULL DEFAULT now(), "
            "table_name text NOT NULL, row_count integer, updated_by text, note text)")

        # 1) 확인: 읍면동 값, 이미 있는 테이블의 주인과 컬럼
        frames, existing = {}, []
        for name in names:
            _, desc, cols, pk = TABLES[name]
            df = frames[name] = load_table(name)
            if regions is not None and "region_name" in df:
                bad = set(df["region_name"].dropna()) - regions
                if bad:
                    sys.exit(f"{name}: 팀 읍면동 목록에 없는 region_name {sorted(bad)}")
            cur.execute("SELECT to_regclass(%s)", (f"public.{name}",))
            if not cur.fetchone()[0]:
                continue
            existing.append(name)
            if not force:  # 남이 만든 같은 이름의 테이블을 덮어쓰지 않도록
                cur.execute("SELECT DISTINCT updated_by FROM public.data_update_log WHERE table_name = %s", (name,))
                owners = {r[0] for r in cur.fetchall()}
                if owners != {by}:
                    sys.exit(f"{name} 테이블이 이미 있고 올린 사람이 {owners or '기록 없음'} 입니다. "
                             f"팀원과 확인한 뒤 --force 로 덮어쓰세요. (아무것도 올리지 않았습니다)")
            cur.execute("SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position", (name,))
            db_cols = [r[0] for r in cur.fetchall()]
            if db_cols != [c for c, _, _, _ in cols]:
                sys.exit(f"{name}: DB 컬럼 {db_cols} 와 코드의 컬럼이 다릅니다. 컬럼을 바꾸려면 FK가 걸려 있을 수 있으니 "
                         f"DB 관리자와 먼저 확인하세요. (아무것도 올리지 않았습니다)")

        # 2) 이미 있는 테이블은 지우지 않고 비운 뒤 다시 넣는다 (팀이 건 외래키·자료형 유지, docs/02_ERD.md).
        #    한 문장으로 비워야 서로 FK로 연결된 테이블(beach_info ← beach_visitor_yearly)도 같이 비워진다.
        #    목록 밖의 테이블이 가리키고 있으면 오류가 나고 전체가 취소된다 (CASCADE 안 씀).
        if existing:
            cur.execute(sql.SQL("TRUNCATE {}").format(
                sql.SQL(", ").join(sql.Identifier("public", n) for n in existing)))

        # 3) 넣기: TABLES 순서대로 (참조되는 테이블이 먼저)
        for name in names:
            _, desc, cols, pk = TABLES[name]
            df = frames[name]
            t = sql.Identifier("public", name)
            if name not in existing:
                defs = [sql.SQL("{} {}").format(sql.Identifier(c), sql.SQL(typ)) for c, _, typ, _ in cols]
                defs.append(sql.SQL("PRIMARY KEY ({})").format(sql.SQL(", ").join(map(sql.Identifier, pk))))
                for col, ref, ref_col in FOREIGN_KEYS.get(name, []):
                    defs.append(sql.SQL("FOREIGN KEY ({}) REFERENCES {} ({})").format(
                        sql.Identifier(col), sql.Identifier("public", ref), sql.Identifier(ref_col)))
                cur.execute(sql.SQL("CREATE TABLE {} ({})").format(t, sql.SQL(", ").join(defs)))
            with cur.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(
                    t, sql.SQL(", ").join(sql.Identifier(c) for c, _, _, _ in cols))) as cp:
                for row in df.itertuples(index=False):
                    cp.write_row(row)
            cur.execute(sql.SQL("COMMENT ON TABLE {} IS {}").format(t, sql.Literal(desc)))
            for c, _, _, comment in cols:
                cur.execute(sql.SQL("COMMENT ON COLUMN {}.{} IS {}").format(t, sql.Identifier(c), sql.Literal(comment)))
            cur.execute("INSERT INTO public.data_update_log (table_name, row_count, updated_by, note) "
                        "VALUES (%s, %s, %s, %s)", (name, len(df), by, note))
            print(f"  public.{name}  {len(df):,}행")
    print("완료: 모든 테이블을 한 번에 커밋했고, data_update_log 에 이력을 남겼습니다.")


def main():
    ap = argparse.ArgumentParser(description="정리한 관광 데이터 → 팀 PostgreSQL 업로드")
    ap.add_argument("--by", help="올린 사람 (팀원들이 알아볼 이름)")
    ap.add_argument("--note", help="업로드 이유 (data_update_log 에 남음)")
    ap.add_argument("--only", nargs="+", choices=TABLES, help="일부 테이블만 올리기")
    ap.add_argument("--dry-run", action="store_true", help="DB에 접속하지 않고 올릴 내용만 확인")
    ap.add_argument("--force", action="store_true", help="다른 사람이 올린 같은 이름의 테이블도 덮어쓰기")
    a = ap.parse_args()
    names = a.only or list(TABLES)

    if a.dry_run:
        for n in names:
            df = load_table(n)
            print(f"{n}: {len(df):,}행 × {len(df.columns)}열  {list(df.columns)}")
        return
    if not (a.by and a.note):
        ap.error("업로드할 때는 --by 와 --note 가 필요합니다")
    upload(names, a.by, a.note, a.force)


if __name__ == "__main__":
    main()
