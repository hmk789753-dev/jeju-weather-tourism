"""
데이터랩 관광소비 '월별 폴더'(2021-01-01~2023-12-31, 일별 소비액) 정제 스크립트

입력  : data/raw/spending/spending_daily/<아무 이름> 내국인|외국인/  (예: '20210101_0131 내국인', '202101_0131 외국인')
        폴더마다 *_관광소비 추이.csv(일별) / *_업종별 지출액.csv / *_지역별 지출액.csv (그 달 집계)
출력  : data/processed/spending/ 아래 CSV 3개 (UTF-8 BOM)
사용법: python spending/clean_datalab_spending_daily.py

- 폴더 이름은 형식이 제각각이라(2021101_20211130, 2022601_0630 등) 기간은 파일 안 날짜로 판별
- 외국인 업종 일부는 소비가 없는 날 행 자체가 없음 → 0원으로 채우고 is_filled=true
  (일별 합계가 월별 값과 ±0.2% 안에서 같아서, 빠진 날은 가려진 값이 아니라 소비 0으로 판단)
팀 규칙: base_date='YYYY-MM-DD', year_month='YYYY-MM', 금액은 원 단위(spending_krw)
"""
import calendar
import csv
import glob
import os
import re
from collections import defaultdict
from decimal import Decimal

from paths import CLEANED, raw

BASE = raw("spending_daily")  # data/raw/spending/spending_daily
OUT = CLEANED
TOTAL = "관광총소비"
MONTHLY = os.path.join(OUT, "datalab_tour_spending_industry_monthly.csv")  # 검증용 (clean_datalab_spending.py 결과)


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return [[c.strip() for c in r] for r in rows[1:] if any(c.strip() for c in r)]


def one(d, pattern):
    found = glob.glob(os.path.join(d, pattern))
    if len(found) != 1:
        raise FileNotFoundError(f"{d} 에서 {pattern} 파일이 {len(found)}개")
    return found[0]


def folders():
    out = []
    for d in sorted(glob.glob(os.path.join(BASE, "*"))):
        m = re.fullmatch(r"\S+ (내국인|외국인)", os.path.basename(d))
        if m and os.path.isdir(d):
            out.append((m.group(1), d))
    if not out:
        raise FileNotFoundError("'... 내국인' / '... 외국인' 월별 폴더가 없습니다")
    return out


def write(name, header, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name}: {len(rows):,}행")


