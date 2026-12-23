"""
데이터랩 제주 관광수요 지수 (2020-01~2026-10) 정제

원본: data/raw/spending/demand_index/
  1_관광수요지수_월별.csv            기준연월,시도,관광수요지수
  2_관광수요_경쟁력_대분류_월별.csv   기준연월,시도,대분류,지표값,전국평균
  3_관광수요_세부지표_월별.csv        기준연월,시도,대분류,중분류,소분류,지표값

정제 규칙
  - 1·2 를 한 표로: 종합 지수는 category_large='종합' (전국평균은 원본에 없어 빈칸)
  - 이름의 띄어쓰기 흔들림만 정리 ('유형 검색량' 앞 공백). 값은 바꾸지 않음
  - 82개월 × (종합 1 + 대분류 4), 82개월 × 세부지표 43개가 모두 있어야 함. 아니면 중단

출력: data/processed/spending/datalab_demand_index_monthly.csv
      data/processed/spending/datalab_demand_indicator_monthly.csv
"""
import csv
import os

import load_to_postgres as L
from clean_datalab_region_gender_age import expected_months, read

from paths import CLEANED, raw

BASE = raw("demand_index")
INDEX = "datalab_demand_index_monthly.csv"
INDICATOR = "datalab_demand_indicator_monthly.csv"


def rows_of(name):
    for r in read(os.path.join(BASE, name)):
        if r["시도"] != "제주특별자치도":
            raise SystemExit(f"[중단] {name}: 제주가 아닌 행 {r}")
        yield f"{r['기준연월'][:4]}-{r['기준연월'][4:]}", r


def save(name, header, rows, per_month):
    months = expected_months(*L.TEAM_PERIOD)
    keys = {tuple(r[:2]) if name == INDEX else (r[0], r[3]) for r in rows}
    items = {k[1] for k in keys}
    if len(keys) != len(rows) or len(items) != per_month or keys != {(m, i) for m in months for i in items}:
        raise SystemExit(f"[중단] {name}: 빠지거나 겹친 행이 있음 (행 {len(rows)}, 항목 {len(items)})")
    with open(os.path.join(CLEANED, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(sorted(rows))
    print(f"{name}: {len(rows):,}행 ({len(months)}개월 × {per_month})")


def main():
    os.makedirs(CLEANED, exist_ok=True)
    index = [[m, "종합", r["관광수요지수"], ""] for m, r in rows_of("1_관광수요지수_월별.csv")]
    index += [[m, r["대분류"], r["지표값"], r["전국평균"]] for m, r in rows_of("2_관광수요_경쟁력_대분류_월별.csv")]
    save(INDEX, ["year_month", "category_large", "index_value", "national_avg"], index, 5)
    detail = [[m, r["대분류"], r["중분류"], r["소분류"].replace(" 유형 검색량", "유형 검색량"), r["지표값"]]
              for m, r in rows_of("3_관광수요_세부지표_월별.csv")]
    save(INDICATOR, ["year_month", "category_large", "category_mid", "indicator_name", "index_value"], detail, 43)


if __name__ == "__main__":
    main()
