# -*- coding: utf-8 -*-
"""
제주 날씨 데이터 정제 → 팀 PostgreSQL 업로드

기상청 기상자료개방포털에서 받은 CSV(조건별분석 월·일, 기후통계 폭염·열대야·강수일수·장마)를 읽어
알기 쉬운 컬럼 이름으로 정제하고, 읍면동 × 연월 단위 테이블로 만들어 팀 데이터베이스에 올린다.

사용법
  1) 정제 결과만 CSV로 확인 (DB 접속 없음)
       python etl_weather.py --src 원본폴더 --csv output
  2) 팀 DB에 업로드 (.env 의 접속 정보 사용)
       python etl_weather.py --src 원본폴더 --upload --note "처음 업로드"

원본 파일 이름은 상관없다. 파일 안의 '요소', '검색구분' 등을 읽어서 종류를 알아낸다.
"""
import argparse
import csv
import datetime as dt
import getpass
import glob
import math
import os
import sys
from collections import defaultdict

# ───────────────────────── 팀 공통 설정 ─────────────────────────
# 연월 키 형식: 'YYYY-MM' → 2025-08,  'YYYYMM' → 202508  (팀에서 정한 형식으로 바꾸면 됨)
YM_FORMAT = 'YYYY-MM'
START = dt.date(2016, 1, 1)
END = dt.date(2026, 10, 31)

# 기상청 지상관측소(ASOS): 번호 → (이름, 경도, 위도)
STATIONS = {
    184: ('제주시', 126.5296, 33.5141),
    185: ('고산', 126.1628, 33.2938),
    188: ('성산', 126.8802, 33.3868),
    189: ('서귀포', 126.5653, 33.2462),
}
NAME2ID = {'제주': 184, '제주시': 184, '고산': 185, '성산': 188, '서귀포': 189}

# 제주도 43개 읍면동 (행정동 코드, 시, 읍면동, 가장 가까운 관측소)
# 관측소는 읍면동 경계의 중심점에서 직선거리가 가장 가까운 곳으로 정했다.
REGIONS = [
    ('5011025000', '제주시', '한림읍', 185),
    ('5011025300', '제주시', '애월읍', 184),
    ('5011025600', '제주시', '구좌읍', 188),
    ('5011025900', '제주시', '조천읍', 184),
    ('5011031000', '제주시', '한경면', 185),
    ('5011032000', '제주시', '추자면', 184),
    ('5011033000', '제주시', '우도면', 188),
    ('5011051000', '제주시', '일도1동', 184),
    ('5011052000', '제주시', '일도2동', 184),
    ('5011053000', '제주시', '이도1동', 184),
    ('5011054000', '제주시', '이도2동', 184),
    ('5011055000', '제주시', '삼도1동', 184),
    ('5011056000', '제주시', '삼도2동', 184),
    ('5011057000', '제주시', '용담1동', 184),
    ('5011058000', '제주시', '용담2동', 184),
    ('5011059000', '제주시', '건입동', 184),
    ('5011060000', '제주시', '화북동', 184),
    ('5011061000', '제주시', '삼양동', 184),
    ('5011062000', '제주시', '봉개동', 184),
    ('5011063000', '제주시', '아라동', 184),
    ('5011064000', '제주시', '오라동', 184),
    ('5011065000', '제주시', '연동', 184),
    ('5011066000', '제주시', '노형동', 184),
    ('5011067000', '제주시', '외도동', 184),
    ('5011068000', '제주시', '이호동', 184),
    ('5011069000', '제주시', '도두동', 184),
    ('5013025000', '서귀포시', '대정읍', 185),
    ('5013025300', '서귀포시', '남원읍', 189),
    ('5013025900', '서귀포시', '성산읍', 188),
    ('5013031000', '서귀포시', '안덕면', 185),
    ('5013032000', '서귀포시', '표선면', 188),
    ('5013051000', '서귀포시', '송산동', 189),
    ('5013052000', '서귀포시', '정방동', 189),
    ('5013053000', '서귀포시', '중앙동', 189),
    ('5013054000', '서귀포시', '천지동', 189),
    ('5013055000', '서귀포시', '효돈동', 189),
    ('5013056000', '서귀포시', '영천동', 189),
    ('5013057000', '서귀포시', '동홍동', 189),
    ('5013058000', '서귀포시', '서홍동', 189),
    ('5013059000', '서귀포시', '대륜동', 189),
    ('5013060000', '서귀포시', '대천동', 189),
    ('5013061000', '서귀포시', '중문동', 189),
    ('5013062000', '서귀포시', '예래동', 189),
]

