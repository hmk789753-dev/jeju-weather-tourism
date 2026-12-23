"""매달 자동 갱신: 입도객(제주데이터허브 API) · 날씨(기상청 ASOS API) → 팀 DB  (2026-12-22 홍미경)

CSV 를 내려받지 않고 API 로 '지난달까지' 새 달을 채웁니다. 이미 DB 에 있는 달은 건드리지 않습니다(새 달만 추가).

  입도객  visitor_island_monthly    ← 제주데이터허브 방문목적별(내국인 = 개별여행+패키지+부분패키지) · 국가별(외국인 = 국가 합)
          2023-01 ~ 2026-08 을 DB 와 비교해 내국인·외국인 모두 같음 (API 는 DB 보다 2개월쯤 늦게 올라옴)
  날씨    weather_station_daily · weather_station_monthly · weather_region_monthly  ← 기상청 ASOS 일자료
          계산(보건 지표 · 이상값 · 읍면동 연결)은 weather/etl_weather.py(최글라라) 함수를 그대로 가져다 씀 — 그 파일은 고치지 않음
          끝난 달만 넣음 (이번 달은 다 끝나야 들어감)
  국가별  ijto_foreign_visitor_country_monthly ← 위 국가별 API 그대로 (2026-12-23 추가, 기관 브리핑 ④ 외국인)
          2026-06 ~ 08 을 DB 와 비교해 12줄 모두 같음 (이름만 다름: 싱가포르→싱가폴, 아시아-기타·서구-기타→대륙별 '기타')
  dim_month                         ← 새 달이 없으면 추가 (다른 표의 외래키)

키: 루트 .env 의 DATA_GO_KR_KEY (공공데이터포털, 기상청) · JEJU_DATAHUB_KEY (제주데이터허브). 키 값은 출력하지 않음.

실행 (레포 루트에서, backend/.venv 의 python):
  python etl/update_monthly.py                      # 확인만: 새로 넣을 달과 값 (DB 안 바꿈)
  python etl/update_monthly.py --check 2026-08 2026-10   # 이미 있는 달을 API 로 다시 계산해 DB 와 열마다 비교
  python etl/update_monthly.py --upload --by hong --note "2026-11 자동 갱신"
매달 자동 실행은 Windows 작업 스케줄러에 위 --upload 명령을 매달 1회(예: 5일) 등록.
"""
import argparse
import calendar
import datetime as dt
import os
import statistics as stx
import sys
from collections import defaultdict
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT / 'etl'))
sys.path.insert(0, str(ROOT / 'weather'))
from app.db import connect  # noqa: E402  (루트 .env 를 읽음)
from upsert import log, upsert  # noqa: E402
import etl_weather as W  # noqa: E402

ASOS_URL = 'https://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList'
DATAHUB_URL = 'https://open.jejudatahub.net/api/proxy/{api}/{key}'
DATAHUB = {'purpose': 'DtaDa0555D801Da508DbDtt5t1bat1ta', 'country': 'tbata552bat15Daa585t52D5a5t818t2'}
FORMS = ('개별여행', '패키지', '부분패키지')   # 방문목적별 API 안의 '방문 형태' 3개 합 = 내국인
# 국가별 API 이름 → DB 의 (대륙, 나라). 표에 없는 새 이름이 오면 멈춤 (나라 합 = 외국인 합계가 틀어지지 않게)
COUNTRY = {**{c: ('아시아', c) for c in ('중국', '일본', '대만', '홍콩', '태국', '베트남', '말레이시아', '인도네시아')},
           '싱가포르': ('아시아', '싱가폴'), '아시아-기타': ('아시아', '기타'), '미국': ('서구등', '미국'), '서구-기타': ('서구등', '기타')}
SEASON = {12: '겨울', 1: '겨울', 2: '겨울', 3: '봄', 4: '봄', 5: '봄', 6: '여름', 7: '여름', 8: '여름', 9: '가을', 10: '가을', 11: '가을'}


