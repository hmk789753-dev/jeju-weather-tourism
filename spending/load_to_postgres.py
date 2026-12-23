"""
제주 관광 데이터(CSV) → 팀 PostgreSQL 적재 스크립트 (공통 적재 코드, load_cleaned_*.py 도 이 main() 을 씀)

팀 DB 규칙 (2026-12-21~, 팀 레포 db/README.md · etl/README.md · docs/11_데이터_점검표.md)
  1. 테이블 구조(생성·삭제·열·기본키·외래키·설명)는 이 스크립트가 바꾸지 않는다.
     디스코드에 먼저 알림 → 팀 레포 db/ 에 Alembic 마이그레이션 PR → 다른 사람이 리뷰·Merge
     → DB 관리자가 `alembic upgrade head` → 그다음 이 스크립트로 데이터만 적재
  2. 적재는 임시표 → UPSERT (팀 레포 etl/upsert.py). DROP / TRUNCATE 금지, 다시 실행해도 안전
     단, 기본키가 자동 번호(id)뿐인 표(카드 매출 · 야간 인기관광지 2개)는 같은 자료도 새 행이 되므로,
     이미 자료가 있으면 아무것도 쓰지 않고 멈춘다 (--skip-existing = 그 표만 빼고 적재)
  3. 모든 테이블에 기본키. year_month → dim_month, region_name / adm_cd → dim_region 외래키
  4. 분석 기간 2020-01 ~ 2026-10, 월별 자료 (코로나 = 2020-01 ~ 2023-12, 2019 비교 없음)
  5. 테이블 설명(comment)의 기간 글자는 실제 데이터 기간과 같게
  6. data_update_log 에 추가·수정·그대로 행 수를 남김

사용법
  python spending/load_to_postgres.py --dry-run      # DB 접속 없이 CSV 파싱/검증 + 기간 점검만
  python spending/load_to_postgres.py --migration    # DB에 없는 테이블의 마이그레이션 초안(op.create_table)을 만듦
  python spending/load_to_postgres.py --by kkc --note "변경 사유"   # 데이터 적재 (테이블이 이미 있어야 함)

접속 정보: 레포 루트 .env (PG* 또는 DATABASE_URL). 실행은 레포 루트에서. 경로는 paths.py
"""
import argparse
import csv
import glob
import os
import re
import sys
from decimal import Decimal

from paths import RAW, DRAFTS, REPO, raw

BASE = RAW  # 원본 루트: files() 는 이 아래를 모두 찾음 (data/raw/spending)
SCHEMA = os.environ.get("PGSCHEMA", "public")


# ---------------------------------------------------------------- helpers
def ym(v):
    """'202001' -> '2020-01'"""
    v = v.strip()
    if not re.fullmatch(r"\d{6}", v):
        raise ValueError(f"연월 형식 오류: {v!r}")
    return f"{v[:4]}-{v[4:]}"


def num(v):
    """'2.20758542E8' / '2436149.0' -> Decimal (지수표기 처리)"""
    if isinstance(v, Decimal):
        return v
    v = v.strip()
    return None if v == "" else Decimal(v)


def to_int(v):
    d = num(v)
    if d is None:
        return None
    if d != d.to_integral_value():
        raise ValueError(f"정수가 아님: {v!r}")
    return int(d)