# ───────────────────────── 컬럼 정의 (이름: 타입, 설명) ─────────────────────────
COL = {
    # 키
    'year_month': ('text', f'연월, 팀 공통 키 (형식 {YM_FORMAT})'),
    'year': ('smallint', '연도'),
    'month': ('smallint', '월'),
    'obs_date': ('date', '관측일'),
    'adm_cd': ('varchar(10)', '행정동 코드 (행정안전부 10자리)'),
    'sigungu': ('text', '시 (제주시 / 서귀포시)'),
    'region_name': ('text', '읍면동 이름, 팀 공통 키'),
    'region_type': ('text', '읍면 / 동'),
    'station_id': ('integer', '기상청 관측소 번호 (184 제주시, 185 고산, 188 성산, 189 서귀포)'),
    'station_name': ('text', '관측소 이름'),
    'lon': ('double precision', '경도'),
    'lat': ('double precision', '위도'),
    # 기온
    'avg_temp_c': ('numeric(5,1)', '평균기온 (℃)'),
    'avg_max_temp_c': ('numeric(5,1)', '평균 최고기온 (℃)'),
    'avg_min_temp_c': ('numeric(5,1)', '평균 최저기온 (℃)'),
    'max_temp_c': ('numeric(5,1)', '최고기온 (℃)'),
    'max_temp_date': ('date', '최고기온이 나타난 날'),
    'min_temp_c': ('numeric(5,1)', '최저기온 (℃)'),
    'min_temp_date': ('date', '최저기온이 나타난 날'),
    # 강수
    'rain_mm': ('numeric(6,1)', '강수량 (mm)'),
    'max_daily_rain_mm': ('numeric(6,1)', '일 최다 강수량 (mm)'),
    'max_daily_rain_date': ('date', '일 최다 강수량이 나타난 날'),
    'max_hourly_rain_mm': ('numeric(6,1)', '1시간 최다 강수량 (mm)'),
    # 바람·습도·일조
    'avg_wind_ms': ('numeric(5,1)', '평균 풍속 (m/s). 일 평균 0.0은 관측 오류로 보고 빈칸 처리'),
    'max_wind_ms': ('numeric(5,1)', '최대 풍속 (m/s)'),
    'max_gust_ms': ('numeric(5,1)', '최대 순간풍속 (m/s)'),
    'avg_humidity_pct': ('numeric(5,1)', '평균 상대습도 (%)'),
    'min_humidity_pct': ('numeric(5,1)', '최저 상대습도 (%). 5% 미만은 센서 오류로 보고 빈칸 처리'),
    'sunshine_hr': ('numeric(6,1)', '일조시간 합계 (시간)'),
    'sunshine_pct': ('numeric(5,1)', '일조율 (%)'),
    'solar_mj_m2': ('numeric(7,2)', '일사량 합계 (MJ/m²). 성산·서귀포는 대부분 관측값 없음, 분석에 쓰지 말 것'),
    # 일수 (기상청 기후통계)
    'rain_days': ('smallint', '강수일수: 일 강수량 0.1mm 이상인 날 수 (기상청 기후통계)'),
    'heatwave_days': ('smallint', '폭염일수: 일 최고기온 33℃ 이상인 날 수 (기상청 기후통계)'),
    'tropical_night_days': ('smallint', '열대야일수: 밤(18:01~09:00) 최저기온 25℃ 이상인 날 수 (기상청 기후통계)'),
    # 보건 지표 (기상청 기후변화 상황지도 산식, 일 자료로 계산)
    'heat_index_c': ('numeric(5,2)', '열지수 (℃): 기온·습도로 본 더위 스트레스, 최고기온 기준'),
    'discomfort_index': ('numeric(5,2)', '불쾌지수: 68 미만 낮음, 68~75 보통, 75~80 높음, 80 이상 매우 높음. 최고기온 기준'),
    'apparent_temp_c': ('numeric(5,2)', '체감온도 (℃): 기온·습도·바람 반영, 최저기온 기준'),
    'summer_apparent_temp_c': ('numeric(5,2)', '여름철 체감온도 (℃): 5~9월에 의미, 최고기온 기준'),
    'winter_apparent_temp_c': ('numeric(5,2)', '겨울철 체감온도 (℃): 10~4월에 의미, 최저기온·풍속 기준'),
    'humidex': ('numeric(5,2)', '열체감지수(Humidex): 고온다습할 때의 더위, 최저기온 기준'),
    'net_c': ('numeric(5,2)', '감각온도(NET, ℃): 풍속까지 반영한 사계절 체감'),
    'hhsi_c': ('numeric(5,2)', '열사병발생위험지수 (℃): 습구온도, 최고기온 기준'),
    'wbgt_c': ('numeric(5,2)', '온열지수 WBGT (℃): 야외활동 열 스트레스, 최고기온 기준'),
    'heatwave_excess_c': ('numeric(5,2)', '폭염 초과분 (℃): max(0, 일 최고기온 - 33)'),
    'heatwave_max_intensity_c': ('numeric(5,2)', '최대폭염강도 (℃): 그 달 폭염 초과분의 최댓값'),
    'heatwave_accum_intensity_c': ('numeric(6,2)', '누적폭염강도 (℃): 그 달 폭염 초과분의 합계'),
    # 장마
    'start_date': ('date', '장마 시작일'),
    'end_date': ('date', '장마 종료일'),
    'monsoon_days': ('smallint', '장마 기간 일수'),
    'monsoon_rain_days': ('smallint', '장마 기간 중 강수일수'),
    'monsoon_rain_mm': ('numeric(6,1)', '장마 기간 강수량 합계 (mm)'),
}

