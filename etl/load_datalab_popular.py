"""한국관광 데이터랩 '지역별 관광 현황 › 인기관광지' 제주 (2018-01 ~ 2026-11) → jeju_db.

원본: etl/collect_datalab_popular.py 가 받은 data/raw/datalab_popular/raw/*.json (요청 1건 = 파일 1개)

- datalab_popular_spot_monthly   인기관광지 월별 Top 100 (모바일 내비게이션 목적지 검색 수)
                                 visitor_type: 전체 / 현지인(제주 거주) / 외지인
- datalab_paid_attraction_monthly 주요 유료관광지점 월별 입장객 수 (실제 입장객, 문화체육관광부 집계)
                                 visitor_type: 전체 / 내국인 / 외국인

다시 실행: 임시표 → UPSERT (etl/upsert.py). 표가 없으면 만들고 설명(COMMENT)을 붙임.

실행 (레포 루트에서)
    python etl/load_datalab_popular.py --dry-run   # DB 에 쓰지 않고 행 수·기간만 확인
    python etl/load_datalab_popular.py --by choi --note "무엇을 왜"
"""
import argparse
import getpass
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'etl'))
from app.db import connect  # noqa: E402
from upsert import log, upsert  # noqa: E402

RAW = ROOT / 'data' / 'raw' / 'datalab_popular' / 'raw'
SRC = '한국관광 데이터랩 지역별 관광 현황 › 인기관광지 (제주, getTempleteData)'

RANK = {'LN_03_01_038': ('전체', 'SRCH_CNT'), 'LN_03_01_036': ('현지인', 'SRCH_NTV_CNT'), 'LN_03_01_037': ('외지인', 'SRCH_CNT')}
PAID = {'LN_03_012_001_001': ('전체', 'ALL_TOU_NUM'), 'LN_03_012_001_002': ('내국인', 'NATI_TOU_NUM'),
        'LN_03_012_001_003': ('외국인', 'FRN_TOU_NUM')}

DDL = {
    'datalab_popular_spot_monthly': ("""
        CREATE TABLE IF NOT EXISTS datalab_popular_spot_monthly (
            year_month   char(7) NOT NULL REFERENCES dim_month(year_month),
            visitor_type text    NOT NULL,
            poi_id       text    NOT NULL,
            rank         integer NOT NULL,
            spot_name    text    NOT NULL,
            category     text,
            search_count integer NOT NULL,
            PRIMARY KEY (year_month, visitor_type, poi_id))""",
        '제주 인기관광지 월별 Top 100 - 모바일 내비게이션 목적지 검색 수 (한국관광 데이터랩 지역별 관광 현황 › 인기관광지, 2018-01~). 검색 수 기준이며 실제 방문객 수가 아님. 공항·항구 같은 교통시설도 포함',
        {'visitor_type': '전체 / 현지인(제주 거주) / 외지인', 'poi_id': '데이터랩 장소 ID (MD5_POI_ID)', 'rank': '그 달 순위 (데이터랩 값)',
         'spot_name': '장소 이름 (데이터랩 표기)', 'category': '데이터랩 분류 (KTO_CATE_NAME_B, 예: 자연관광·교통시설)',
         'search_count': '그 달 내비게이션 목적지 검색 수'}),
    'datalab_paid_attraction_monthly': ("""
        CREATE TABLE IF NOT EXISTS datalab_paid_attraction_monthly (
            year_month      char(7) NOT NULL REFERENCES dim_month(year_month),
            visitor_type    text    NOT NULL,
            attraction_name text    NOT NULL,
            sigungu         text,
            visitors        integer NOT NULL,
            PRIMARY KEY (year_month, visitor_type, attraction_name))""",
        '제주 주요 유료관광지점 월별 입장객 수 (한국관광 데이터랩 지역별 관광 현황 › 인기관광지, 원자료 문화체육관광부 주요관광지점 입장객 통계, 2018-01~). 실제 입장객 수',
        {'visitor_type': '전체 / 내국인 / 외국인', 'attraction_name': '관광지점 이름 (데이터랩 표기)', 'sigungu': '제주시 / 서귀포시',
         'visitors': '그 달 입장객 수 (명)'}),
}


