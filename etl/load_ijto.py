"""제주관광빅데이터플랫폼(데이터픽 18개 + SKT·리·부속섬 3개) CSV를 jeju_db에 적재.

- 테이블 21개, 모두 year_month char(7) -> dim_month 외래키, 읍면동이 있으면 adm_cd -> dim_region 외래키
- 한 트랜잭션: 하나라도 실패하면 아무것도 남지 않음
- 다시 실행: 임시표 → UPSERT (etl/upsert.py). 같은 원본이면 DB가 바뀌지 않음, 테이블을 지우지 않음
- 원본 파일은 GitHub에 올리지 않음. 출처는 etl/README.md

실행 (레포 루트에서): python etl/load_ijto.py --src C:/Users/<나>/Downloads
  --src 폴더 안에 ijto/19_*.csv … 와 SKT·리 단위·부속섬 CSV 가 있어야 함
"""
import argparse
import csv
import getpass
import glob
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'etl'))
from app.db import connect  # noqa: E402
from upsert import log, upsert  # noqa: E402

down = ''

SRC = '제주관광빅데이터플랫폼'


def ym(v):
    v = v.replace('-', '').strip()
    return f'{v[:4]}-{v[4:6]}'


def i(v):
    return int(v.replace(',', '').strip())


def f(v):
    return float(v.replace(',', '').strip())