HEALTH_DAILY = ['heat_index_c', 'discomfort_index', 'apparent_temp_c', 'summer_apparent_temp_c',
                'winter_apparent_temp_c', 'humidex', 'net_c', 'hhsi_c', 'wbgt_c']
MONTHLY_VALUES = [
    'avg_temp_c', 'avg_max_temp_c', 'avg_min_temp_c', 'max_temp_c', 'max_temp_date', 'min_temp_c', 'min_temp_date',
    'rain_mm', 'max_daily_rain_mm', 'max_daily_rain_date', 'max_hourly_rain_mm',
    'avg_wind_ms', 'max_wind_ms', 'max_gust_ms', 'avg_humidity_pct', 'min_humidity_pct',
    'sunshine_hr', 'sunshine_pct', 'solar_mj_m2',
    'rain_days', 'heatwave_days', 'tropical_night_days',
    *HEALTH_DAILY, 'heatwave_max_intensity_c', 'heatwave_accum_intensity_c',
]
DAILY_VALUES = [
    'avg_temp_c', 'max_temp_c', 'min_temp_c', 'rain_mm', 'max_hourly_rain_mm', 'avg_wind_ms', 'max_gust_ms',
    'avg_humidity_pct', 'min_humidity_pct', 'sunshine_hr', 'sunshine_pct', 'solar_mj_m2',
    *HEALTH_DAILY, 'heatwave_excess_c',
]

# 테이블: 이름 → (설명, 컬럼 목록, 기본키)
TABLES = {
    'weather_station': (
        '기상청 제주 지상관측소(ASOS) 4곳',
        ['station_id', 'station_name', 'lon', 'lat'], ['station_id']),
    'region_weather_station': (
        '제주 43개 읍면동과 가장 가까운 기상 관측소 연결표',
        ['adm_cd', 'sigungu', 'region_name', 'region_type', 'station_id'], ['adm_cd']),
    'weather_region_monthly': (
        '읍면동 × 연월 날씨 (가장 가까운 관측소 값). 다른 팀 데이터와 연월 + 지역으로 연결하는 테이블',
        ['year_month', 'year', 'month', 'adm_cd', 'sigungu', 'region_name', 'station_id', 'station_name', *MONTHLY_VALUES],
        ['year_month', 'adm_cd']),
    'weather_station_monthly': (
        '관측소 × 연월 날씨 (기상청 조건별분석 월자료 + 기후통계 일수 + 보건 지표)',
        ['station_id', 'station_name', 'year_month', 'year', 'month', *MONTHLY_VALUES],
        ['station_id', 'year_month']),
    'weather_station_daily': (
        '관측소 × 날짜 날씨 (기상청 조건별분석 일자료 + 보건 지표)',
        ['station_id', 'station_name', 'obs_date', 'year_month', *DAILY_VALUES],
        ['station_id', 'obs_date']),
    'weather_monsoon': (
        '관측소별 연도별 장마 기간 (기상청 기후통계)',
        ['station_id', 'station_name', 'year', 'start_date', 'end_date', 'monsoon_days', 'monsoon_rain_days', 'monsoon_rain_mm'],
        ['station_id', 'year']),
}

