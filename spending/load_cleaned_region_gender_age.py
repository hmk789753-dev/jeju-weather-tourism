"""
정제된 데이터랩 제주 읍면동별 성·연령 구성비 (관광소비 / 방문자수) → 팀 PostgreSQL 적재

먼저 python spending/clean_datalab_region_gender_age.py 로 data/processed/spending/ 를 만든 뒤 실행합니다.
  python spending/load_cleaned_region_gender_age.py --dry-run     # DB 접속 없이 파싱/검증만
  python spending/load_cleaned_region_gender_age.py --migration   # 테이블 생성 마이그레이션 초안 (data/migration_drafts/)
  python spending/load_cleaned_region_gender_age.py --by kkc --note "..."   # 적재 (마이그레이션 반영 후, 임시표→UPSERT)

접속·적재 방식은 load_to_postgres.py 와 같습니다 (.env, 팀 DB 규칙: 마이그레이션 먼저 · 임시표→UPSERT · 기간 점검 · data_update_log).
"""
import os

import load_to_postgres as L

from paths import CLEANED
L.TABLES.clear()  # 이미 올린 테이블은 빼고 아래 2개만 적재
SRC = "한국관광 데이터랩 지역별 관광소비/방문자 성·연령 구성비(제주특별자치도 읍면동)"


def columns(age_note):
    return [
        ("year_month", "CHAR(7) NOT NULL", "기준연월 (YYYY-MM), 팀 공통 키"),
        ("sigungu_name", "TEXT NOT NULL", "시군구명 (제주시/서귀포시)"),
        ("region_name", "TEXT NOT NULL", "읍면동(행정동) 이름, 팀 공통 키"),
        ("adm_cd", "CHAR(10) NOT NULL", "행정동 코드 (행정안전부 10자리)"),
        ("gender", "TEXT NOT NULL", "성별 (남성/여성, 연령 구성비 행은 '전체')"),
        ("age_group", "TEXT NOT NULL", f"연령대 ({age_note}, 성별 구성비 행은 '전체')"),
        ("share_pct", "NUMERIC(5,2) NOT NULL", "구성비 (%) — 읍면동·월마다 성별 합 100, 연령 합 100"),
        ("is_filled", "BOOLEAN NOT NULL", "원본에 없는 연령 구간을 0으로 채운 행이면 true"),
    ]


PK = ("year_month", "region_name", "gender", "age_group")


def rows(name):
    for r in L.read_rows(os.path.join(CLEANED, name)):
        yield (r[0], r[1], r[2], r[3], r[4], r[5], L.num(r[6]), r[7] == "True")


@L.table(
    "datalab_region_gender_age_spending_share",
    f"제주 읍면동별 관광소비 금액의 성별·연령별 구성비 월별 ({SRC}, 2020-01~2026-10). "
    "금액이 아닌 비율(%)이고, 연령은 10대~80대",
    columns("10대~80대"),
    unique=PK,
)
def _():
    yield from rows("datalab_region_gender_age_spending_share.csv")


@L.table(
    "datalab_region_gender_age_visitor_share",
    f"제주 읍면동별 방문자 수의 성별·연령별 구성비 월별 ({SRC}, 2020-01~2026-10). "
    "인원이 아닌 비율(%)이고, 연령은 10대 미만~70대",
    columns("10대 미만~70대"),
    unique=PK,
)
def _():
    yield from rows("datalab_region_gender_age_visitor_share.csv")


if __name__ == "__main__":
    L.main()