def key(name: str) -> str:
    v = os.getenv(name, '').strip()
    if not v:
        sys.exit(f'.env 에 {name} 가 없습니다.')
    return v


def next_ym(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:])
    return f'{y + (m == 12)}-{m % 12 + 1:02d}'


def months_between(a: str, b: str) -> list[str]:
    out = []
    while a <= b:
        out.append(a)
        a = next_ym(a)
    return out


def last_full_month(today: dt.date) -> str:
    d = today.replace(day=1) - dt.timedelta(days=1)
    return f'{d.year}-{d.month:02d}'


# ───────── API 호출 (오류에 키가 나오지 않게) ─────────
def get_json(name: str, url: str, timeout: int, params: dict) -> dict:
    """API 를 불러 JSON 을 돌려줌. 실패하면 상태 코드 · 오류 종류만 출력하고 멈춤.

    httpx 오류 메시지 · traceback 에는 요청 주소 전체가 들어가는데, 제주데이터허브 키는 주소 경로에,
    기상청 키는 serviceKey 에 있어서 작업 스케줄러 로그에 키가 남음 → 주소는 절대 출력하지 않음 (12-23 리뷰 반영).
    """
    try:
        r = httpx.get(url, timeout=timeout, params=params)
    except httpx.RequestError as e:   # 연결 실패 · 시간 초과
        sys.exit(f'{name} API 연결 실패: {type(e).__name__}')
    if r.is_error:
        sys.exit(f'{name} API 오류: HTTP {r.status_code}')
    try:
        return r.json()
    except ValueError:   # 키 오류 등은 JSON 이 아니라 XML 로 옴
        sys.exit(f'{name} API 응답이 JSON 이 아님 (인증키 · 활용신청 확인)')


# ───────── 입도객 (제주데이터허브) ─────────
def datahub_rows(api: str, a: str, b: str) -> list[dict]:
    out, n, k = [], 1, key('JEJU_DATAHUB_KEY')
    while True:
        d = get_json('제주데이터허브', DATAHUB_URL.format(api=DATAHUB[api], key=k), 60,
                     {'startDate': a.replace('-', ''), 'endDate': b.replace('-', ''), 'number': n, 'limit': 100})
        out += d.get('data', [])
        if not d.get('hasMore') or n > 100:
            return out
        n += 1


def country_rows(months: list[str]) -> list[dict]:
    """months 의 국가별 외국인 행 (ijto_foreign_visitor_country_monthly 모양). API 에 아직 없는 달은 빠짐."""
    if not months:
        return []
    out = []
    for r in datahub_rows('country', months[0], months[-1]):
        ym = f"{r['dtYearMonth'][:4]}-{r['dtYearMonth'][4:]}"
        if ym not in months:
            continue
        if r['nationality'] not in COUNTRY:
            sys.exit(f"국가별 API 에 처음 보는 이름 '{r['nationality']}' → update_monthly.py 의 COUNTRY 에 대륙·이름을 추가하세요.")
        group, name = COUNTRY[r['nationality']]
        out.append({'year_month': ym, 'region_group': group, 'country': name, 'visitors': int(r['visitorCnt'])})
    return out


def visitor_rows(months: list[str], prev_total: dict[str, int], countries: list[dict]) -> list[dict]:
    """months 의 입도객 행 (visitor_island_monthly 모양). 외국인 = countries(국가별 행)의 합. API 에 아직 없는 달은 빠짐."""
    if not months:
        return []
    dom, fo = defaultdict(int), defaultdict(int)
    for r in datahub_rows('purpose', months[0], months[-1]):
        if r['visitPurpose'] in FORMS:
            dom[r['dtYearMonth']] += int(r['visitorCnt'])
    for r in countries:
        fo[r['year_month'].replace('-', '')] += r['visitors']
    out = []
    for ym in months:
        k = ym.replace('-', '')
        if not dom.get(k) or not fo.get(k):
            continue
        y, m = int(ym[:4]), int(ym[5:])
        days = calendar.monthrange(y, m)[1]
        tot = dom[k] + fo[k]
        ly = prev_total.get(f'{y - 1}-{m:02d}')
        out.append({'year_month': ym, 'year': y, 'month': m, 'season': SEASON[m], 'domestic_visitors': dom[k],
                    'foreign_visitors': fo[k], 'total_visitors': tot, 'days_in_month': days,
                    'daily_avg_visitors': round(tot / days, 1), 'foreign_ratio': round(fo[k] / tot, 4),
                    'yoy_change_rate': round(tot / ly - 1, 4) if ly else None})
        prev_total[ym] = tot
    return out