# 기상청 CSV 머리글 → 정제한 컬럼 이름
MONTHLY_MAP = {
    '기온': {'평균기온(℃)': 'avg_temp_c', '평균최고기온(℃)': 'avg_max_temp_c', '최고기온(℃)': 'max_temp_c',
           '최고기온일자': 'max_temp_date', '평균최저기온(℃)': 'avg_min_temp_c', '최저기온(℃)': 'min_temp_c',
           '최저기온일자': 'min_temp_date'},
    '강수량': {'강수량(mm)': 'rain_mm', '일최다강수량(mm)': 'max_daily_rain_mm',
            '일최다강수량일자': 'max_daily_rain_date', '1시간최다강수량(mm)': 'max_hourly_rain_mm'},
    '바람': {'평균풍속(m/s)': 'avg_wind_ms', '최대풍속(m/s)': 'max_wind_ms', '최대순간풍속(m/s)': 'max_gust_ms'},
    '습도': {'평균습도(%rh)': 'avg_humidity_pct', '최저습도(%rh)': 'min_humidity_pct'},
    '일조일사': {'일조합(hr)': 'sunshine_hr', '일조율(%)': 'sunshine_pct', '일사합(MJ/m2)': 'solar_mj_m2'},
}
DAILY_MAP = {
    '기온': {'평균기온(℃)': 'avg_temp_c', '최고기온(℃)': 'max_temp_c', '최저기온(℃)': 'min_temp_c'},
    '강수량': {'강수량(mm)': 'rain_mm', '1시간최다강수량(mm)': 'max_hourly_rain_mm'},
    '바람': {'평균풍속(m/s)': 'avg_wind_ms', '최대순간풍속(m/s)': 'max_gust_ms'},
    '습도': {'평균습도(%rh)': 'avg_humidity_pct', '최저습도(%rh)': 'min_humidity_pct'},
    '일조일사': {'일조합(hr)': 'sunshine_hr', '일조율(%)': 'sunshine_pct', '일사합(MJ/m2)': 'solar_mj_m2'},
}
DAY_LISTS = {'폭염일수': 'heatwave_days', '열대야일수': 'tropical_night_days', '강수일수': 'rain_days'}


# ───────────────────────── 원본 읽기 ─────────────────────────
def read_lines(path):
    for enc in ('cp949', 'utf-8-sig'):
        try:
            with open(path, encoding=enc) as f:
                return f.read().splitlines()
        except UnicodeDecodeError:
            continue
    raise ValueError(f'인코딩을 알 수 없는 파일: {path}')


def cells(line):
    return [c.strip() for c in next(csv.reader([line]))] if line.strip() else []


def num(v):
    try:
        return float(v) if v not in (None, '') else None
    except ValueError:
        return None


def to_date(v):
    try:
        return dt.date.fromisoformat(v)
    except (TypeError, ValueError):
        return None


def ym(d):
    return f'{d.year:04d}-{d.month:02d}' if YM_FORMAT == 'YYYY-MM' else f'{d.year:04d}{d.month:02d}'


def meta(lines, key):
    """',요소 : 기온' 같은 검색조건 줄에서 값 꺼내기"""
    for l in lines[:20]:
        s = l.strip().lstrip(',')
        if s.startswith(key) and ':' in s:
            return s.split(':', 1)[1].strip()
    return None


def classify(lines):
    head = [l.strip() for l in lines[:12]]
    if any('조건별분석' in l for l in head):
        return ('kma', meta(lines, '요소'), meta(lines, '검색구분'))
    if any('장마일수' in l for l in head):
        return ('monsoon',)
    for title in DAY_LISTS:
        if title in head:
            return ('days', title)
    return None


def kma_rows(lines):
    i = next(i for i, l in enumerate(lines) if '지점번호' in l)
    hdr = cells(lines[i])
    for l in lines[i + 1:]:
        r = cells(l)
        if r and r[0].isdigit() and int(r[0]) in STATIONS:
            yield int(r[0]), dict(zip(hdr, r))