# (테이블, 파일, 표 설명, [(컬럼, 자료형, 설명)], 기본키, 행 변환 함수, 순번 컬럼 기준 키 인덱스 또는 None)
T = [
    ('ijto_foreign_visitor_country_monthly', 'ijto/19_*.csv', '국가별 외국인 입도객 (월)',
     [('year_month', 'char(7)', '연월'), ('region_group', 'text', '대륙/지역'), ('country', 'text', '국가'),
      ('visitors', 'integer', '입도객 수(명)')],
     ['year_month', 'region_group', 'country'], lambda r: (ym(r[0]), r[1], r[2], i(r[3]))),
    ('ijto_domestic_visitor_purpose_monthly', 'ijto/20_*.csv', '방문 목적별 내국인 입도객 (월)',
     [('year_month', 'char(7)', '연월'), ('purpose', 'text', '방문 목적'), ('visitors', 'integer', '입도객 수(명)')],
     ['year_month', 'purpose'], lambda r: (ym(r[0]), r[1], i(r[2]))),
    ('ijto_domestic_visitor_type_monthly', 'ijto/40_*.csv', '방문 형태별 내국인 입도객 (월, 개별/패키지 등)',
     [('year_month', 'char(7)', '연월'), ('type_group', 'text', '관광 구분'), ('travel_type', 'text', '방문 형태'),
      ('visitors', 'integer', '입도객 수(명)')],
     ['year_month', 'type_group', 'travel_type'], lambda r: (ym(r[0]), r[1], r[2], i(r[3]))),
    ('ijto_visitor_origin_sigungu_monthly', 'ijto/23_*.csv', '제주 방문 관광객 거주지 분포 (월 × 거주 시군구)',
     [('year_month', 'char(7)', '연월'), ('origin_sido', 'text', '거주 시도'), ('origin_sigungu_cd', 'text', '거주 시군구 코드'),
      ('origin_sigungu', 'text', '거주 시군구'), ('visitors', 'integer', '방문 관광객 수(명)')],
     ['year_month', 'origin_sigungu_cd'], lambda r: (ym(r[0]), r[1], r[2], r[3], i(r[4]))),
    ('ijto_visitor_gender_age_monthly', 'ijto/89_*.csv', '제주 방문객 성별·연령대 (월). 원본의 성별 파일과 연령대별 파일은 내용이 같음',
     [('year_month', 'char(7)', '연월'), ('gender', 'text', '성별 M/W'), ('age_group', 'smallint', '연령대 (10=10대 … 70=70대 이상)'),
      ('visitors', 'integer', '방문객 수(명)')],
     ['year_month', 'gender', 'age_group'], lambda r: (ym(r[0]), r[3], i(r[4]), i(r[5]))),
    ('ijto_air_monthly', 'ijto/50_*.csv', '제주 항공 운항·여객 (월)',
     [('year_month', 'char(7)', '연월'), ('flights', 'integer', '운항 횟수'), ('passengers', 'integer', '여객 수(명)')],
     ['year_month'], lambda r: (ym(r[0]), i(r[1]), i(r[2]))),
    ('ijto_ferry_monthly', 'ijto/52_*.csv', '제주 여객선 이용객 (월)',
     [('year_month', 'char(7)', '연월'), ('routes', 'smallint', '항로 수'), ('passengers', 'integer', '여객 수(명)'),
      ('vehicles', 'integer', '차량 수')],
     ['year_month'], lambda r: (ym(r[0]), i(r[1]), i(r[2]), i(r[3]))),
    ('ijto_cruise_ship_monthly', 'ijto/59_*.csv', '크루즈 입항 선박별 승객 (월, 입항 연월 기준)',
     [('year_month', 'char(7)', '입항 연월'), ('ship_name', 'text', '선박명'), ('total_passengers', 'integer', '총 승객'),
      ('korean_passengers', 'integer', '한국인 승객'), ('foreign_passengers', 'integer', '외국인 승객')],
     ['year_month', 'ship_name'], lambda r: (ym(r[0]), r[1], i(r[2]), i(r[3]), i(r[4]))),
    ('ijto_cruise_foreign_country_monthly', 'ijto/49_*.csv', '외국인 크루즈 입도객 국가별 (월)',
     [('year_month', 'char(7)', '연월'), ('country', 'text', '국가'), ('passengers', 'integer', '크루즈 입국자 수(명)')],
     ['year_month', 'country'], lambda r: (ym(r[0]), r[1], i(r[2]))),
    ('ijto_charter_bus_monthly', 'ijto/56_*.csv', '전세버스 가동률 (월)',
     [('year_month', 'char(7)', '연월'), ('buses_owned', 'integer', '보유 대수'), ('buses_operated', 'integer', '월간 운행 대수'),
      ('passengers', 'integer', '수송 인원'), ('utilization_pct', 'numeric(5,2)', '가동률(%)')],
     ['year_month'], lambda r: (ym(r[0]), i(r[1]), i(r[2]), i(r[3]), f(r[4]))),
    ('ijto_navigation_arrival_region_monthly', 'ijto/46_*.csv', '내비게이션 도착 건수 읍면동별 (월). 원본의 차량 도착 수 파일과 내용이 같음. 원본 읍면동 코드는 옛 8자리라 이름으로 adm_cd 연결',
     [('year_month', 'char(7)', '주행 연월'), ('adm_cd', 'varchar(10)', '행정동 코드 (dim_region)'),
      ('old_emd_cd', 'text', '원본 읍면동 코드 (옛 8자리)'), ('region_name', 'text', '읍면동'), ('arrivals', 'integer', '도착 건수')],
     ['year_month', 'adm_cd'], None),
    ('ijto_oreum_arrival_monthly', 'ijto/91_*.csv', '오름별 차량 도착 수 (월). 같은 이름·주소에 행이 2개인 달이 있어(도착 지점이 둘로 보임) point_no로 구분, 분석 시 SUM',
     [('year_month', 'char(7)', '연월'), ('place_name', 'text', '오름 이름'), ('address', 'text', '주소'),
      ('point_no', 'smallint', '같은 이름·주소 안의 원본 행 순번'), ('resident_arrivals', 'integer', '도민 도착 수'),
      ('tourist_arrivals', 'integer', '관광객 도착 수'), ('total_arrivals', 'integer', '전체 도착 수')],
     ['year_month', 'place_name', 'address', 'point_no'], 'seq3'),
    ('ijto_gotjawal_arrival_monthly', 'ijto/92_*.csv', '곶자왈별 차량 도착 수 (월). 같은 이름·주소에 행이 2개인 달이 있어 point_no로 구분, 분석 시 SUM',
     [('year_month', 'char(7)', '연월'), ('place_name', 'text', '곶자왈 이름'), ('address', 'text', '주소'),
      ('point_no', 'smallint', '같은 이름·주소 안의 원본 행 순번'), ('resident_arrivals', 'integer', '도민 도착 수'),
      ('tourist_arrivals', 'integer', '관광객 도착 수'), ('total_arrivals', 'integer', '전체 도착 수')],
     ['year_month', 'place_name', 'address', 'point_no'], 'seq3'),
    ('ijto_hallasan_visitor_monthly', 'ijto/53_*.csv', '한라산 탐방객 (월)',
     [('year_month', 'char(7)', '연월'), ('visitors', 'integer', '탐방객 수(명)')],
     ['year_month'], lambda r: (ym(r[0]), i(r[1]))),
    ('ijto_golf_visitor_monthly', 'ijto/54_*.csv', '골프장 내장객 (월, 도내 / 도외 및 외국인)',
     [('year_month', 'char(7)', '연월'), ('visitor_group', 'text', '도내 / 도외 및 외국인'), ('visitors', 'integer', '내장객 수(명)')],
     ['year_month', 'visitor_group'], lambda r: (ym(r[0]), r[1], i(r[2]))),
    ('ijto_foreign_card_region_monthly', 'ijto/55_*.csv', '외국인 관광객 출신 권역별·업종별 카드 소비 (월)',
     [('year_month', 'char(7)', '연월'), ('user_type', 'text', '이용자 구분'), ('industry', 'text', '업종'),
      ('origin_region', 'text', '출신 권역'), ('use_count', 'integer', '이용 건수'), ('spending_krw', 'bigint', '소비 금액(원)')],
     ['year_month', 'user_type', 'industry', 'origin_region'], lambda r: (ym(r[0]), r[1], r[2], r[3], i(r[4]), i(r[5]))),
    ('ijto_foreign_spending_country_monthly', 'ijto/60_*.csv', '국가별·업종별 외국인 카드 소비 (월). 원본에 칸이 없는 세부 구분(읍면동으로 보임) 때문에 한 조합에 최대 43행 → row_no로 구분, 분석 시 반드시 SUM',
     [('year_month', 'char(7)', '연월'), ('industry', 'text', '업종'), ('country', 'text', '국가'),
      ('row_no', 'smallint', '같은 연월·업종·국가 안의 원본 행 순번'), ('use_count', 'integer', '이용 건수'),
      ('spending_krw', 'bigint', '소비 금액(원)')],
     ['year_month', 'industry', 'country', 'row_no'], 'seq60'),
    ('ijto_dining_price_monthly', 'ijto/63_*.csv', '제주 외식 물가 메뉴별 (월)',
     [('year_month', 'char(7)', '연월'), ('region', 'text', '지역'), ('menu', 'text', '메뉴'), ('price_krw', 'integer', '가격(원)')],
     ['year_month', 'region', 'menu'], lambda r: (ym(r[0]), r[1], r[2], i(r[3]))),
    ('skt_floating_population_monthly', '제주 SKT*.csv|SKT 읍면동별 유동인구*.csv', 'SKT 읍면동별 유동인구 (월, 제주관광빅데이터플랫폼 제공)',
     [('year_month', 'char(7)', '연월'), ('adm_cd', 'varchar(10)', '행정동 코드 (dim_region)'),
      ('domestic', 'integer', '내국인 방문객 수'), ('foreign_visitors', 'integer', '외국인 방문객 수'), ('total', 'integer', '총 방문객 수')],
     ['year_month', 'adm_cd'], lambda r: (ym(r[0]), r[1], i(r[5]), i(r[6]), i(r[7]))),
    ('ijto_ri_visitor_monthly', '제주도 리 단위 내외국인 방문객*.csv', '리 단위 내·외국인 방문객 (월, 12개 읍면)',
     [('year_month', 'char(7)', '연월'), ('ri_cd', 'varchar(10)', '리 코드'), ('ri_name', 'text', '리'),
      ('adm_cd', 'varchar(10)', '읍면동 코드 (dim_region)'), ('total', 'integer', '총 방문객 수'),
      ('domestic', 'integer', '내국인 방문객 수'), ('foreign_visitors', 'integer', '외국인 방문객 수')],
     ['year_month', 'ri_cd'], lambda r: (ym(r[0]), r[1], r[2], r[3], i(r[7]), i(r[8]), i(r[9]))),
    ('ijto_island_visitor_monthly', '제주 부속섬 방문객 현황*.csv', '부속섬 5곳 방문객 (월)',
     [('year_month', 'char(7)', '연월'), ('island', 'text', '섬 이름'), ('visitors', 'integer', '방문객 수(명)')],
     ['year_month', 'island'], lambda r: (ym(r[0]), r[1], i(r[2]))),
]