# ───────── 날씨 (기상청 ASOS 일자료) ─────────
def num(v):
    return W.num(v)


def asos_days(stn: int, ym: str) -> list[dict]:
    y, m = int(ym[:4]), int(ym[5:])
    body = get_json('기상청', ASOS_URL, 30, {
        'serviceKey': key('DATA_GO_KR_KEY'), 'pageNo': 1, 'numOfRows': 40, 'dataType': 'JSON', 'dataCd': 'ASOS',
        'dateCd': 'DAY', 'startDt': f'{y}{m:02d}01', 'endDt': f'{y}{m:02d}{calendar.monthrange(y, m)[1]}', 'stnIds': stn})['response']
    if body['header']['resultCode'] != '00':
        sys.exit(f"기상청 API 오류: {body['header']['resultMsg']}")
    return (body['body']['items'] or {}).get('item', [])


def daily_record(x: dict) -> dict:
    """ASOS 하루 → weather_station_daily 값 (etl_weather 의 DAILY_VALUES 이름)."""
    d = {'avg_temp_c': num(x['avgTa']), 'max_temp_c': num(x['maxTa']), 'min_temp_c': num(x['minTa']),
         'rain_mm': num(x['sumRn']) or 0.0,   # 빈칸 = 비 안 옴 (etl_weather 와 같음)
         'max_hourly_rain_mm': num(x['hr1MaxRn']), 'avg_wind_ms': num(x['avgWs']), 'max_gust_ms': num(x['maxInsWs']),
         'avg_humidity_pct': num(x['avgRhm']), 'min_humidity_pct': num(x['minRhm']),
         'sunshine_hr': num(x['sumSsHr']), 'solar_mj_m2': num(x['sumGsr']),
         '_max_wind': num(x['maxWs']), '_ss_dur': num(x['ssDur'])}
    d['sunshine_pct'] = round(100 * d['sunshine_hr'] / d['_ss_dur'], 1) if d['sunshine_hr'] is not None and d['_ss_dur'] else None
    for col, bad, _ in W.OUTLIER_RULES:   # 이상값 → 빈칸 (etl_weather 규칙 그대로)
        if d.get(col) is not None and bad(d[col], d):
            d[col] = None
    return d