def main():
    daily = {}              # (yyyymmdd, vt, mid) -> 원
    large_of = {}           # 중분류 -> 대분류
    share, city = [], []
    month_of = {}           # (yyyymm, vt) -> 폴더 (중복 폴더 검사)

    for vt, d in folders():
        rows = read(one(d, "*관광소비 추이.csv"))
        months = {r[0][:6] for r in rows}
        if len(months) != 1:
            raise ValueError(f"{d}: 한 폴더에 여러 달이 섞여 있음 {sorted(months)}")
        ym6 = months.pop()
        if (ym6, vt) in month_of:
            raise ValueError(f"{ym6} {vt} 폴더가 둘: {month_of[(ym6, vt)]}, {d}")
        month_of[(ym6, vt)] = d
        ndays = calendar.monthrange(int(ym6[:4]), int(ym6[4:]))[1]
        days = {r[0] for r in rows}
        if len(days) != ndays:
            raise ValueError(f"{d}: {ym6} 날짜 {len(days)}일 (정상 {ndays}일)")

        for dt, sido, mid, amt in rows:
            if not re.fullmatch(r"\d{8}", dt) or sido != "제주특별자치도":
                raise ValueError(f"{d}: 형식 오류 {dt} {sido}")
            key = (dt, vt, mid)
            if key in daily:
                raise ValueError(f"중복 행: {key}")
            krw = Decimal(amt) * 1000
            if krw < 0 or krw != krw.to_integral_value():
                raise ValueError(f"금액 이상: {key} {amt}")
            daily[key] = int(krw)

        ym = f"{ym6[:4]}-{ym6[4:]}"
        for large, mid, lp, mp in read(one(d, "*업종별 지출액.csv")):
            if large_of.setdefault(mid, large) != large:
                raise ValueError(f"중분류 {mid} 의 대분류가 파일마다 다름")
            share.append((ym, vt, large, mid, Decimal(lp), Decimal(mp)))
        for sigungu, pct in read(one(d, "*지역별 지출액.csv")):
            city.append((ym, vt, sigungu, Decimal(pct)))

    # 빠진 (날짜, 업종) 채우기: 그 달·구분에 한 번이라도 나온 업종은 매일 있어야 함
    inds = defaultdict(set)
    for dt, vt, mid in daily:
        inds[(dt[:6], vt)].add(mid)
    filled = set()
    for (ym6, vt), mids in inds.items():
        ndays = calendar.monthrange(int(ym6[:4]), int(ym6[4:]))[1]
        for day in range(1, ndays + 1):
            for mid in mids:
                key = (f"{ym6}{day:02d}", vt, mid)
                if key not in daily:
                    daily[key] = 0
                    filled.add(key)

    # 검증 1: 매일 업종 합계 = 관광총소비 (반올림 오차 0.1% 이내)
    sums = defaultdict(int)
    for (dt, vt, mid), a in daily.items():
        if mid != TOTAL:
            sums[(dt, vt)] += a
    for (dt, vt, mid), a in daily.items():
        if mid == TOTAL and a and abs(sums[(dt, vt)] - a) / a > 0.001:
            raise ValueError(f"업종 합계와 총소비 불일치: {dt} {vt}")
    unknown = {mid for (_, _, mid) in daily if mid != TOTAL and mid not in large_of}
    if unknown:
        raise ValueError(f"대분류를 모르는 중분류: {unknown}")

    # 검증 2: 일별 합계 = 월별 값 (cleaned/ 월별 파일이 있으면, 0.2% 이내)
    if os.path.exists(MONTHLY):
        msum = defaultdict(int)
        for (dt, vt, mid), a in daily.items():
            msum[(f"{dt[:4]}-{dt[4:6]}", vt, mid)] += a
        with open(MONTHLY, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                k = (r["year_month"], r["visitor_type"], r["industry_mid"])
                if k[0] < min(msum)[0] or k[0] > max(msum)[0]:
                    continue
                mv = int(r["spending_krw"])
                if mv and abs(msum.get(k, 0) - mv) / mv > 0.002:
                    raise ValueError(f"일별 합계와 월별 값 불일치: {k} {msum.get(k)} vs {mv}")
        print("검증: 일별 합계 = 월별 값 (0.2% 이내)")

    # 검증 3: 시군구 비율 합 = 100
    tot = defaultdict(Decimal)
    for ym, vt, _, pct in city:
        tot[(ym, vt)] += pct
    bad = {k: v for k, v in tot.items() if abs(v - 100) > Decimal("0.2")}
    if bad:
        raise ValueError(f"시군구 비율 합이 100이 아님: {bad}")

    print(f"정제 결과 (data/processed/spending/)  기간 {min(daily)[0]}~{max(daily)[0]}, 0원으로 채운 행 {len(filled):,}건")
    write(
        "datalab_tour_spending_industry_daily.csv",
        ["base_date", "year_month", "visitor_type", "industry_large", "industry_mid", "spending_krw", "is_filled"],
        sorted(
            (f"{dt[:4]}-{dt[4:6]}-{dt[6:]}", f"{dt[:4]}-{dt[4:6]}", vt,
             "전체" if mid == TOTAL else large_of[mid], mid, a, (dt, vt, mid) in filled)
            for (dt, vt, mid), a in daily.items()
        ),
    )
    write(
        "datalab_tour_spending_industry_share_monthly.csv",
        ["year_month", "visitor_type", "industry_large", "industry_mid", "large_share_pct", "mid_share_pct"],
        sorted(share),
    )
    write(
        "datalab_tour_spending_sigungu_share_monthly.csv",
        ["year_month", "visitor_type", "sigungu_name", "share_pct"],
        sorted(city),
    )


if __name__ == "__main__":
    main()
