"""한국관광 데이터랩 '지역별 관광 현황 › 중심-연관관광지' 제주 월별 중심 관광지 (2020-01 ~ 2026-10) → jeju_db.

원본: etl/collect_datalab_center.py 가 받은 data/raw/datalab_center/raw/LN_03_01_043_YYYYMM.json (한 달 = 파일 1개)

- datalab_center_spot_monthly  제주 전체(SGG_CD=50) 월별 중심 관광지 상위 100곳
    중심 관광지 = 내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳.
    centrality(DGRE_CNTRL) = 연결 중심성 점수 (클수록 여행 동선의 중심). 방문객 수가 아님.
  2026-12-21 최글라라: 유료관광지 입장객(datalab_paid_attraction_monthly) 대신 씀 (어디 감나 '실제로 가는 곳').

다시 실행: 임시표 → UPSERT (etl/upsert.py). 표가 없으면 만들고 설명(COMMENT)을 붙임.

실행 (레포 루트에서)
    python etl/load_datalab_center.py --dry-run   # DB 에 쓰지 않고 행 수·기간만 확인
    python etl/load_datalab_center.py --by choi --note "무엇을 왜"
"""
import argparse
import getpass
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'etl'))
from app.db import connect  # noqa: E402
from upsert import log, upsert  # noqa: E402

RAW = ROOT / 'data' / 'raw' / 'datalab_center' / 'raw'
SRC = '한국관광 데이터랩 지역별 관광 현황 › 중심-연관관광지 (제주 전체, getTempleteData qid=LN_03_01_043)'
TABLE = 'datalab_center_spot_monthly'
COLS = ['year_month', 'poi_id', 'rank', 'spot_name', 'sigungu', 'category_large', 'category_mid', 'centrality', 'lat', 'lon']
DDL = f"""
    CREATE TABLE IF NOT EXISTS {TABLE} (
        year_month     char(7) NOT NULL REFERENCES dim_month(year_month),
        poi_id         text    NOT NULL,
        rank           integer NOT NULL,
        spot_name      text    NOT NULL,
        sigungu        text,
        category_large text,
        category_mid   text,
        centrality     double precision NOT NULL,
        lat            double precision,
        lon            double precision,
        PRIMARY KEY (year_month, poi_id))"""
COMMENT = ('제주 월별 중심 관광지 상위 100곳 - 내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳 '
           '(한국관광 데이터랩 지역별 관광 현황 › 중심-연관관광지, 제주특별자치도 전체, 2020-01~2026-10). 방문객 수가 아님')
COL_COMMENTS = {
    'poi_id': '데이터랩 장소 ID (CNTRL_POI_ID)', 'rank': '그 달 순위 (데이터랩 RK)', 'spot_name': '관광지 이름 (데이터랩 표기)',
    'sigungu': '제주시 / 서귀포시', 'category_large': '데이터랩 분류 대 (예: 관광지)', 'category_mid': '데이터랩 분류 중 (예: 쇼핑·자연관광)',
    'centrality': '연결 중심성 (DGRE_CNTRL, 클수록 다른 관광지와 많이 이어짐)', 'lat': '위도', 'lon': '경도',
}


def read_all():
    files = sorted(RAW.glob('LN_03_01_043_*.json'))
    rows = {}
    for f in files:
        for r in json.loads(f.read_text(encoding='utf-8')).get('list', []):
            ym = r['BASE_YM'][:4] + '-' + r['BASE_YM'][4:6]
            rows[(ym, r['CNTRL_POI_ID'])] = (ym, r['CNTRL_POI_ID'], int(r['RK']), r['CNTRL_TAR_NM'].strip(), r.get('CNTRL_SGG_NM'),
                                            r.get('CNTRL_CATE_NM_LARGE'), r.get('CNTRL_CATE_NM_MIDL'), float(r['DGRE_CNTRL']),
                                            r.get('CNTRL_POI_Y_COORD'), r.get('CNTRL_POI_X_COORD'))
    return files, list(rows.values())


def main():
    ap = argparse.ArgumentParser(description='데이터랩 제주 중심 관광지 → jeju_db (임시표 → UPSERT)')
    ap.add_argument('--by', default=getpass.getuser(), help='이력에 남길 이름')
    ap.add_argument('--note', default='', help='이력 메모')
    ap.add_argument('--dry-run', action='store_true', help='DB 에 쓰지 않고 확인만')
    a = ap.parse_args()
    files, rows = read_all()
    yms = sorted({r[0] for r in rows})
    print(f'JSON {len(files)}개 읽음 → {len(rows):,}행' + (f', {yms[0]} ~ {yms[-1]} ({len(yms)}개월)' if yms else ''))
    if a.dry_run or not rows:
        return
    conn = connect()
    with conn.transaction():
        conn.execute(DDL)
        conn.execute(f"COMMENT ON TABLE {TABLE} IS '" + COMMENT.replace("'", "''") + "'")
        for c, t in COL_COMMENTS.items():
            conn.execute(f"COMMENT ON COLUMN {TABLE}.{c} IS '" + t.replace("'", "''") + "'")
        res = upsert(conn, TABLE, COLS, ['year_month', 'poi_id'], rows)
        log(conn, TABLE, res, a.by, f'업로드: {SRC} JSON {len(files)}개' + (f' · {a.note}' if a.note else ''))
        print(f"  {TABLE}: 원본 {res['rows']:,}행 → 추가 {res['inserted']:,} · 수정 {res['updated']:,} · 그대로 {res['unchanged']:,}")
    conn.close()


if __name__ == '__main__':
    main()