def day_list(lines):
    """기후통계 파일 아래쪽의 '년도,날짜,지점' 목록 → {(관측소, 날짜)}"""
    on, out = False, set()
    for l in lines:
        r = cells(l)
        if len(r) == 3 and r[0] in ('연도', '년도') and r[1] == '날짜':
            on = True
            continue
        if on and len(r) == 3 and r[0].isdigit() and len(r[1]) == 4 and r[2] in NAME2ID:
            try:
                out.add((NAME2ID[r[2]], dt.date(int(r[0]), int(r[1][:2]), int(r[1][2:]))))
            except ValueError:
                pass
    return out


# ───────────────────────── 보건 지표 (기상청 기후변화 상황지도 산식) ─────────────────────────
def sat_e(t, rh):
    return rh * 6.1078 * math.exp(17.269 * t / (t + 237.3)) / 100


def stull_tw(t, rh):
    return (t * math.atan(0.151977 * math.sqrt(rh + 8.313659)) + math.atan(t + rh) - math.atan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * math.atan(0.023101 * rh) - 4.686035)


def heat_index(tc, rh):
    t = tc * 9 / 5 + 32
    if t < 80:
        hi = 0.5 * (t + 61 + (t - 68) * 1.2 + rh * 0.094)
    else:
        hi = (-42.379 + 2.04901523 * t + 10.14333127 * rh - .22475541 * t * rh - .00683783 * t * t
              - .05481717 * rh * rh + .00122874 * t * t * rh + .00085282 * t * rh * rh - .00000199 * t * t * rh * rh)
        if rh < 13 and t <= 112:
            hi -= ((13 - rh) / 4) * math.sqrt((17 - abs(t - 95)) / 17)
        if rh > 85 and t <= 87:
            hi += ((rh - 85) / 10) * ((87 - t) / 5)
    return (hi - 32) * 5 / 9


def health(d, month):
    """일 자료 하나로 보건 지표 계산. 값이 빠져 있으면 None"""
    t, tx, tn, rh, v = (d.get(k) for k in ('avg_temp_c', 'max_temp_c', 'min_temp_c', 'avg_humidity_pct', 'avg_wind_ms'))
    o = dict.fromkeys(HEALTH_DAILY)
    o['heatwave_excess_c'] = None if tx is None else max(0.0, tx - 33)
    if None in (t, tx, tn, rh):
        return o
    tw = stull_tw(tx, rh)
    o['heat_index_c'] = heat_index(tx, rh)
    o['discomfort_index'] = 1.8 * tx - 0.55 * (1 - rh / 100) * (1.8 * tx - 26) + 32
    o['summer_apparent_temp_c'] = -0.2442 + 0.55399 * tw + 0.45535 * tx - 0.0022 * tw * tw + 0.00278 * tw * tx + 3
    o['humidex'] = tn + 0.555 * (sat_e(tn, rh) - 10)
    o['hhsi_c'] = tw
    o['wbgt_c'] = 0.567 * tx + 0.393 * (rh / 100 * 6.105 * math.exp(17.27 * tx / (237.7 + tx))) + 3.94
    if v is not None:
        o['apparent_temp_c'] = tn + 0.33 * sat_e(tn, rh) - 0.7 * v - 4
        vv = (v * 3.6) ** 0.16
        o['winter_apparent_temp_c'] = 13.12 + 0.6215 * tn - 11.37 * vv + 0.3965 * vv * tn
        tt = tx if 6 <= month <= 9 else tn if (month >= 11 or month <= 2) else t
        o['net_c'] = 37 - (37 - tt) / (0.68 - 0.0014 * rh + 1 / (1.76 + 1.4 * v ** 0.75)) - 0.29 * tt * (1 - 0.01 * rh)
    return o


# ───────────────────────── 이상값 규칙 ─────────────────────────
# (컬럼, 조건, 이유) — 조건에 걸린 값은 빈칸(NULL)으로 바꾼다. 추정해서 채우지 않는다.
OUTLIER_RULES = [
    ('min_humidity_pct', lambda v, r: v < 5, '최저습도 5% 미만: 제주에서 비현실적, 센서 오류로 판단'),
    ('avg_wind_ms', lambda v, r: v == 0, '일 평균풍속 0.0: 같은 날 순간풍속은 있어 관측 오류로 판단'),
]


