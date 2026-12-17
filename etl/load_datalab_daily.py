"""한국관광 데이터랩 '지역별 관광지출액' 제주 월별 zip (2024-01 ~ 2026-10, 내국인·외국인 68개) → jeju_db.

zip 하나 = 한 달 × 방문객 구분. 안에 CSV 3개:
- 관광소비 추이   → datalab_tour_spending_daily_2024_2026       (일별 × 중분류 소비액, 천원 → 원)
- 업종별 지출액   → datalab_tour_spending_industry_share_2024_2026 (업종 대·중분류 지출 비율)
- 지역별 지출액   → datalab_tour_spending_sigungu_share_2024_2026  (제주시/서귀포시 지출 비율)

팀원 테이블(2018~2023, 김경철)과 합치지 않고 _2024_2026 테이블에 따로 둠.
다시 실행: 임시표 → UPSERT (etl/upsert.py). 원본 zip은 GitHub에 올리지 않음.

실행 (레포 루트에서): python etl/load_datalab_daily.py --src C:/Users/<나>/Downloads
  --src 폴더 안의 2024/ 2025/ 2026/ 에 '2024_01_내국인.zip' 같은 파일이 있어야 함
"""
import argparse
import csv
import getpass
import glob
import io
import os
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'etl'))
from app.db import connect  # noqa: E402
from upsert import log, upsert  # noqa: E402

SRC = '한국관광 데이터랩 지역별 관광지출액 (제주, 월별 zip)'
NAME = re.compile(r'(\d{4})_(\d{2})_(내국인|외국인)\.zip$')


def read_csv(z: zipfile.ZipFile, part: str) -> list[dict]:
    name = next(n for n in z.namelist() if part in n)
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8-sig')))


def won(v: str) -> int:
    return round(float(v) * 1000)   # 천원 → 원


def read_all(src: str):
    files = sorted(f for f in glob.glob(os.path.join(src, '202[4-6]', '*.zip')) if NAME.search(f))
    if not files:
        sys.exit(f'{src}/2024 등에 YYYY_MM_내국인.zip 파일이 없습니다.')
    daily, ind, reg = [], [], []
    for f in files:
        y, m, vt = NAME.search(f).groups()
        ym = f'{y}-{m}'
        with zipfile.ZipFile(f) as z:
            for r in read_csv(z, '관광소비 추이'):
                d = r['기준년월']
                if r['소비액(천원)'] == '':
                    continue
                daily.append((date(int(d[:4]), int(d[4:6]), int(d[6:8])), ym, vt, r['중분류'], won(r['소비액(천원)'])))
            for r in read_csv(z, '업종별 지출액'):
                ind.append((ym, vt, r['대분류'], r['중분류'], r['대분류 지출액 비율'] or None, r['중분류 지출액 비율'] or None))
            for r in read_csv(z, '지역별 지출액'):
                reg.append((ym, vt, r['기초지자체 명'], r['기초지자체 지출액 비율(%)'] or None))
    return files, daily, ind, reg


def main():
    ap = argparse.ArgumentParser(description='데이터랩 제주 관광지출액 zip → jeju_db (임시표 → UPSERT)')
    ap.add_argument('--src', required=True, help='2024/ 2025/ 2026/ 폴더가 있는 곳 (예: Downloads)')
    ap.add_argument('--by', default=getpass.getuser(), help='이력에 남길 이름')
    a = ap.parse_args()
    files, daily, ind, reg = read_all(a.src)
    print(f'zip {len(files)}개 읽음')
    jobs = [
        ('datalab_tour_spending_daily_2024_2026', ['spend_date', 'year_month', 'visitor_type', 'category', 'spending_krw'],
         ['spend_date', 'visitor_type', 'category'], daily, "일별·중분류별 소비액, 천원→원 환산, category='관광총소비'가 합계"),
        ('datalab_tour_spending_industry_share_2024_2026',
         ['year_month', 'visitor_type', 'industry_large', 'industry_mid', 'large_share_pct', 'mid_share_pct'],
         ['year_month', 'visitor_type', 'industry_large', 'industry_mid'], ind, '업종 대·중분류 지출 비율 월별'),
        ('datalab_tour_spending_sigungu_share_2024_2026', ['year_month', 'visitor_type', 'sigungu_name', 'share_pct'],
         ['year_month', 'visitor_type', 'sigungu_name'], reg, '제주시/서귀포시 지출 비율 월별'),
    ]
    conn = connect()
    with conn.transaction():
        for table, cols, pk, rows, what in jobs:
            res = upsert(conn, table, cols, pk, rows)
            log(conn, table, res, a.by, f'업로드: {SRC} {len(files)}개, {what}')
            print(f"  {table}: 원본 {res['rows']:,}행 → 추가 {res['inserted']:,} · 수정 {res['updated']:,} · 그대로 {res['unchanged']:,}")
    conn.close()


if __name__ == '__main__':
    main()
