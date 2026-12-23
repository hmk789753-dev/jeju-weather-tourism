"""
데이터랩 '외래객 지역별 방한현황(제주)' 정제 스크립트 (2020-01~2026-10)

입력  : data/raw/spending/foreign/제주_방문자수_202001-202610/제주_방문자수_YYYYMM-YYYYMM/*.csv
        data/raw/spending/foreign/제주_관광소비_202001-202610/제주_관광소비_YYYYMM-YYYYMM/*.csv
출력  : data/processed/spending/ 아래 CSV 5개 (UTF-8 BOM)
사용법: python spending/clean_datalab_foreign.py

이미 팀 DB에 같은 값이 있어서 정제하지 않는 파일 (검증만 함)
  - 관광소비 유형        = datalab_tour_spending_industry_share 의 외국인 행과 완전히 같음
  - 외국인 관광소비 추이 = datalab_tour_spending_industry_monthly 외국인 '관광총소비'를 백만원으로 반올림한 값
  - 업종별 관광소비 추이 = 위 테이블 외국인 중분류를 대분류로 합한 값 (천원 반올림 ±1천원), '전체'는 관광총소비와 같음
팀 규칙: year_month='YYYY-MM', 금액은 원 단위(spending_krw), 국가는 country (팀 ijto_* 테이블 표기에 맞춤)
"""
import csv
import glob
import os
import re
from collections import defaultdict
from decimal import Decimal

from paths import CLEANED, raw

BASE = raw("foreign")  # data/raw/spending/foreign
OUT = CLEANED
VISIT = os.path.join(BASE, "제주_방문자수_202001-202610")
SPEND = os.path.join(BASE, "제주_관광소비_202001-202610")
MONTHLY = os.path.join(OUT, "datalab_tour_spending_industry_monthly.csv")
SHARE = os.path.join(OUT, "datalab_tour_spending_industry_share.csv")

# 팀 테이블(ijto_foreign_*_country_monthly)은 '싱가폴'. 방문자 파일 '오스트레일리아' / 소비 파일 '호주' → '호주'
COUNTRY = {"싱가포르": "싱가폴", "오스트레일리아": "호주"}


def ym(v):
    v = v.strip()
    if not re.fullmatch(r"\d{6}", v):
        raise ValueError(f"연월 형식 오류: {v!r}")
    return f"{v[:4]}-{v[4:]}"


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return [[c.strip() for c in r] for r in rows[1:] if any(c.strip() for c in r)]


def periods(top):
    """[(start 'YYYY-MM', end 'YYYY-MM', 폴더)]  폴더명 끝의 YYYYMM-YYYYMM"""
    out = []
    for d in sorted(glob.glob(os.path.join(top, "*"))):
        m = re.search(r"(\d{6})-(\d{6})$", os.path.basename(d))
        if m and os.path.isdir(d):
            out.append((ym(m.group(1)), ym(m.group(2)), d))
    if not out:
        raise FileNotFoundError(top)
    return out


def find(d, kind, required=True):
    found = glob.glob(os.path.join(d, f"*_{kind} CSV 다운로드.csv"))
    if len(found) > 1 or (required and not found):
        raise FileNotFoundError(f"{d} 에서 '{kind}' 파일이 {len(found)}개")
    return found[0] if found else None


def krw(v, unit, key):
    a = Decimal(v) * unit
    if a < 0 or a != a.to_integral_value():
        raise ValueError(f"금액 이상: {key} {v}")
    return int(a)


def country(v):
    return COUNTRY.get(v, v)


def share_rows(top, kind, required=True):
    """기간별 국가 비율 → [(start, end, country, pct)], 기간마다 합 100±0.5 검사"""
    out = []
    for s, e, d in periods(top):
        f = find(d, kind, required)
        if not f:
            continue
        rows = [(s, e, country(c), Decimal(p)) for c, p in read(f)]
        names = [r[2] for r in rows]
        if len(names) != len(set(names)):
            raise ValueError(f"{f}: 국가 중복")
        total = sum(r[3] for r in rows)
        if abs(total - 100) > Decimal("0.5") or any(not 0 <= r[3] <= 100 for r in rows):
            raise ValueError(f"{f}: 비율 이상 (합 {total})")
        out += rows
    return out


def in_period(m, s, e, f):
    if not s <= m <= e:
        raise ValueError(f"{f}: 폴더 기간 밖의 연월 {m}")


def write(name, header, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name}: {len(rows):,}행")