def clean(daily, monthly):
    """이상값을 빈칸으로 바꾸고, 바꾼 내역을 돌려준다"""
    out = []
    for col, bad, why in OUTLIER_RULES:
        for label, table in (('일', daily), ('월', monthly)):
            if col == 'avg_wind_ms' and label == '월':
                continue   # 월평균 풍속 0은 나오지 않음
            hits = [(sid, k) for (sid, k), r in table.items() if r.get(col) is not None and bad(r[col], r)]
            for key in hits:
                table[key][col] = None
            if hits:
                where = ', '.join(f'{STATIONS[s][0]} {k}' for s, k in sorted(hits)[:6])
                out.append(f'이상값→빈칸 {col}({label}) {len(hits)}건: {where}{" …" if len(hits) > 6 else ""}  ({why})')
    return out


# ───────────────────────── 정제 ─────────────────────────
def build(src):
    files = sorted(glob.glob(os.path.join(src, '*.csv')))
    if not files:
        sys.exit(f'CSV 파일이 없습니다: {src}')
    monthly = defaultdict(dict)   # (sid, 'YYYY-MM') → {col: val}
    daily = defaultdict(dict)     # (sid, date) → {col: val}
    counts = {}                   # col → {(sid, date)}
    monsoon = []
    used = []
    for path in files:
        lines = read_lines(path)
        kind = classify(lines)
        name = os.path.basename(path)
        if not kind:
            print(f'  건너뜀 (알 수 없는 형식): {name}')
            continue
        if kind[0] == 'kma':
            _, elem, unit = kind
            cmap = (MONTHLY_MAP if unit == '월' else DAILY_MAP).get(elem)
            if not cmap:
                print(f'  건너뜀 (요소 {elem}, 검색구분 {unit}): {name}')
                continue
            n = 0
            for sid, row in kma_rows(lines):
                when = row.get('일시', '')
                if unit == '월':
                    d = to_date(when + '-01')
                    target = monthly[(sid, when)] if d and START <= d <= END else None
                else:
                    d = to_date(when)
                    target = daily[(sid, d)] if d and START <= d <= END else None
                if target is None:
                    continue
                for src_col, col in cmap.items():
                    raw = row.get(src_col, '')
                    if col.endswith('_date'):
                        target[col] = to_date(raw)
                    elif col == 'rain_mm' and unit == '일' and raw == '':
                        target[col] = 0.0   # 일자료 강수량 빈칸 = 비가 오지 않음
                    else:
                        target[col] = num(raw)
                n += 1
            used.append(f'{elem}({unit}) {n}행 ← {name}')
        elif kind[0] == 'days':
            col = DAY_LISTS[kind[1]]
            counts[col] = {x for x in day_list(lines) if START <= x[1] <= END}
            used.append(f'{kind[1]} {len(counts[col])}일 ← {name}')
        else:
            for l in lines:
                r = cells(l)
                if len(r) == 7 and r[0].isdigit() and int(r[0]) in STATIONS:
                    s = to_date(r[2])
                    monsoon.append(dict(station_id=int(r[0]), station_name=STATIONS[int(r[0])][0], year=s.year,
                                        start_date=s, end_date=to_date(r[3]), monsoon_days=int(r[4]),
                                        monsoon_rain_days=int(r[5]), monsoon_rain_mm=num(r[6])))
            used.append(f'장마 {len(monsoon)}행 ← {name}')

    # 이상값 → 결측 처리 (보건 지표 계산 전에)
    for msg in clean(daily, monthly):
        used.append(msg)

    # 일 자료 → 보건 지표
    for (sid, d), r in daily.items():
        r.update(health(r, d.month))
    # 월별: 일수 세기 + 보건 지표 월평균
    by_month = defaultdict(list)
    for (sid, d), r in daily.items():
        by_month[(sid, ym(d))].append(r)
    months, d = [], START
    while d <= END:
        months.append(d)
        d = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)

    station_monthly = []
    for sid, (sname, _, _) in STATIONS.items():
        for m in months:
            key = f'{m.year:04d}-{m.month:02d}'
            r = dict.fromkeys(MONTHLY_VALUES)
            r.update(monthly.get((sid, key), {}))
            for col, days in counts.items():
                r[col] = sum(1 for s, x in days if s == sid and x.year == m.year and x.month == m.month)
            rs = by_month.get((sid, ym(m)), [])
            # 월 최저습도를 이상값으로 비웠으면, 정상인 일 자료의 최솟값으로 다시 채움
            if r.get('min_humidity_pct') is None:
                v = [x['min_humidity_pct'] for x in rs if x.get('min_humidity_pct') is not None]
                r['min_humidity_pct'] = min(v) if v else None
            for k in HEALTH_DAILY:
                v = [x[k] for x in rs if x.get(k) is not None]
                r[k] = sum(v) / len(v) if v else None
            ex = [x['heatwave_excess_c'] for x in rs if x.get('heatwave_excess_c') is not None]
            r['heatwave_max_intensity_c'] = max(ex) if ex else None
            r['heatwave_accum_intensity_c'] = sum(ex) if ex else None
            r.update(station_id=sid, station_name=sname, year_month=ym(m), year=m.year, month=m.month)
            station_monthly.append(r)

    region_monthly = []
    sm = {(r['station_id'], r['year_month']): r for r in station_monthly}
    for m in months:
        for cd, city, emd, sid in REGIONS:
            r = dict(sm[(sid, ym(m))])
            r.update(adm_cd=cd, sigungu=city, region_name=emd)
            region_monthly.append(r)

    station_daily = []
    for (sid, d), r in sorted(daily.items()):
        station_daily.append(dict(r, station_id=sid, station_name=STATIONS[sid][0], obs_date=d, year_month=ym(d)))

    data = {
        'weather_station': [dict(station_id=k, station_name=v[0], lon=v[1], lat=v[2]) for k, v in STATIONS.items()],
        'region_weather_station': [dict(adm_cd=cd, sigungu=c, region_name=n, region_type='동' if n.endswith('동') else '읍면',
                                        station_id=s) for cd, c, n, s in REGIONS],
        'weather_region_monthly': region_monthly,
        'weather_station_monthly': station_monthly,
        'weather_station_daily': station_daily,
        'weather_monsoon': monsoon,
    }
    # 원본이 없는 테이블은 올리지 않음
    if not daily:
        data.pop('weather_station_daily')
    if not monsoon:
        data.pop('weather_monsoon')
    return data, used


