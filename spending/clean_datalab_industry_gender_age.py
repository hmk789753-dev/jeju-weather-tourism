"""
데이터랩 제주 업종별 성·연령 소비 구성비 (제주시/서귀포시, 2020-01~2026-10) 정제

원본: data/raw/spending/industry_gender_age/
  제주_업종별_성별_소비구성비_202001-202610.csv    기준연월,시도,시군구,업종,성별,비율
  제주_업종별_연령별_소비구성비_202001-202610.csv  기준연월,시도,시군구,업종,연령,비율

정제 규칙
  - 긴 형식(long) 한 표: 성별 행은 age_group='전체', 연령 행은 gender='전체' (읍면동 구성비 표와 같은 방식)
  - 업종 이름은 datalab_tour_spending_industry_monthly.industry_mid 와 같음 ('관광총소비'는 총합 행)
  - 원본에 없는 연령 구간은 구성비 0 으로 채우고 is_filled=True (나머지 합이 이미 100% 라 빠진 구간 = 0%)
  - 서귀포시 렌터카는 원본에 한 달도 없음 → 채우지 않고 그대로 비워 둠
  - 82개월이 모두 있어야 하고, 시군구·업종·월마다 성별 합과 연령 합이 100 이어야 함. 아니면 중단

출력: data/processed/spending/datalab_industry_gender_age_spending_share.csv
"""
import csv
import glob
import os
from collections import defaultdict

import load_to_postgres as L
from clean_datalab_region_gender_age import expected_months, read

from paths import CLEANED, raw

BASE = raw("industry_gender_age")
NAME = "datalab_industry_gender_age_spending_share.csv"
HEADER = ["year_month", "sigungu_name", "industry_mid", "gender", "age_group", "share_pct", "is_filled"]
GENDERS = ["남성", "여성"]
AGES = ["10대", "20대", "30대", "40대", "50대", "60대", "70대", "80대"]
KINDS = {"성별": GENDERS, "연령": AGES}  # 원본 컬럼 이름: 구간


def source(kind):
    fs = glob.glob(os.path.join(BASE, f"제주_업종별_{kind}*_소비구성비_*.csv"))
    if len(fs) != 1:
        raise SystemExit(f"[중단] {BASE}: {kind} 파일이 1개가 아님: {fs}")
    return fs[0]


def clean(kind, bands):
    val = defaultdict(dict)  # val[(월, 시군구, 업종)][구간] = 비율
    for r in read(source(kind)):
        key = (f"{r['기준연월'][:4]}-{r['기준연월'][4:]}", r["시군구"], r["업종"])
        if r["시도"] != "제주특별자치도" or r["시군구"] not in ("제주시", "서귀포시") or r[kind] not in bands:
            raise SystemExit(f"[중단] 예상 밖의 값: {r}")
        if r[kind] in val[key]:
            raise SystemExit(f"[중단] 같은 행이 두 번: {r}")
        val[key][r[kind]] = float(r["비율"])
    missing = sorted(set(expected_months(*L.TEAM_PERIOD)) - {k[0] for k in val})
    if missing:
        raise SystemExit(f"[중단] {kind} 빠진 달 {len(missing)}개: {missing}")
    out = []
    for key in sorted(val):
        v = val[key]
        if abs(sum(v.values()) - 100) > 0.1:
            raise SystemExit(f"[중단] {kind} 합이 100이 아님: {key} {sum(v.values()):.2f}")
        for b in bands:
            pair = [b, "전체"] if kind == "성별" else ["전체", b]
            out.append([*key, *pair, f"{v.get(b, 0.0):.2f}", b not in v])
    return out, set(val)


def main():
    os.makedirs(CLEANED, exist_ok=True)
    rows, keys = [], []
    for kind, bands in KINDS.items():
        out, k = clean(kind, bands)
        rows += out
        keys.append(k)
        print(f"{kind}: {len(out):,}행, 0 채움 {sum(r[-1] for r in out)}행")
    if keys[0] != keys[1]:
        raise SystemExit("[중단] 성별 파일과 연령 파일의 월·시군구·업종이 서로 다름")
    with open(os.path.join(CLEANED, NAME), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(sorted(rows, key=lambda r: r[:3]))
    print(f"{NAME}: {len(rows):,}행")


if __name__ == "__main__":
    main()