def ym(s: str) -> str:
    return f'{s[:4]}-{s[4:6]}'


def read_all():
    files = sorted(RAW.glob('*.json'))
    if not files:
        sys.exit(f'{RAW} 에 JSON 이 없습니다. 먼저 python etl/collect_datalab_popular.py')
    rank, paid = {}, {}
    for f in files:
        qid, a, b = f.stem.rsplit('_', 2)
        rows = json.loads(f.read_text(encoding='utf-8')).get('list') or []
        if qid in RANK:
            vt, cnt = RANK[qid]
            for r in rows:
                k = (ym(a), vt, r['MD5_POI_ID'])
                if k in rank:   # 같은 달 같은 장소가 두 번이면 검색 수를 더함 (지금까지 없음)
                    rank[k] = rank[k][:6] + (rank[k][6] + int(r[cnt]),)
                    continue
                rank[k] = (*k, int(r['RK']), r['ITS_BRO_NM'].strip(), r.get('KTO_CATE_NAME_B'), int(r[cnt]))
        elif qid in PAID:
            vt, cnt = PAID[qid]
            for r in rows:
                if str(r.get(cnt) or '').strip() in ('', '-'):   # 데이터랩은 집계 안 된 달을 '-' 로 줌 → 빈 값과 같이 건너뜀
                    continue
                k = (ym(r['BASE_YM']), vt, r['TAR_ID'].strip())
                v = int(float(r[cnt]))
                paid[k] = (*k, r.get('SGG_NM'), v + (paid[k][4] if k in paid else 0))
    return files, list(rank.values()), list(paid.values())


def main():
    ap = argparse.ArgumentParser(description='데이터랩 제주 인기관광지·유료관광지 입장객 → jeju_db (임시표 → UPSERT)')
    ap.add_argument('--by', default=getpass.getuser(), help='이력에 남길 이름')
    ap.add_argument('--note', default='', help='이력 메모')
    ap.add_argument('--dry-run', action='store_true', help='DB 에 쓰지 않고 확인만')
    a = ap.parse_args()
    files, rank, paid = read_all()
    print(f'JSON {len(files)}개 읽음')
    for name, rows in [('인기관광지', rank), ('유료관광지 입장객', paid)]:
        yms = sorted({r[0] for r in rows})
        if not yms:
            print(f'  {name}: 아직 받은 자료 없음')
            continue
        print(f'  {name}: {len(rows):,}행, {yms[0]} ~ {yms[-1]} ({len(yms)}개월), 구분별 ' + str(dict(Counter(r[1] for r in rows))))
    if a.dry_run:
        return
    jobs = [
        ('datalab_popular_spot_monthly', ['year_month', 'visitor_type', 'poi_id', 'rank', 'spot_name', 'category', 'search_count'],
         ['year_month', 'visitor_type', 'poi_id'], rank, '인기관광지 월별 Top 100 (전체·현지인·외지인)'),
        ('datalab_paid_attraction_monthly', ['year_month', 'visitor_type', 'attraction_name', 'sigungu', 'visitors'],
         ['year_month', 'visitor_type', 'attraction_name'], paid, '주요 유료관광지점 월별 입장객 (전체·내국인·외국인)'),
    ]
    conn = connect()
    with conn.transaction():
        for table, cols, pk, rows, what in jobs:
            ddl, comment, col_comments = DDL[table]
            conn.execute(ddl)
            conn.execute(f"COMMENT ON TABLE {table} IS '" + comment.replace("'", "''") + "'")
            for c, t in col_comments.items():
                conn.execute(f"COMMENT ON COLUMN {table}.{c} IS '" + t.replace("'", "''") + "'")
            res = upsert(conn, table, cols, pk, rows)
            log(conn, table, res, a.by, f'업로드: {SRC} JSON {len(files)}개, {what}' + (f' · {a.note}' if a.note else ''))
            print(f"  {table}: 원본 {res['rows']:,}행 → 추가 {res['inserted']:,} · 수정 {res['updated']:,} · 그대로 {res['unchanged']:,}")
    conn.close()


if __name__ == '__main__':
    main()
