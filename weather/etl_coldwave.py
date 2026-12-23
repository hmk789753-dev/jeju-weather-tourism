"""기상청 기상자료개방포털 '날씨 이슈별 데이터 › 한파' 제주 날짜별 자료 → 팀 DB weather_coldwave_daily (2026-12-22 최글라라).

원본: 로그인해서 받은 달별 zip (ISSUE_CW_DAY_YYYY-MM_*.zip 이 든 파일. 달에 따라 탭/쉼표, cp949/utf-8 이 섞여 있어 둘 다 읽음)
      파일은 GitHub 에 올리지 않음. 겨울 달(12·1·2월), 2020-01~2026-10 안의 달만 씀 (이 자료는 2020-11 부터 있음)
표는 마이그레이션 0006_weather_coldwave 가 만듦 (여기서 만들지 않음).

- 최저체감온도 빈칸 = 따뜻한 날이라 기상청이 값을 내지 않은 날 → 그대로 빈칸
- 영향예보: 그 달 전국 값이 하나도 없으면(2025-12~2026-02) '없음' 이 아니라 빈칸 (자료가 빠진 것)

실행 (레포 루트에서)
    python weather/etl_coldwave.py --src C:/Users/<나>/Downloads --dry-run   # DB 에 쓰지 않고 확인만
    python weather/etl_coldwave.py --src C:/Users/<나>/Downloads --by choi --note "무엇을 왜"
"""
import argparse
import csv
import getpass
import io
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'etl'))

TABLE = 'weather_coldwave_daily'
COLS = ['station_id', 'obs_date', 'year_month', 'min_windchill_c', 'advisory', 'impact_level']
PK = ['station_id', 'obs_date']
JEJU = '제주(184)'
WINTER = ('12', '01', '02')
FIRST, LAST = '2020-01', '2026-10'
C_DATE, C_STN, C_CHILL, C_ADV, C_IMP = '일시', '지점', '일최저체감온도(°C)', '한파특보(O/X)', '한파영향예보(단계)'


def months_in(src: Path):
    """폴더의 zip 중 한파 자료만 골라 (연월, 글자) 로. 다른 zip 은 건너뜀"""
    for f in sorted(src.glob('*.zip')):
        try:
            z = zipfile.ZipFile(f)
        except zipfile.BadZipFile:
            continue
        for name in z.namelist():
            m = re.match(r'ISSUE_CW_DAY_(\d{4}-\d{2})_', name)
            if not m:
                continue
            raw = z.read(name)
            if raw[:2] == b'PK':   # zip 안에 zip
                inner = zipfile.ZipFile(io.BytesIO(raw))
                raw = inner.read(inner.namelist()[0])
            try:
                yield m[1], raw.decode('utf-8-sig')
            except UnicodeDecodeError:
                yield m[1], raw.decode('cp949')


def read_all(src: Path) -> list[tuple]:
    rows = {}
    for ym, text in months_in(src):
        if ym[5:] not in WINTER or not FIRST <= ym <= LAST:
            continue
        tab = '\t' if '\t' in text.splitlines()[0] else ','
        recs = [{k.strip(): (v or '').strip() for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(text), delimiter=tab)]
        has_impact = any(r[C_IMP] for r in recs)
        for r in recs:
            if r[C_STN] != JEJU:
                continue
            assert r[C_DATE][:7] == ym, f'{ym} 파일에 다른 달 {r[C_DATE]}'
            rows[r[C_DATE]] = (184, r[C_DATE], ym, float(r[C_CHILL]) if r[C_CHILL] else None,
                               '없음' if r[C_ADV] == 'X' else r[C_ADV], (r[C_IMP] or '없음') if has_impact else None)
    return [rows[k] for k in sorted(rows)]


def main():
    ap = argparse.ArgumentParser(description='기상청 한파 자료 → 팀 DB')
    ap.add_argument('--src', required=True, type=Path, help='받은 zip 이 있는 폴더')
    ap.add_argument('--dry-run', action='store_true', help='DB 에 쓰지 않음')
    ap.add_argument('--by', default=getpass.getuser())
    ap.add_argument('--note', default='한파 날짜별 자료')
    a = ap.parse_args()
    rows = read_all(a.src)
    if not rows:
        sys.exit('한파 자료(ISSUE_CW_DAY_*.zip)를 찾지 못했습니다.')
    months = sorted({r[2] for r in rows})
    print(f'{len(rows):,}행 · {len(months)}개월 ({months[0]} ~ {months[-1]}) · 체감 영하 {sum(r[3] is not None and r[3] < 0 for r in rows)}일'
          f' · 특보 {sum(r[4] != "없음" for r in rows)}일 · 영향예보 {sum(r[5] not in (None, "없음") for r in rows)}일')
    if a.dry_run:
        return
    from app.db import connect
    from upsert import log, upsert
    with connect() as conn, conn.transaction():
        res = upsert(conn, TABLE, COLS, PK, rows)
        log(conn, TABLE, res, a.by, a.note)
    print(res)


if __name__ == '__main__':
    main()