def station_month(rs: list[tuple[dt.date, dict]], month: int) -> dict:
    """하루 자료들 → weather_station_monthly 값 (etl_weather 의 MONTHLY_VALUES 이름)."""
    v = lambda k: [(day, r[k]) for day, r in rs if r.get(k) is not None]
    mean = lambda k: stx.mean(x for _, x in v(k)) if v(k) else None
    tx, tn, rn = v('max_temp_c'), v('min_temp_c'), v('rain_mm')
    # 같은 값인 날이 여럿이면 뒤의 날짜 (기상청 월자료와 같게)
    hi, lo, wet = max(tx, key=lambda t: (t[1], t[0])), min(tn, key=lambda t: (t[1], -t[0].toordinal())), max(rn, key=lambda t: (t[1], t[0]))
    ss, dur = sum(x for _, x in v('sunshine_hr')), sum(x for _, x in v('_ss_dur'))
    o = {'avg_temp_c': mean('avg_temp_c'), 'avg_max_temp_c': mean('max_temp_c'), 'avg_min_temp_c': mean('min_temp_c'),
         'max_temp_c': hi[1], 'max_temp_date': hi[0], 'min_temp_c': lo[1], 'min_temp_date': lo[0],
         'rain_mm': sum(x for _, x in rn), 'max_daily_rain_mm': wet[1] if wet[1] > 0 else None,
         'max_daily_rain_date': wet[0] if wet[1] > 0 else None,
         'max_hourly_rain_mm': max((x for _, x in v('max_hourly_rain_mm')), default=None),
         'avg_wind_ms': mean('avg_wind_ms'), 'max_wind_ms': max((x for _, x in v('_max_wind')), default=None),
         'max_gust_ms': max((x for _, x in v('max_gust_ms')), default=None),
         'avg_humidity_pct': int(mean('avg_humidity_pct') + 0.5) if v('avg_humidity_pct') else None,   # 기상청 월자료는 정수
         'min_humidity_pct': min((x for _, x in v('min_humidity_pct')), default=None),
         'sunshine_hr': ss, 'sunshine_pct': 100 * ss / dur if dur else None, 'solar_mj_m2': sum(x for _, x in v('solar_mj_m2')) if v('solar_mj_m2') else None,   # 성산은 일사 관측 없음
         'rain_days': sum(1 for _, x in rn if x >= 0.1), 'heatwave_days': sum(1 for _, x in tx if x >= 33),
         # 열대야: 기상청 기준은 '18:01~다음날 09:00 최저기온 25℃ 이상' — 일자료로는 그 시간대를 못 나눠 하루 최저기온으로 근사
         #        (2026-08 성산 20일 vs 기상청 22일처럼 여름에 1~2일 적게 나올 수 있음)
         'tropical_night_days': sum(1 for _, x in tn if x >= 25)}
    for k in W.HEALTH_DAILY:
        o[k] = mean(k)
    ex = [x for _, x in v('heatwave_excess_c')]
    o['heatwave_max_intensity_c'] = max(ex) if ex else None
    o['heatwave_accum_intensity_c'] = sum(ex) if ex else None
    return o


def weather_tables(months: list[str]) -> dict[str, list[dict]]:
    """months 의 날씨 3개 표 행 (etl_weather.TABLES 모양)."""
    daily, st_month = [], []
    for ym in months:
        y, m = int(ym[:4]), int(ym[5:])
        for sid, (sname, _, _) in W.STATIONS.items():
            rs = []
            for x in asos_days(sid, ym):
                day = dt.date.fromisoformat(x['tm'])
                r = daily_record(x)
                r.update(W.health(r, m))
                rs.append((day, r))
                daily.append({**r, 'station_id': sid, 'station_name': sname, 'obs_date': day, 'year_month': ym})
            if len(rs) != calendar.monthrange(y, m)[1]:
                sys.exit(f'{sname} {ym}: 기상청 자료가 {len(rs)}일뿐 — 달이 다 끝난 뒤 다시 실행하세요.')
            st_month.append({**station_month(rs, m), 'station_id': sid, 'station_name': sname, 'year_month': ym,
                             'year': y, 'month': m})
    sm = {(r['station_id'], r['year_month']): r for r in st_month}
    region = [{**sm[(sid, ym)], 'adm_cd': cd, 'sigungu': city, 'region_name': emd}
              for ym in months for cd, city, emd, sid in W.REGIONS]
    return {'weather_station_daily': daily, 'weather_station_monthly': st_month, 'weather_region_monthly': region}


def table_rows(table: str, recs: list[dict]) -> tuple[list[str], list[str], list[list]]:
    """etl_weather 와 같은 반올림(W.cell)으로 (컬럼, 기본키, 행)."""
    _, cols, pk = W.TABLES[table]
    return cols, pk, [[W.cell(c, r.get(c)) for c in cols] for r in recs]


