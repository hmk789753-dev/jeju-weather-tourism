"""
데이터랩 관광소비 CSV(2018-01~2026-10, 내국인/외국인 폴더) 정제 스크립트

입력  : data/raw/spending/spending_yearly/YYYYMM_YYYYMM내국인|외국인/*_관광소비 추이.csv, *_업종별 지출액.csv, *_지역별 지출액.csv
출력  : data/processed/spending/ 아래 CSV 3개 (UTF-8 BOM, 엑셀에서 바로 열림)
사용법: python spending/clean_datalab_spending.py

팀 규칙: 연월 year_month='YYYY-MM', 금액은 원 단위(spending_krw), 시군구 sigungu_name
"""
import csv
import glob
import os
import re
from decimal import Decimal

from paths import CLEANED, raw

BASE = raw("spending_yearly")  # data/raw/spending/spending_yearly
OUT = CLEANED
TOTAL = "관광총소비"


def ym(v):
    v = v.strip()
    if not re.fullmatch(r"\d{6}", v):
        raise ValueError(f"연월 형식 오류: {v!r}")
    return f"{v[:4]}-{v[4:]}"


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return [[c.strip() for c in r] for r in rows[1:] if any(c.strip() for c in r)]


def folders():
    """('2018-01','2018-12','내국인', 폴더경로) 목록"""
    out = []
    for d in sorted(glob.glob(os.path.join(BASE, "*"))):
        m = re.fullmatch(r"(\d{6})_(\d{6})(내국인|외국인)", os.path.basename(d))
        if m and os.path.isdir(d):
            out.append((ym(m.group(1)), ym(m.group(2)), m.group(3), d))
    if not out:
        raise FileNotFoundError("YYYYMM_YYYYMM내국인/외국인 폴더가 없습니다")
    return out


def one(d, pattern):
    found = glob.glob(os.path.join(d, pattern))
    if len(found) != 1:
        raise FileNotFoundError(f"{d} 에서 {pattern} 파일이 {len(found)}개")
    return found[0]


def write(name, header, rows):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name}: {len(rows):,}행")


def main():
    fs = folders()
    large_of = {}          # 중분류 -> 대분류 (업종별 지출액 파일에서)
    share, city, monthly = [], [], {}

    for start, end, vt, d in fs:
        # 1) 업종별 지출액 비율 (기간 집계)
        for large, mid, lp, mp in read(one(d, "*업종별 지출액.csv")):
            if large_of.setdefault(mid, large) != large:
                raise ValueError(f"중분류 {mid} 의 대분류가 파일마다 다름")
            share.append((start, end, vt, large, mid, Decimal(lp), Decimal(mp)))

        # 2) 지역별(시군구) 지출액 비율 (기간 집계)
        for sigungu, pct in read(one(d, "*지역별 지출액.csv")):
            city.append((start, end, vt, sigungu, Decimal(pct)))

        # 3) 월별 업종(중분류) 소비액
        for ym_raw, _sido, mid, amt in read(one(d, "*관광소비 추이.csv")):
            key = (ym(ym_raw), vt, mid)
            if not (start <= key[0] <= end):
                raise ValueError(f"{d} 폴더 기간 밖의 연월: {key[0]}")
            if key in monthly:
                raise ValueError(f"중복 행: {key}")
            krw = Decimal(amt) * 1000            # 천원 -> 원 (지수표기 2.5E8 처리)
            if krw < 0 or krw != krw.to_integral_value():
                raise ValueError(f"금액 이상: {key} {amt}")
            monthly[key] = int(krw)

    # 검증: 업종 합계 = 관광총소비 (반올림 오차 0.01% 이내)
    totals = {(m, v): a for (m, v, mid), a in monthly.items() if mid == TOTAL}
    sums = {}
    for (m, v, mid), a in monthly.items():
        if mid != TOTAL:
            sums[(m, v)] = sums.get((m, v), 0) + a
    for k, t in totals.items():
        if t and abs(sums[k] - t) / t > 0.0001:
            raise ValueError(f"업종 합계와 총소비 불일치: {k} {sums[k]} vs {t}")
    unknown = {mid for (_, _, mid) in monthly if mid != TOTAL and mid not in large_of}
    if unknown:
        raise ValueError(f"대분류를 모르는 중분류: {unknown}")

    print("정제 결과 (data/processed/spending/)")
    write(
        "datalab_tour_spending_industry_monthly.csv",
        ["year_month", "visitor_type", "industry_large", "industry_mid", "spending_krw"],
        sorted(
            (m, v, "전체" if mid == TOTAL else large_of[mid], mid, a)
            for (m, v, mid), a in monthly.items()
        ),
    )
    write(
        "datalab_tour_spending_industry_share.csv",
        ["year_month_start", "year_month_end", "visitor_type", "industry_large",
         "industry_mid", "large_share_pct", "mid_share_pct"],
        sorted(share),
    )
    write(
        "datalab_tour_spending_sigungu_share.csv",
        ["year_month_start", "year_month_end", "visitor_type", "sigungu_name", "share_pct"],
        sorted(city),
    )


if __name__ == "__main__":
    main()