def check_duplicates_of_existing():
    """팀 DB에 이미 있는 값과 같은지 확인 (cleaned/ 의 기존 정제 파일 기준)"""
    if not (os.path.exists(MONTHLY) and os.path.exists(SHARE)):
        print("  (기존 정제 파일이 없어 중복 검증은 건너뜀)")
        return
    with open(MONTHLY, encoding="utf-8-sig") as f:
        mon = [r for r in csv.DictReader(f) if r["visitor_type"] == "외국인"]
    total = {r["year_month"]: int(r["spending_krw"]) for r in mon if r["industry_mid"] == "관광총소비"}
    large = defaultdict(int)
    for r in mon:
        if r["industry_mid"] != "관광총소비":
            large[(r["year_month"], r["industry_large"])] += int(r["spending_krw"])
    with open(SHARE, encoding="utf-8-sig") as f:
        share = {(r["year_month_start"], r["industry_mid"]): (Decimal(r["large_share_pct"]), Decimal(r["mid_share_pct"]))
                 for r in csv.DictReader(f) if r["visitor_type"] == "외국인"}

    for s, e, d in periods(SPEND):
        for m, _, mil in read(find(d, "외국인 관광소비 추이")):
            if abs(Decimal(total[ym(m)]) / 1_000_000 - Decimal(mil)) > Decimal("0.5"):
                raise ValueError(f"외국인 관광소비 추이 {m}: 기존 값과 다름")
        for m, cat, amt in read(find(d, "업종별 관광소비 추이")):
            a = krw(amt, 1000, (m, cat))
            ref = total[ym(m)] if cat == "전체" else large[(ym(m), cat)]
            if abs(a - ref) > 1000 * 4:
                raise ValueError(f"업종별 관광소비 추이 {m} {cat}: 기존 값과 다름 {a} vs {ref}")
        for lg, mid, lp, mp in read(find(d, "관광소비 유형")):
            if share.get((s, mid)) != (Decimal(lp), Decimal(mp)):
                raise ValueError(f"관광소비 유형 {s} {mid}: 기존 값과 다름")
    print("  검증: 관광소비 유형 / 외국인 관광소비 추이 / 업종별 관광소비 추이 = 팀 DB 기존 값 → 정제 안 함")


def main():
    print("중복 확인")
    check_duplicates_of_existing()

    # 1) 월별 외국인 방문자 수
    visitors = {}
    for s, e, d in periods(VISIT):
        f = find(d, "외국인 방문자수")
        for region, cnt, m in read(f):
            if region != "제주특별자치도":
                raise ValueError(f"{f}: 지역 {region}")
            in_period(ym(m), s, e, f)
            if ym(m) in visitors:
                raise ValueError(f"중복 연월 {m}")
            visitors[ym(m)] = krw(cnt, 1, m)  # 정수·음수 검사 재사용

    # 2) 간편결제 업종(대분류)별 월별 소비액 — 빠진 (연월, 업종)은 0원으로 채움
    easypay, filled = {}, set()
    for s, e, d in periods(SPEND):
        f = find(d, "외국인 간편결제 업종별 관광소비 추이", required=False)
        if not f:
            continue
        for m, cat, amt in read(f):
            in_period(ym(m), s, e, f)
            k = (ym(m), cat)
            if k in easypay:
                raise ValueError(f"중복 행 {k}")
            easypay[k] = krw(amt, 1000, k)
    cats = {c for _, c in easypay}
    for m in {m for m, _ in easypay}:
        for c in cats:
            if (m, c) not in easypay:
                easypay[(m, c)] = 0
                filled.add((m, c))
        parts = sum(v for (mm, c), v in easypay.items() if mm == m and c != "전체")
        if abs(parts - easypay[(m, "전체")]) > 1000 * len(cats):
            raise ValueError(f"간편결제 {m}: 업종 합 {parts} ≠ 전체 {easypay[(m, '전체')]}")

    print("정제 결과 (data/processed/spending/)")
    write("datalab_foreign_visitor_monthly.csv", ["year_month", "visitor_cnt"], sorted(visitors.items()))
    write("datalab_foreign_visitor_country_share.csv",
          ["year_month_start", "year_month_end", "country", "visitor_share_pct"],
          sorted(share_rows(VISIT, "국가별 외국인 방문 현황")))
    write("datalab_foreign_spending_country_share.csv",
          ["year_month_start", "year_month_end", "country", "spending_share_pct"],
          sorted(share_rows(SPEND, "국가별 관광소비 유형")))
    write("datalab_foreign_easypay_country_share.csv",
          ["year_month_start", "year_month_end", "country", "spending_share_pct"],
          sorted(share_rows(SPEND, "외국인 간편결제 국적별 관광소비", required=False)))
    write("datalab_foreign_easypay_industry_monthly.csv",
          ["year_month", "industry_large", "spending_krw", "is_filled"],
          sorted((m, c, v, (m, c) in filled) for (m, c), v in easypay.items()))
    print(f"  간편결제 0원으로 채운 행: {sorted(filled)}")


if __name__ == "__main__":
    main()