# ───────── 실행 ─────────
def compare(conn, months: list[str]) -> int:
    """이미 DB 에 있는 달을 API 로 다시 계산해 열마다 비교. 다른 칸 수를 돌려줌."""
    bad = 0
    wt = weather_tables(months)
    for table, keyf in (('weather_station_monthly', lambda r: (r['station_id'], r['year_month'])),
                        ('weather_station_daily', lambda r: (r['station_id'], r['obs_date']))):
        cols, pk, rows = table_rows(table, wt[table])
        db = {keyf(r): r for r in conn.execute(f'SELECT * FROM {table} WHERE year_month = ANY(%s)', (months,))}
        diff = defaultdict(list)
        for row in rows:
            r = dict(zip(cols, row))
            d = db.get(keyf(r))
            for c in cols:
                a, b = r[c], d[c] if d else None
                same = a == b if not isinstance(a, float) else b is not None and abs(a - float(b)) < 1e-6
                if not same:
                    diff[c].append(f'{r["station_name"]} {r.get("obs_date") or r["year_month"]}: API {a} / DB {b}')
        print(f'[{table}] {len(rows)}행 × {len(cols)}열 비교 → 다른 열 {len(diff)}개')
        for c, xs in diff.items():
            print(f'  {c}: {len(xs)}건  예) {xs[0]}')
            bad += len(xs)
    prev = {r['year_month']: r['total_visitors'] for r in conn.execute('SELECT year_month, total_visitors FROM visitor_island_monthly')}
    crs = country_rows(months)
    vr = visitor_rows(months, dict(prev), crs)
    db = {r['year_month']: r for r in conn.execute('SELECT * FROM visitor_island_monthly WHERE year_month = ANY(%s)', (months,))}
    vd = [(r['year_month'], c, r[c], db[r['year_month']][c]) for r in vr for c in r
          if r[c] != db[r['year_month']][c] and not (isinstance(r[c], float) and abs(r[c] - float(db[r['year_month']][c])) < 1e-4)]
    print(f'[visitor_island_monthly] API 에 있는 달 {[r["year_month"] for r in vr]} → 다른 칸 {len(vd)}개', *vd[:6], sep='\n  ')
    cdb = {(r['year_month'], r['region_group'], r['country']): r['visitors'] for r in
           conn.execute('SELECT * FROM ijto_foreign_visitor_country_monthly WHERE year_month = ANY(%s)', (months,))}
    cd = [f'{r["year_month"]} {r["region_group"]} {r["country"]}: API {r["visitors"]} / DB {cdb.get((r["year_month"], r["region_group"], r["country"]))}'
          for r in crs if cdb.get((r['year_month'], r['region_group'], r['country'])) != r['visitors']]
    print(f'[ijto_foreign_visitor_country_monthly] {len(crs)}줄 비교 → 다른 줄 {len(cd)}개', *cd[:6], sep='\n  ')
    return bad + len(vd) + len(cd)