def find(pat):
    for p in pat.split('|'):
        g = glob.glob(down + p)
        if g:
            assert len(g) == 1, g
            return g[0]
    raise FileNotFoundError(pat)


def main():
    global down
    ap = argparse.ArgumentParser(description='제주관광빅데이터플랫폼 CSV 21개 → jeju_db (임시표 → UPSERT)')
    ap.add_argument('--src', required=True, help='원본 CSV 가 있는 폴더 (예: Downloads)')
    ap.add_argument('--by', default=getpass.getuser(), help='이력에 남길 이름')
    a = ap.parse_args()
    down = a.src.replace('\\', '/').rstrip('/') + '/'
    conn = connect()
    region = {r['region_name']: r['adm_cd'] for r in conn.execute('SELECT region_name, adm_cd FROM dim_region')}
    out = []
    with conn.transaction():
        for name, pat, desc, cols, pk, conv in T:
            path = find(pat)
            rows = list(csv.reader(open(path, encoding='utf-8-sig')))[1:]
            if conv is None:  # 내비게이션: 이름 -> adm_cd
                data = [(ym(r[0]), region[r[2]], r[1], r[2], i(r[3])) for r in rows]
            elif conv in ('seq3', 'seq60'):
                n = defaultdict(int)
                data = []
                for r in rows:
                    if conv == 'seq3':
                        k = (r[0], r[1], r[2]); n[k] += 1
                        data.append((ym(r[0]), r[1], r[2], n[k], i(r[3]), i(r[4]), i(r[5])))
                    else:
                        assert r[1] == '외국인 관광객'
                        k = (r[0], r[2], r[5]); n[k] += 1
                        data.append((ym(r[0]), r[2], r[5], n[k], i(r[3]), i(r[4])))
            else:
                data = [conv(r) for r in rows]
            fk = ['FOREIGN KEY (year_month) REFERENCES dim_month(year_month)']
            if any(c[0] == 'adm_cd' for c in cols):
                fk.append('FOREIGN KEY (adm_cd) REFERENCES dim_region(adm_cd)')
            body = ',\n  '.join([f'{c} {t} NOT NULL' for c, t, _ in cols] + [f'PRIMARY KEY ({", ".join(pk)})'] + fk)
            conn.execute(f'CREATE TABLE IF NOT EXISTS {name} (\n  {body}\n)')
            res = upsert(conn, name, [c for c, _, _ in cols], pk, data)
            conn.execute(f"COMMENT ON TABLE {name} IS '{desc.replace(chr(39), chr(39)*2)} (출처: {SRC})'")
            for c, _, cd in cols:
                conn.execute(f"COMMENT ON COLUMN {name}.{c} IS '{cd}'")
            got = conn.execute(f'SELECT count(*) n, min(year_month) a, max(year_month) b FROM {name}').fetchone()
            assert got['n'] >= len(rows), (name, got, len(rows))
            log(conn, name, res, a.by, f"업로드: {desc} ({SRC}, {got['a']}~{got['b']}). 원본 파일 {path.replace(down, '')}")
            out.append((name, got['n'], got['a'], got['b'], res))
    conn.commit()  # 기준표 조회로 이미 트랜잭션이 열려 있으므로 마지막에 확정
    for o in out:
        print(*o)


if __name__ == '__main__':
    main()