def read_rows(path):
    """UTF-8 BOM CSV, 헤더 1줄 건너뛰고 행 리스트 반환 (헤더가 빈 파일도 있어서 위치로 읽음)"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return [r for r in rows[1:] if any(c.strip() for c in r)]


def files(pattern):
    found = sorted(glob.glob(os.path.join(BASE, "**", pattern), recursive=True))
    if not found:
        raise FileNotFoundError(pattern)
    return found


def period_of(path):
    """폴더명에서 집계 기간 추출: '202001_202012네비게이션' / '..._202201-202212_데이터랩_다운로드'"""
    m = re.search(r"(\d{6})[_-](\d{6})", os.path.basename(os.path.dirname(path)))
    if not m:
        raise ValueError(f"폴더명에서 기간을 찾을 수 없음: {path}")
    return ym(m.group(1)), ym(m.group(2))


# 읍면동 → 행정동 코드 (행정안전부 10자리). 팀 테이블 region_weather_station.adm_cd 와 동일한 값
ADM_CD = {
    "한림읍": "5011025000", "애월읍": "5011025300", "구좌읍": "5011025600", "조천읍": "5011025900",
    "한경면": "5011031000", "추자면": "5011032000", "우도면": "5011033000",
    "일도1동": "5011051000", "일도2동": "5011052000", "이도1동": "5011053000", "이도2동": "5011054000",
    "삼도1동": "5011055000", "삼도2동": "5011056000", "용담1동": "5011057000", "용담2동": "5011058000",
    "건입동": "5011059000", "화북동": "5011060000", "삼양동": "5011061000", "봉개동": "5011062000",
    "아라동": "5011063000", "오라동": "5011064000", "연동": "5011065000", "노형동": "5011066000",
    "외도동": "5011067000", "이호동": "5011068000", "도두동": "5011069000",
    "대정읍": "5013025000", "남원읍": "5013025300", "성산읍": "5013025900",
    "안덕면": "5013031000", "표선면": "5013032000",
    "송산동": "5013051000", "정방동": "5013052000", "중앙동": "5013053000", "천지동": "5013054000",
    "효돈동": "5013055000", "영천동": "5013056000", "동홍동": "5013057000", "서홍동": "5013058000",
    "대륜동": "5013059000", "대천동": "5013060000", "중문동": "5013061000", "예래동": "5013062000",
}


def adm_cd(region_name):
    if region_name not in ADM_CD:
        raise ValueError(f"행정동 코드 매핑 없음: {region_name!r}")
    return ADM_CD[region_name]


# ---------------------------------------------------------------- table definitions
# 각 테이블: name, comment, columns[(name, type, comment)], rows() 생성 함수, unique 키(검증용)
TABLES = []


def table(name, comment, columns, unique=None):
    def deco(fn):
        TABLES.append(dict(name=name, comment=comment, columns=columns, rows=fn, unique=unique))
        return fn
    return deco


@table(
    "datalab_night_visitor_monthly",
    "제주 야간관광 방문객 수 월별 추이 (한국관광 데이터랩, 2020-01~2026-10). 외국인은 원본에 2020년 데이터가 없어 2021-01부터",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM)"),
        ("visitor_type", "TEXT NOT NULL", "내외국인 구분 (내국인/외국인)"),
        ("night_visitor_cnt", "BIGINT", "야간관광객 수 (명)"),
    ],
    unique=("year_month", "visitor_type"),
)
def _():
    for p in files("*야간관광 방문객 수 추이.csv"):
        for r in read_rows(p):
            yield (ym(r[0]), r[1].strip(), to_int(r[2]))


@table(
    "datalab_night_visitor_region",
    "제주 야간관광 인기동네 - 읍면동별 전체 대비 야간관광 방문객 비율 순위 (한국관광 데이터랩, 기간별 집계)",
    [
        ("year_month_start", "CHAR(7) NOT NULL", "집계 시작 연월 (YYYY-MM)"),
        ("year_month_end", "CHAR(7) NOT NULL", "집계 종료 연월 (YYYY-MM)"),
        ("sigungu_name", "TEXT", "시군구명 (제주시/서귀포시)"),
        ("region_name", "TEXT NOT NULL", "읍면동(행정동) 이름, 팀 공통 키"),
        ("adm_cd", "CHAR(10) NOT NULL", "행정동 코드 (행정안전부 10자리)"),
        ("visitor_type", "TEXT NOT NULL", "내외국인 구분 (내국인/외국인)"),
        ("night_visitor_ratio", "NUMERIC(6,2)", "전체 방문객 대비 야간관광 방문객 수 비율 (%)"),
        ("rank", "INTEGER", "순위 (기간·구분 내)"),
    ],
    unique=("year_month_start", "visitor_type", "region_name"),
)
def _():
    for p in files("*야간관광 인기동네.csv"):
        s, e = period_of(p)
        for r in read_rows(p):
            yield (s, e, r[1].strip(), r[2].strip(), adm_cd(r[2].strip()), r[3].strip(), num(r[4]), to_int(r[5]))


@table(
    "datalab_tour_spending_monthly",
    "제주 관광 소비액 월별 추이 - 내국인/외국인/외지인/현지인 4종 통합 (한국관광 데이터랩). 원본 천원 단위를 원으로 환산",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM)"),
        ("visitor_type", "TEXT NOT NULL", "소비 주체 구분 (내국인/외국인/외지인/현지인)"),
        ("category", "TEXT", "대분류 (관광총소비)"),
        ("spending_krw", "BIGINT", "관광 지출액 (원, 원본 천원×1000)"),
    ],
    unique=("year_month", "visitor_type", "category"),
)
def _():
    for vt in ("내국인", "외국인", "외지인", "현지인"):
        for p in files(f"*({vt}) 관광 소비액 추이.csv"):
            for r in read_rows(p):
                # 외국인 파일은 4번째에 코드('00') 컬럼이 하나 더 있음 → 마지막 컬럼이 금액
                yield (ym(r[0]), vt, r[2].strip(), to_int(num(r[-1]) * 1000))


@table(
    "datalab_night_spending_ratio_monthly",
    "제주 야간관광 소비 비율 월별 추이 - 전체 관광소비 중 야간 소비 비율 (한국관광 데이터랩)",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM)"),
        ("visitor_type", "TEXT NOT NULL", "소비 주체 구분 (내국인/외국인/외지인/현지인)"),
        ("night_spending_ratio", "NUMERIC(6,2)", "야간관광 소비 비율 (%)"),
    ],
    unique=("year_month", "visitor_type"),
)
def _():
    for p in files("*야간관광 소비 비율 추이.csv"):
        for r in read_rows(p):
            yield (ym(r[0]), r[1].strip(), num(r[2]))


@table(
    "datalab_night_spending_region",
    "제주 야간관광 소비 인기동네 - 읍면동별 야간관광 소비 비율 순위 (한국관광 데이터랩, 기간별 집계)",
    [
        ("year_month_start", "CHAR(7) NOT NULL", "집계 시작 연월 (YYYY-MM)"),
        ("year_month_end", "CHAR(7) NOT NULL", "집계 종료 연월 (YYYY-MM)"),
        ("sigungu_name", "TEXT", "시군구명 (제주시/서귀포시)"),
        ("region_name", "TEXT NOT NULL", "읍면동(행정동) 이름, 팀 공통 키"),
        ("adm_cd", "CHAR(10) NOT NULL", "행정동 코드 (행정안전부 10자리)"),
        ("visitor_type", "TEXT NOT NULL", "소비 주체 구분 (내국인/외국인/외지인/현지인)"),
        ("night_spending_ratio", "NUMERIC(6,2)", "야간관광 소비 비율 (%)"),
        ("rank", "INTEGER", "순위 (기간·구분 내)"),
    ],
    unique=("year_month_start", "visitor_type", "region_name"),
)
def _():
    for p in files("*야간관광 소비 인기동네.csv"):
        s, e = period_of(p)
        for r in read_rows(p):
            yield (s, e, r[1].strip(), r[2].strip(), adm_cd(r[2].strip()), r[3].strip(), num(r[4]), to_int(r[5]))


POI_COLS = [
    ("year_month_start", "CHAR(7) NOT NULL", "집계 시작 연월 (YYYY-MM)"),
    ("year_month_end", "CHAR(7) NOT NULL", "집계 종료 연월 (YYYY-MM)"),
    ("rank", "INTEGER", "순위"),
    ("sigungu_name", "TEXT", "시군구명 (제주시/서귀포시)"),
    ("poi_name", "TEXT NOT NULL", "관심지점(관광지)명"),
    ("road_address", "TEXT", "도로명주소"),
    ("category_mid", "TEXT", "한국관광공사(KTO) 카테고리 중분류"),
    ("category_sub", "TEXT", "한국관광공사(KTO) 카테고리 소분류"),
]


def _poi_rows(pattern):
    for p in files(pattern):
        s, e = period_of(p)
        for r in read_rows(p):
            yield (s, e, to_int(r[0]), r[2].strip(), r[3].strip(), r[4].strip(), r[5].strip(), r[6].strip())


@table(
    "datalab_night_poi_rank",
    "제주 야간관광 인기관광지 순위 - 내비게이션 검색 기반 (한국관광 데이터랩, 기간별 집계)",
    [c if c[0] != "rank" else ("rank", "INTEGER", "전체 순위") for c in POI_COLS],
)
def _():
    yield from _poi_rows("*야간관광 인기관광지.csv")


@table(
    "datalab_night_poi_category_rank",
    "제주 야간관광 카테고리별 인기관광지 순위 - 내비게이션 검색 기반 (한국관광 데이터랩, 기간별 집계)",
    [c if c[0] != "rank" else ("rank", "INTEGER", "카테고리(중분류) 내 순위") for c in POI_COLS],
)
def _():
    yield from _poi_rows("*야간관광 카테고리별 인기관광지.csv")


@table(
    "bccard_industry_spending_monthly",
    "BC카드 업종별 이용금액 월별 추이 - 도민/내국인 관광객/외국인 관광객 (2020-01~2026-10)",
    [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM)"),
        ("consumer_type", "TEXT NOT NULL", "소비주체 구분 (도민/내국인 관광객/외국인 관광객)"),
        ("industry_name", "TEXT NOT NULL", "업종명"),
        ("spending_krw", "BIGINT", "소비금액 (원)"),
    ],
    unique=("year_month", "consumer_type", "industry_name"),
)
def _():
    for r in read_rows(os.path.join(raw("card"), "BC카드 업종별 이용금액_2020-01~2026-10.csv")):
        yield (ym(r[0]), r[1].strip(), r[2].strip(), to_int(r[3]))


@table(
    "card_region_industry_sales",
    "카드 사용 추이 - 읍면동·업종별 카드 매출액과 이용건수 (도민/내국인 관광객, 2020-01~2026-10). 같은 연월·구분·읍면동·업종에 여러 행이 있음(원본 그대로)",
    [
        ("id", "BIGSERIAL PRIMARY KEY", "행 번호 (적재 시 부여)"),
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM)"),
        ("consumer_type", "TEXT NOT NULL", "관광객 구분 (도민/내국인 관광객)"),
        ("region_name", "TEXT NOT NULL", "읍면동 이름, 팀 공통 키"),
        ("adm_cd", "CHAR(10) NOT NULL", "행정동 코드 (행정안전부 10자리, 원본의 7자리 구코드를 변환)"),
        ("industry_name", "TEXT NOT NULL", "업종명"),
        ("sales_krw", "BIGINT", "카드 매출액 (원)"),
        ("txn_cnt", "BIGINT", "카드 이용건수 (건)"),
    ],
)
def _():
    for r in read_rows(os.path.join(raw("card"), "카드 사용건 추이.csv")):
        yield (ym(r[0]), r[1].strip(), r[3].strip(), adm_cd(r[3].strip()), r[4].strip(), to_int(r[5]), to_int(r[6]))


# ---------------------------------------------------------------- validation
def build_all():
    out = []
    for t in TABLES:
        rows = list(t["rows"]())
        data_cols = [c[0] for c in t["columns"] if "SERIAL" not in c[1]]
        assert all(len(r) == len(data_cols) for r in rows), t["name"]
        if t["unique"]:
            idx = [data_cols.index(c) for c in t["unique"]]
            keys = [tuple(r[i] for i in idx) for r in rows]
            dup = len(keys) - len(set(keys))
            if dup:
                raise ValueError(f"{t['name']}: 키 {t['unique']} 중복 {dup}건")
        out.append((t, data_cols, rows))
    return out


# ---------------------------------------------------------------- DB
def load_env():
    path = os.path.join(REPO, ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def connect():
    import psycopg
    load_env()
    global SCHEMA
    SCHEMA = os.environ.get("PGSCHEMA", SCHEMA)
    url = os.environ.get("DATABASE_URL")
    return psycopg.connect(url) if url else psycopg.connect()  # PG* 환경변수 사용


TEAM_PERIOD = ("2020-01", "2026-10")      # 팀 통일 분석 기간 (2026-12-21 결정)
FK_RULES = {                                 # 팀 공통 외래키
    "year_month": ("dim_month", "year_month"),
    "region_name": ("dim_region", "region_name"),
    "adm_cd": ("dim_region", "adm_cd"),
}


def team_repo():
    load_env()
    return REPO  # 이 코드는 팀 레포 안(spending/)에 있음 → etl/upsert.py 를 바로 씀


def check_period(built, allow):
    """팀 기간(2020-01~2026-10) 밖의 행, 일별 테이블을 찾아 알림. allow 가 아니면 중단."""
    problems = []
    for t, cols, rows in built:
        types = {c: typ.upper() for c, typ, _ in t["columns"]}
        if any(typ.startswith("DATE") for typ in types.values()):
            problems.append(f"{t['name']}: 일별 테이블 (팀 기준은 월별 자료만)")
        for c in ("year_month", "year_month_start", "year_month_end"):
            if c in cols and rows:
                i = cols.index(c)
                vals = [str(r[i])[:7] for r in rows]
                out = sum(1 for v in vals if not TEAM_PERIOD[0] <= v <= TEAM_PERIOD[1])
                if out:
                    problems.append(f"{t['name']}: {c} 가 {min(vals)}~{max(vals)}, 팀 기간 밖 {out:,}행")
    for p in problems:
        print(f"  [기간 점검] {p}")
    if problems and not allow:
        print("[중단] 팀 기간(2020-01~2026-10, 월별)에 맞추거나, 팀과 합의했으면 --allow-outside-period 로 실행하세요.")
        sys.exit(1)


def sa_type(typ):
    t = typ.upper().replace("PRIMARY KEY", "").replace("NOT NULL", "").strip()
    m = re.fullmatch(r"(CHAR|VARCHAR)\((\d+)\)", t)
    if m:
        return f"sa.{m.group(1)}(length={m.group(2)})"
    m = re.fullmatch(r"NUMERIC\((\d+),\s*(\d+)\)", t)
    if m:
        return f"sa.NUMERIC(precision={m.group(1)}, scale={m.group(2)})"
    if t == "BIGSERIAL":
        return "sa.BIGINT(), sa.Identity()"
    return {"TEXT": "sa.TEXT()", "BIGINT": "sa.BIGINT()", "INTEGER": "sa.INTEGER()", "DATE": "sa.DATE()",
            "BOOLEAN": "sa.BOOLEAN()"}[t]


def migration_draft(tables):
    """팀 0001_baseline.py 와 같은 모양의 op.create_table 초안 (기본키 = unique, 공통 외래키 자동)"""
    up, down = [], []
    for t in tables:
        name, cols = t["name"], t["columns"]
        pk = list(t["unique"] or [c for c, typ, _ in cols if "PRIMARY KEY" in typ.upper()])
        if not pk:
            raise ValueError(f"{name}: 기본키로 쓸 unique 가 없음 (팀 규칙: 모든 테이블에 기본키)")
        lines = [f'    op.create_table(\n        "{name}",']
        for c, typ, cm in cols:
            nullable = not ("NOT NULL" in typ.upper() or "PRIMARY KEY" in typ.upper() or c in pk)
            lines.append(f'        sa.Column("{c}", {sa_type(typ)}, nullable={nullable}, comment={cm!r}),')
        for c, (rt, rc) in FK_RULES.items():
            if c in [x[0] for x in cols]:
                lines.append(f'        sa.ForeignKeyConstraint(["{c}"], ["{rt}.{rc}"], name="{name}_{c}_fkey"),')
        lines.append(f'        sa.PrimaryKeyConstraint({", ".join(repr(c) for c in pk)}, name="{name}_pkey"),')
        lines.append(f'        comment={t["comment"]!r},\n    )')
        up.append("\n".join(lines))
        down.append(f'    op.drop_table("{name}")')
    return ("def upgrade() -> None:\n" + "\n".join(up) + "\n\n\ndef downgrade() -> None:\n"
            + "\n".join(reversed(down)) + "\n")


def primary_key(conn, name):
    return [r[0] for r in conn.execute("""
        SELECT a.attname FROM pg_index i
        JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
        WHERE i.indrelid = %s::regclass AND i.indisprimary ORDER BY array_position(i.indkey, a.attnum)""",
        (f"{SCHEMA}.{name}",)).fetchall()]


def would_duplicate(conn, built):
    """다시 넣으면 행이 두 배가 되는 표: 기본키가 원본에 없는 자동 번호(id)인데 이미 자료가 있음 → [(표, 지금 행 수)]"""
    from psycopg import sql
    found = []
    for t, cols, _ in built:
        if set(primary_key(conn, t["name"])) - set(cols):
            n = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(SCHEMA, t["name"]))).fetchone()[0]
            if n:
                found.append((t["name"], n))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="DB 접속 없이 파싱/검증 + 기간 점검만")
    ap.add_argument("--migration", action="store_true", help="DB에 없는 테이블의 마이그레이션 초안을 migration_drafts/ 에 씀")
    ap.add_argument("--allow-outside-period", action="store_true", help="팀 기간 밖·일별 자료를 팀과 합의하고 올릴 때만")
    ap.add_argument("--skip-existing", action="store_true", help="다시 넣으면 두 배가 되는 표(기본키 id)에 자료가 있으면 그 표만 빼고 적재")
    ap.add_argument("--by", help="data_update_log 의 updated_by (기본: .env UPDATED_BY 또는 PC 사용자명)")
    ap.add_argument("--note", help="data_update_log 에 남길 변경 사유")
    args = ap.parse_args()

    built = build_all()
    for t, cols, rows in built:
        print(f"  {t['name']:<45} {len(rows):>8,} rows")
    check_period(built, args.allow_outside_period or args.migration)
    if args.dry_run:
        print("dry-run 완료 (DB에 아무것도 쓰지 않음)")
        return

    from psycopg import sql
    with connect() as conn:
        names = [t["name"] for t, _, _ in built]
        existing = {r[0] for r in conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema=%s AND table_name = ANY(%s)",
            (SCHEMA, names)).fetchall()}
        missing = [t for t, _, _ in built if t["name"] not in existing]

        if args.migration or missing:
            if not missing:
                print("DB에 없는 테이블이 없어 마이그레이션 초안이 필요 없습니다.")
                return
            os.makedirs(DRAFTS, exist_ok=True)
            path = os.path.join(DRAFTS, f"{missing[0]['name']}.py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(f'"""마이그레이션 초안: {", ".join(t["name"] for t in missing)}\n\n'
                        "팀 레포 db/ 에서 `alembic revision -m \"설명\"` 으로 파일을 만든 뒤 아래 두 함수를 붙여 넣고,\n"
                        "`alembic upgrade head --sql` 로 확인 → 디스코드 알림 → PR → 다른 사람이 Merge → DB 관리자가 upgrade\n"
                        '"""\nfrom alembic import op\nimport sqlalchemy as sa\n\n\n' + migration_draft(missing))
            print(f"[중단] DB에 없는 테이블 {len(missing)}개: {[t['name'] for t in missing]}")
            print(f"       테이블은 마이그레이션으로 만듭니다. 초안: {path}")
            sys.exit(0 if args.migration else 1)

        # 기본키가 자동 번호인 표에 자료가 이미 있으면 쓰기 전에 멈춤 (2026-12-23 최글라라 님 제보)
        dup = would_duplicate(conn, built)
        for name, n in dup:
            print(f"  [중복 방지] {name}: 이미 {n:,}행이 있습니다. 기본키가 id 뿐이라 다시 넣으면 같은 자료가 한 번 더 들어갑니다.")
        if dup and not args.skip_existing:
            print("[중단] DB에 아무것도 쓰지 않았습니다. 이 표를 빼고 나머지만 올리려면 --skip-existing 을 붙이세요.")
            sys.exit(1)
        built = [b for b in built if b[0]["name"] not in dict(dup)]

        # 데이터 적재: 임시표 → UPSERT (팀 레포 etl/upsert.py)
        sys.path.insert(0, os.path.join(team_repo(), "etl"))
        from upsert import upsert, log
        who = args.by or os.environ.get("UPDATED_BY") or os.environ.get("USERNAME") or os.environ.get("USER")
        with conn.transaction():
            for t, cols, rows in built:
                pk = primary_key(conn, t["name"])
                if not pk:
                    print(f"[중단] {t['name']}: 기본키가 없어 UPSERT 할 수 없습니다. 기본키 추가 마이그레이션이 먼저 필요합니다.")
                    raise SystemExit(1)
                db_cols = {r[0] for r in conn.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s",
                    (SCHEMA, t["name"])).fetchall()}
                if set(cols) - db_cols:
                    print(f"[중단] {t['name']}: DB에 없는 열 {sorted(set(cols) - db_cols)} → 열 추가 마이그레이션이 먼저 필요합니다.")
                    raise SystemExit(1)
                res = upsert(conn, t["name"], cols, pk, rows)
                log(conn, t["name"], res, who, args.note or ("업로드: " + t["comment"]))
                print(f"  {t['name']}: 원본 {res['rows']:,} → 추가 {res['inserted']:,} · 수정 {res['updated']:,} · 그대로 {res['unchanged']:,}")

                # 설명의 기간 글자가 실제 기간과 같은지 눈으로 확인하도록 출력
                pcol = next((c for c in ("year_month", "year_month_start", "base_date") if c in cols), None)
                if pcol:
                    lo, hi = conn.execute(sql.SQL("SELECT min({c})::text, max({c})::text FROM {t}").format(
                        c=sql.Identifier(pcol), t=sql.Identifier(SCHEMA, t["name"]))).fetchone()
                    cm = conn.execute("SELECT obj_description(%s::regclass)", (f"{SCHEMA}.{t['name']}",)).fetchone()[0] or ""
                    flag = "" if (lo[:7] in cm and hi[:7] in cm) else "  ⚠️ 설명의 기간 글자를 확인하세요 (바꾸려면 마이그레이션)"
                    print(f"      실제 기간 {lo}~{hi}{flag}")
    print(f"적재 완료 (하나의 트랜잭션, data_update_log 기록 updated_by={who})")


if __name__ == "__main__":
    main()
