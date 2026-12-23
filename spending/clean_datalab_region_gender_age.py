"""
데이터랩 제주 읍면동별 성·연령 구성비 (관광소비 / 방문자수, 2020-01~2026-10) 정제

원본 폴더
  제주_읍면동_성연령별_관광소비_202001-202610/제주_읍면동_관광소비_YYYYMM/*.csv
  제주_읍면동_성연령별_방문자수_202001-202610/제주_읍면동_방문자수_YYYYMM/*.csv
  월 폴더마다 CSV 4종: 구성비 순위 / 구성비 히트맵 / 성별 ~ 구성비 / 연령별 ~ 구성비
  (파일명 앞 다운로드 시각 'YYYYMMDDhhmmss_' 은 있기도 없기도 함. 같은 종류가 두 벌이면 내용이 같아야 함)

정제 규칙
  - '구성비 순위'와 '구성비 히트맵'은 같은 파일이고, 값은 '성별 구성비'의 남성 값과 같음
    (방문자수 11개월만 0.01 반올림 차이) → 중복이라 버리고 성별·연령별 파일만 씀
  - 긴 형식(long) 한 표: 성별 행은 age_group='전체', 연령 행은 gender='전체'
  - 연령 구간이 원본에 없는 행(추자면 등 소규모 동의 10대·80대)은 구성비 0 으로 채우고 is_filled=True
    (읍면동별 합계가 이미 100% 라 빠진 구간 = 0%)
  - 기준연월은 폴더명 YYYYMM → 'YYYY-MM', 읍면동은 팀 공통 키 region_name + adm_cd(행안부 10자리)
  - 82개월(2020-01~2026-10) 모두 있어야 함. 빠진 달이나 다른 달과 내용이 똑같은 파일이 있으면 중단

출력: data/processed/spending/datalab_region_gender_age_spending_share.csv
      data/processed/spending/datalab_region_gender_age_visitor_share.csv
"""
import csv
import glob
import os
import re
from collections import defaultdict

import load_to_postgres as L

from paths import CLEANED, raw

BASE = raw("region_gender_age")  # data/raw/spending/region_gender_age
OUT = CLEANED
HEADER = ["year_month", "sigungu_name", "region_name", "adm_cd", "gender", "age_group", "share_pct", "is_filled"]
KINDS = {
    # kind: (출력 파일, 연령 구간 — 원본에 나오는 구간 전체)
    "관광소비": ("datalab_region_gender_age_spending_share.csv",
             ["10대", "20대", "30대", "40대", "50대", "60대", "70대", "80대"]),
    "방문자수": ("datalab_region_gender_age_visitor_share.csv",
             ["10대 미만", "10대", "20대", "30대", "40대", "50대", "60대", "70대"]),
}
GENDERS = ["남성", "여성"]


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def pick(d, prefix):
    """월 폴더에서 '<접두어>…구성비.csv' 하나를 고름 (다운로드 시각 접두어 무시, 두 벌이면 내용 같아야 함)"""
    fs = [f for f in glob.glob(os.path.join(d, "*.csv"))
          if re.sub(r"^\d{14}_", "", os.path.basename(f)).startswith(prefix)]
    if not fs:
        raise FileNotFoundError(f"{d}: {prefix}구성비 파일 없음")
    contents = {open(f, "rb").read() for f in fs}
    if len(contents) != 1:
        raise ValueError(f"{d}: {prefix}구성비 파일 {len(fs)}개의 내용이 서로 다름")
    return sorted(fs)[0]


def expected_months(start, end):
    y, m = map(int, start.split("-"))
    out = []
    while f"{y}-{m:02d}" <= end:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def clean(kind, ages):
    top = glob.glob(os.path.join(BASE, f"제주_읍면동_성연령별_{kind}_*", ""))
    if len(top) != 1:
        raise FileNotFoundError(f"제주_읍면동_성연령별_{kind}_* 폴더가 1개가 아님: {top}")
    out, filled, months = [], 0, []
    for d in sorted(glob.glob(os.path.join(top[0], f"제주_읍면동_{kind}_*", ""))):
        m = re.search(r"_(\d{4})(\d{2})[\\/]$", d)
        ym = f"{m.group(1)}-{m.group(2)}"
        months.append(ym)
        g_file = [pick(d, "성별 ")]
        a_file = [pick(d, "연령별 ")]
        sigungu, val = {}, defaultdict(dict)  # val[region][(gender, age)] = pct
        for r in read(g_file[0]):
            assert r["시도"] == "제주특별자치도" and r["연령"] == "전체" and r["성별"] in GENDERS, (d, r)
            sigungu[r["읍면동"]] = r["시군구"]
            val[r["읍면동"]][(r["성별"], "전체")] = float(r["비율"])
        for r in read(a_file[0]):
            assert r["성별"] == "전체" and r["연령"] in ages, (d, r)
            sigungu[r["읍면동"]] = r["시군구"]
            val[r["읍면동"]][(r["성별"], r["연령"])] = float(r["비율"])
        assert len(val) == len(L.ADM_CD), (d, len(val))
        for region in sorted(val, key=L.adm_cd):
            v = val[region]
            for keys in ([(g, "전체") for g in GENDERS], [("전체", a) for a in ages]):
                s = sum(v.get(k, 0) for k in keys)
                assert abs(s - 100) <= 0.1, (ym, region, keys[0], s)
                for k in keys:
                    is_filled = k not in v
                    filled += is_filled
                    out.append([ym, sigungu[region], region, L.adm_cd(region), k[0], k[1],
                                f"{v.get(k, 0.0):.2f}", is_filled])
    missing = sorted(set(expected_months(*L.TEAM_PERIOD)) - set(months))
    if missing:
        raise SystemExit(f"[중단] {kind} 빠진 달 {len(missing)}개: {missing}")
    seen = {}
    for r in out:  # 다른 달과 값이 통째로 같은 달(다운로드 실수) 찾기
        seen.setdefault(r[0], []).append(tuple(r[2:7]))
    by_values = defaultdict(list)
    for ym, vals in seen.items():
        by_values[tuple(vals)].append(ym)
    dup = [v for v in by_values.values() if len(v) > 1]
    if dup:
        raise SystemExit(f"[중단] {kind} 값이 똑같은 달: {dup}")
    return out, filled, months


def main():
    os.makedirs(OUT, exist_ok=True)
    for kind, (name, ages) in KINDS.items():
        rows, filled, months = clean(kind, ages)
        with open(os.path.join(OUT, name), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)
        print(f"{kind}: {name} {len(rows):,}행, {len(months)}개월 ({months[0]}~{months[-1]}), 0 채움 {filled}행")


if __name__ == "__main__":
    main()
