"""
데이터랩 외국인 관광소비 국가별 비율 (제주, 월별) 정제

입력  : data/raw/spending/foreign_monthly/ — 한 달씩 받은 zip 또는 폴더 (이름의 YYYYMM-YYYYMM 으로 달을 구분, 압축을 풀 필요 없음)
출력  : data/processed/spending/datalab_foreign_spending_country_share_monthly.csv (year_month, country, spending_share_pct)
사용법: python spending/clean_datalab_foreign_country_monthly.py   (clean_datalab_spending.py · clean_datalab_foreign.py 를 먼저: 검증용)

- 나라별 파일 안에는 달이 없음 → 받은 폴더·zip 이름을 바꾸면 안 됨. 달이 맞는지는 함께 받은 '업종별 관광소비 추이'로 확인
- 검사: 82개월이 모두 하나씩 · 달마다 비율 합 100±0.5 · 업종별 금액 = 기존 월별 표 · 소비 금액으로 가중 평균하면 연 단위 표와 같음
- 국가 표기는 팀 ijto_* 테이블에 맞춤 (싱가포르 → 싱가폴)
"""
import csv
import io
import os
import re
import zipfile
from collections import defaultdict
from decimal import Decimal

from clean_datalab_foreign import MONTHLY, OUT, country, write
from paths import raw

BASE = raw("foreign_monthly")
YEARLY = os.path.join(OUT, "datalab_foreign_spending_country_share.csv")
NAME = "datalab_foreign_spending_country_share_monthly.csv"
MONTHS = [f"{y}-{m:02d}" for y in range(2020, 2027) for m in range(1, 13) if (y, m) <= (2026, 10)]
SHARE, INDUSTRY = "국가별 관광소비 유형", "업종별 관광소비 추이"


def month_of(name):
    """받은 폴더·zip 이름의 기간 → 'YYYY-MM' (한 달짜리가 아니면 오류)"""
    m = re.search(r"_(\d{4})(\d{2})-(\d{4})(\d{2})_", name)
    if not m or m.group(1, 2) != m.group(3, 4):
        raise ValueError(f"한 달짜리 자료가 아님: {name}")
    return f"{m[1]}-{m[2]}"


def files_of(path):
    """zip 또는 폴더 안 CSV → {파일 이름: 내용}"""
    if os.path.isdir(path):
        return {f: open(os.path.join(path, f), "rb").read() for f in os.listdir(path) if f.endswith(".csv")}
    with zipfile.ZipFile(path) as z:
        # 한글 이름이 UTF-8 표시 없이 들어 있으면 cp949 로 다시 읽음
        name = lambda i: i.filename if i.flag_bits & 0x800 else i.filename.encode("cp437").decode("cp949")  # noqa: E731
        return {os.path.basename(name(i)): z.read(i) for i in z.infolist() if name(i).endswith(".csv")}


def table(files, kind, where):
    """'…_<kind> CSV 다운로드.csv' 하나를 머리글 빼고 읽음"""
    found = [b for f, b in files.items() if re.fullmatch(rf"\d+_{kind} CSV 다운로드\.csv", f)]
    if len(found) != 1:
        raise ValueError(f"{where}: '{kind}' 파일이 {len(found)}개")
    return [r for r in csv.reader(io.StringIO(found[0].decode("utf-8-sig"))) if r][1:]


def share_of(month, rows):
    """[국가, 비율] → [(달, 국가, 비율)] · 국가 중복과 합 100±0.5 검사"""
    out = [(month, country(c), Decimal(p)) for c, p in rows]
    if len({r[1] for r in out}) != len(out):
        raise ValueError(f"{month}: 국가 중복")
    total = sum(r[2] for r in out)
    if abs(total - 100) > Decimal("0.5") or any(not 0 <= r[2] <= 100 for r in out):
        raise ValueError(f"{month}: 비율 이상 (합 {total})")
    return out


def check_month(month, rows, amounts):
    """함께 받은 업종별 금액(천원)이 기존 월별 표와 같은지 → 폴더 이름의 달이 맞는지 확인"""
    for ym, large, v in rows:
        if ym != month.replace("-", "") or abs(Decimal(v) * 1000 - amounts[(month, large)]) > 4000:
            raise ValueError(f"{month} {large}: 기존 월별 소비와 다름 (자료의 달 {ym})")


def check_yearly(out, amounts):
    """달마다 소비 금액으로 가중 평균하면 연 단위 표와 같은지 (반올림 때문에 0.1%p 까지 허용)"""
    share = {(m, c): p for m, c, p in out}
    with open(YEARLY, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            ms = [m for m in MONTHS if r["year_month_start"] <= m <= r["year_month_end"]]
            w = sum(share.get((m, r["country"]), 0) * amounts[(m, "전체")] for m in ms) / sum(amounts[(m, "전체")] for m in ms)
            if abs(w - Decimal(r["spending_share_pct"])) > Decimal("0.1"):
                raise ValueError(f"{r['year_month_start'][:4]}년 {r['country']}: 월별 {w:.2f}% ≠ 연 단위 {r['spending_share_pct']}%")


def main():
    amounts = defaultdict(int)   # (달, 업종 대분류) → 외국인 소비(원), '전체' = 관광총소비
    with open(MONTHLY, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["visitor_type"] == "외국인":
                amounts[(r["year_month"], r["industry_large"])] += int(r["spending_krw"])

    out, seen = [], {}
    for d in sorted(os.listdir(BASE)):
        month = month_of(d)
        if month in seen:
            raise ValueError(f"{month} 자료가 두 개: {seen[month]}, {d}")
        seen[month] = d
        files = files_of(os.path.join(BASE, d))
        check_month(month, table(files, INDUSTRY, d), amounts)
        out += share_of(month, table(files, SHARE, d))
    if sorted(seen) != MONTHS:
        raise ValueError(f"빠진 달 {sorted(set(MONTHS) - set(seen))}, 기간 밖 {sorted(set(seen) - set(MONTHS))}")
    check_yearly(out, amounts)
    write(NAME, ["year_month", "country", "spending_share_pct"], sorted(out))
    print(f"  검증: {len(seen)}개월, 업종별 금액 = 기존 월별 표, 가중 평균 = 연 단위 표")


if __name__ == "__main__":
    main()