def main():
    ap = argparse.ArgumentParser(description='입도객·국가별·날씨 새 달을 API 로 받아 팀 DB 에 추가')
    ap.add_argument('--upload', action='store_true', help='실제로 DB 에 넣기 (없으면 확인만)')
    ap.add_argument('--by', default='hong', help='업로드한 사람 (data_update_log)')
    ap.add_argument('--note', default='API 자동 갱신 (etl/update_monthly.py)')
    ap.add_argument('--check', nargs='+', metavar='YYYY-MM', help='이미 있는 달을 API 로 다시 계산해 DB 와 비교만')
    a = ap.parse_args()

    with connect() as conn:
        if a.check:
            sys.exit(1 if compare(conn, a.check) else 0)
        end = last_full_month(dt.date.today())
        v_last = conn.execute('SELECT max(year_month) m FROM visitor_island_monthly').fetchone()['m']
        w_last = conn.execute('SELECT max(year_month) m FROM weather_station_monthly').fetchone()['m']
        c_last = conn.execute('SELECT max(year_month) m FROM ijto_foreign_visitor_country_monthly').fetchone()['m']
        prev = {r['year_month']: r['total_visitors'] for r in conn.execute('SELECT year_month, total_visitors FROM visitor_island_monthly')}
        vm, wm, cm = (months_between(next_ym(x), end) for x in (v_last, w_last, c_last))
        print(f'지난달 {end} · DB 마지막 달: 입도객 {v_last}, 국가별 {c_last}, 날씨 {w_last}')
        crs = country_rows(sorted(set(vm) | set(cm)))   # 국가별 API 는 한 번만 부름
        vis = visitor_rows(vm, prev, [r for r in crs if r['year_month'] in vm])
        ctry = [r for r in crs if r['year_month'] in cm]
        print(f'입도객 새 달: {[r["year_month"] for r in vis] or "없음"}'
              + (f'  (API 에 아직 없는 달: {sorted(set(vm) - {r["year_month"] for r in vis})})' if len(vis) < len(vm) else ''))
        for r in vis:
            print(f'  {r["year_month"]} 내국인 {r["domestic_visitors"]:,} · 외국인 {r["foreign_visitors"]:,} · 전체 {r["total_visitors"]:,}')
        print(f'국가별 새 달: {sorted({r["year_month"] for r in ctry}) or "없음"}')
        for ym in sorted({r['year_month'] for r in ctry}):
            top = sorted((r for r in ctry if r['year_month'] == ym), key=lambda r: -r['visitors'])[:3]
            print(f'  {ym} ' + ' · '.join(f'{r["country"]} {r["visitors"]:,}' for r in top))
        wt = weather_tables(wm) if wm else {}
        print(f'날씨 새 달: {wm or "없음"}')
        for r in wt.get('weather_station_monthly', []):
            print(f'  {r["year_month"]} {r["station_name"]}: {r["avg_temp_c"]:.1f}℃ · 비 {r["rain_mm"]:.1f}mm/{r["rain_days"]}일 · 순간풍속 {r["max_gust_ms"]}m/s')
        if not a.upload:
            print('확인만 했습니다. DB 에 넣으려면 --upload 를 붙이세요.')
            return
        new = sorted({r['year_month'] for r in vis} | {r['year_month'] for r in ctry} | set(wm))
        if not new:
            print('넣을 새 달이 없습니다.')
            return
        with conn.transaction():   # 하나라도 실패하면 아무것도 안 남음
            dm = [(ym, int(ym[:4]), int(ym[5:]), SEASON[int(ym[5:])], calendar.monthrange(int(ym[:4]), int(ym[5:]))[1]) for ym in new]
            upsert(conn, 'dim_month', ['year_month', 'year', 'month', 'season', 'days_in_month'], ['year_month'], dm)
            if vis:
                cols = list(vis[0])
                res = upsert(conn, 'visitor_island_monthly', cols, ['year_month'], [[r[c] for c in cols] for r in vis])
                log(conn, 'visitor_island_monthly', res, a.by, f'{a.note} · 제주데이터허브 {vis[0]["year_month"]}~{vis[-1]["year_month"]}')
                print('  visitor_island_monthly', res)
            if ctry:
                cols = ['year_month', 'region_group', 'country', 'visitors']
                res = upsert(conn, 'ijto_foreign_visitor_country_monthly', cols, cols[:3], [[r[c] for c in cols] for r in ctry])
                log(conn, 'ijto_foreign_visitor_country_monthly', res, a.by, f'{a.note} · 제주데이터허브 국가별 {ctry[0]["year_month"]}~{ctry[-1]["year_month"]}')
                print('  ijto_foreign_visitor_country_monthly', res)
            for table, recs in wt.items():
                cols, pk, rows = table_rows(table, recs)
                res = upsert(conn, table, cols, pk, rows)
                log(conn, table, res, a.by, f'{a.note} · 기상청 ASOS {wm[0]}~{wm[-1]}')
                print(f'  {table}', res)
        print('완료: data_update_log 에 이력이 남았습니다.')


if __name__ == '__main__':
    main()