def cell(col, v):
    """DB / CSV 에 넣을 값으로 반올림"""
    if v is None or not isinstance(v, float):
        return v
    t = COL[col][0]
    if t.startswith('numeric'):
        return round(v, int(t.split(',')[1].rstrip(')')))
    if t == 'smallint':
        return int(round(v))
    return v


def rows_of(table, recs):
    cols = TABLES[table][1]
    return cols, [[cell(c, r.get(c)) for c in cols] for r in recs]


# ───────────────────────── 출력 ─────────────────────────
def write_csv(data, out):
    os.makedirs(out, exist_ok=True)
    for t, recs in data.items():
        cols, rows = rows_of(t, recs)
        with open(os.path.join(out, t + '.csv'), 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
        print(f'  {t}.csv  {len(rows):,}행')


def load_env():
    """스크립트 폴더의 .env 를 읽어 환경변수로 설정 (이미 있는 값은 유지)"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if not os.path.exists(path):
        return
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def upload(data, schema, note, by):
    try:
        import psycopg
        from psycopg import sql
    except ImportError:
        sys.exit('psycopg 가 없습니다:  pip install -r requirements.txt')
    load_env()
    if not (os.environ.get('DATABASE_URL') or os.environ.get('PGHOST')):
        sys.exit('DB 접속 정보가 없습니다. .env.example 을 .env 로 복사해 채워 주세요.')
    q = lambda t: sql.Identifier(schema, t)
    with psycopg.connect(os.environ.get('DATABASE_URL', '')) as conn, conn.cursor() as cur:
        cur.execute(sql.SQL('CREATE TABLE IF NOT EXISTS {} ('
                            'id serial PRIMARY KEY, updated_at timestamptz NOT NULL DEFAULT now(), '
                            'table_name text NOT NULL, row_count integer, updated_by text, note text)')
                    .format(q('data_update_log')))
        cur.execute(sql.SQL('COMMENT ON TABLE {} IS {}').format(
            q('data_update_log'), sql.Literal('데이터 업로드·수정 이력 (누가, 언제, 어떤 테이블을, 왜)')))
        for t, recs in data.items():
            desc, cols, pk = TABLES[t]
            cols, rows = rows_of(t, recs)
            # 처음이면 테이블을 만들고, 있으면 그대로 둔다 (DROP 하지 않으므로 외래키·뷰가 남음).
            cur.execute(sql.SQL('CREATE TABLE IF NOT EXISTS {} ({}, PRIMARY KEY ({}))').format(
                q(t),
                sql.SQL(', ').join(sql.SQL('{} {}').format(sql.Identifier(c), sql.SQL(COL[c][0])) for c in cols),
                sql.SQL(', ').join(map(sql.Identifier, pk))))
            # 임시표 → UPSERT: 기본키가 같으면 값이 바뀐 행만 수정, 새 키는 추가 (팀 공통 방식, etl/upsert.py 와 같음)
            stage = sql.Identifier('_stage_' + t)
            cl = sql.SQL(', ').join(map(sql.Identifier, cols))
            rest = [c for c in cols if c not in pk]
            cur.execute(sql.SQL('CREATE TEMP TABLE {} (LIKE {} INCLUDING DEFAULTS) ON COMMIT DROP').format(stage, q(t)))
            with cur.copy(sql.SQL('COPY {} ({}) FROM STDIN').format(stage, cl)) as cp:
                for r in rows:
                    cp.write_row(r)
            cur.execute(sql.SQL(
                'INSERT INTO {t} ({c}) SELECT {c} FROM {s} ON CONFLICT ({pk}) DO UPDATE SET {set} '
                'WHERE ROW({old}) IS DISTINCT FROM ROW({new}) RETURNING (xmax = 0)').format(
                t=q(t), c=cl, s=stage, pk=sql.SQL(', ').join(map(sql.Identifier, pk)),
                set=sql.SQL(', ').join(sql.SQL('{0} = EXCLUDED.{0}').format(sql.Identifier(c)) for c in rest),
                old=sql.SQL(', ').join(sql.SQL('{}.{}').format(q(t), sql.Identifier(c)) for c in rest),
                new=sql.SQL(', ').join(sql.SQL('EXCLUDED.{}').format(sql.Identifier(c)) for c in rest)))
            res = [x[0] for x in cur.fetchall()]
            ins, upd = sum(res), len(res) - sum(res)
            cur.execute(sql.SQL('DROP TABLE {}').format(stage))
            cur.execute(sql.SQL('COMMENT ON TABLE {} IS {}').format(q(t), sql.Literal(desc)))
            for c in cols:
                cur.execute(sql.SQL('COMMENT ON COLUMN {}.{} IS {}').format(
                    q(t), sql.Identifier(c), sql.Literal(COL[c][1])))
            cur.execute(sql.SQL('INSERT INTO {} (table_name, row_count, updated_by, note) VALUES (%s, %s, %s, %s)')
                        .format(q('data_update_log')),
                        (t, len(rows), by, f'{note} [재실행 방식: 임시표→UPSERT, 추가 {ins:,} · 수정 {upd:,} · 그대로 {len(rows) - ins - upd:,}]'))
            print(f'  {schema}.{t}  원본 {len(rows):,}행 → 추가 {ins:,} · 수정 {upd:,} · 그대로 {len(rows) - ins - upd:,}')
    print('완료: 업로드 이력은 data_update_log 테이블에 남았습니다.')


def main():
    ap = argparse.ArgumentParser(description='제주 날씨 데이터 정제 → 팀 PostgreSQL 업로드')
    ap.add_argument('--src', required=True, help='기상청 원본 CSV가 있는 폴더')
    ap.add_argument('--csv', metavar='폴더', help='정제 결과를 CSV로 저장 (확인용, GitHub에 올리지 말 것)')
    ap.add_argument('--upload', action='store_true', help='팀 DB에 업로드')
    ap.add_argument('--schema', default='public', help='올릴 스키마 (기본 public)')
    ap.add_argument('--note', default='', help='업로드 이력에 남길 메모')
    ap.add_argument('--by', default=getpass.getuser(), help='업로드한 사람 (기본: 컴퓨터 로그인 이름)')
    a = ap.parse_args()
    if not (a.csv or a.upload):
        ap.error('--csv 또는 --upload 중 하나는 있어야 합니다')

    print('원본 읽는 중...')
    data, used = build(a.src)
    for u in used:
        print('  ' + u)
    if a.csv:
        print('CSV 저장:')
        write_csv(data, a.csv)
    if a.upload:
        print('DB 업로드:')
        upload(data, a.schema, a.note, a.by)


if __name__ == '__main__':
    main()
