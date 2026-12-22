"""이미 팀 DB 에 있던 표 6개를 기록에 올리고, 지운 표 1개를 기록에서도 지움 (2026-12-22 최글라라)

Revision ID: 0004_existing_tables
Revises: 0003_region_gender_age
Create Date: 2026-12-22

check_baseline.py 로 비교했을 때 기록(0001~0003)과 팀 DB 가 달랐던 곳을 맞춥니다. 구조는 팀 DB 를 그대로 읽어서 적었습니다.
- 팀 DB 에만 있던 표 6개 (기준점 0001 을 만든 뒤 적재 스크립트가 CREATE TABLE 로 만든 표)
  - datalab_center_spot_monthly            데이터랩 중심 관광지 월별 Top 100 (etl/load_datalab_center.py, 2026-12-21 최글라라)
  - datalab_foreign_visitor_monthly         데이터랩 외국인 방문자 수 월별
  - datalab_foreign_visitor_country_share   데이터랩 외국인 방문자 국가별 비율
  - datalab_foreign_spending_country_share  데이터랩 외국인 관광소비 국가별 비율
  - datalab_foreign_easypay_country_share   데이터랩 외국인 간편결제 국적별 비율
  - datalab_foreign_easypay_industry_monthly 데이터랩 외국인 간편결제 업종별 월별
  → 팀 DB 에는 이미 있으므로 IF NOT EXISTS 로 씀: 팀 DB 에선 아무것도 바뀌지 않고(기록만 0004 로), 빈 DB 에선 표가 생김.
- 기록에만 있던 표 1개: datalab_paid_attraction_monthly (유료관광지 입장객)
  → 2026-12-21 커밋 8012e60 에서 중심 관광지로 바꾸며 DROP 함 (etl/README.md 기록). 여기서도 지움 (IF EXISTS).
- 그대로 옮긴 것이라 고치지 않은 점: foreign_*_country_share 3개 · easypay_industry 는 기본키가 없음 (팀 규칙과 다름 → 다음 번호에서 따로)
- downgrade 는 막음: 되돌리면 팀 데이터가 든 표 6개가 지워지기 때문 (0001 기준점과 같은 방식)
"""
from alembic import op

revision = "0004_existing_tables"
down_revision = "0003_region_gender_age"
branch_labels = None
depends_on = None

STATEMENTS = [
    # ── datalab_center_spot_monthly
    """CREATE TABLE IF NOT EXISTS datalab_center_spot_monthly (
    year_month character(7) NOT NULL,
    poi_id text NOT NULL,
    rank integer NOT NULL,
    spot_name text NOT NULL,
    sigungu text,
    category_large text,
    category_mid text,
    centrality double precision NOT NULL,
    lat double precision,
    lon double precision,
    CONSTRAINT datalab_center_spot_monthly_pkey PRIMARY KEY (year_month, poi_id),
    CONSTRAINT datalab_center_spot_monthly_year_month_fkey FOREIGN KEY (year_month) REFERENCES dim_month(year_month)
)""",
    """COMMENT ON TABLE datalab_center_spot_monthly IS '제주 월별 중심 관광지 상위 100곳 - 내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳 (한국관광 데이터랩 지역별 관광 현황 › 중심-연관관광지, 제주특별자치도 전체, 2020-01~2026-10). 방문객 수가 아님'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.poi_id IS '데이터랩 장소 ID (CNTRL_POI_ID)'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.rank IS '그 달 순위 (데이터랩 RK)'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.spot_name IS '관광지 이름 (데이터랩 표기)'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.sigungu IS '제주시 / 서귀포시'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.category_large IS '데이터랩 분류 대 (예: 관광지)'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.category_mid IS '데이터랩 분류 중 (예: 쇼핑·자연관광)'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.centrality IS '연결 중심성 (DGRE_CNTRL, 클수록 다른 관광지와 많이 이어짐)'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.lat IS '위도'""",
    """COMMENT ON COLUMN datalab_center_spot_monthly.lon IS '경도'""",
    # ── datalab_foreign_visitor_monthly
    """CREATE TABLE IF NOT EXISTS datalab_foreign_visitor_monthly (
    year_month character(7) NOT NULL,
    visitor_cnt bigint NOT NULL,
    CONSTRAINT datalab_foreign_visitor_monthly_pkey PRIMARY KEY (year_month)
)""",
    """CREATE INDEX IF NOT EXISTS datalab_foreign_visitor_monthly_year_month_idx ON datalab_foreign_visitor_monthly USING btree (year_month)""",
    """COMMENT ON TABLE datalab_foreign_visitor_monthly IS '제주 외국인 방문자 수 월별 (한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도), 2020-01~2026-10). 데이터랩 방문자 집계라 입도객 수(visitor_island_monthly.foreign_visitors)와 정의가 달라 값이 더 큼'""",
    """COMMENT ON COLUMN datalab_foreign_visitor_monthly.year_month IS '기준연월 (YYYY-MM), 팀 공통 키'""",
    """COMMENT ON COLUMN datalab_foreign_visitor_monthly.visitor_cnt IS '외국인 방문자 수 (명)'""",
    # ── datalab_foreign_visitor_country_share
    """CREATE TABLE IF NOT EXISTS datalab_foreign_visitor_country_share (
    year_month_start character(7) NOT NULL,
    year_month_end character(7) NOT NULL,
    country text NOT NULL,
    visitor_share_pct numeric(5,1)
)""",
    """CREATE INDEX IF NOT EXISTS datalab_foreign_visitor_country_share_year_month_start_idx ON datalab_foreign_visitor_country_share USING btree (year_month_start)""",
    """COMMENT ON TABLE datalab_foreign_visitor_country_share IS '제주 외국인 방문자 국가별 비율 (한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도), 연 단위 집계, 2026년은 01~10월). 원본에 없는 국가는 행 없음'""",
    """COMMENT ON COLUMN datalab_foreign_visitor_country_share.year_month_start IS '집계 시작 연월 (YYYY-MM)'""",
    """COMMENT ON COLUMN datalab_foreign_visitor_country_share.year_month_end IS '집계 종료 연월 (YYYY-MM)'""",
    """COMMENT ON COLUMN datalab_foreign_visitor_country_share.country IS '국가 (팀 ijto_* 테이블 표기: 싱가폴, 호주)'""",
    """COMMENT ON COLUMN datalab_foreign_visitor_country_share.visitor_share_pct IS '전체 외국인 방문자 중 비율 (%)'""",
    # ── datalab_foreign_spending_country_share
    """CREATE TABLE IF NOT EXISTS datalab_foreign_spending_country_share (
    year_month_start character(7) NOT NULL,
    year_month_end character(7) NOT NULL,
    country text NOT NULL,
    spending_share_pct numeric(5,1)
)""",
    """CREATE INDEX IF NOT EXISTS datalab_foreign_spending_country_share_year_month_start_idx ON datalab_foreign_spending_country_share USING btree (year_month_start)""",
    """COMMENT ON TABLE datalab_foreign_spending_country_share IS '제주 외국인 관광소비 국가별 비율 (한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도), 연 단위 집계, 2026년은 01~10월). 원본에 없는 국가는 행 없음'""",
    """COMMENT ON COLUMN datalab_foreign_spending_country_share.year_month_start IS '집계 시작 연월 (YYYY-MM)'""",
    """COMMENT ON COLUMN datalab_foreign_spending_country_share.year_month_end IS '집계 종료 연월 (YYYY-MM)'""",
    """COMMENT ON COLUMN datalab_foreign_spending_country_share.country IS '국가 (팀 ijto_* 테이블 표기: 싱가폴, 호주)'""",
    """COMMENT ON COLUMN datalab_foreign_spending_country_share.spending_share_pct IS '전체 외국인 관광소비 중 비율 (%)'""",
    # ── datalab_foreign_easypay_country_share
    """CREATE TABLE IF NOT EXISTS datalab_foreign_easypay_country_share (
    year_month_start character(7) NOT NULL,
    year_month_end character(7) NOT NULL,
    country text NOT NULL,
    spending_share_pct numeric(5,1)
)""",
    """CREATE INDEX IF NOT EXISTS datalab_foreign_easypay_country_share_year_month_start_idx ON datalab_foreign_easypay_country_share USING btree (year_month_start)""",
    """COMMENT ON TABLE datalab_foreign_easypay_country_share IS '제주 외국인 간편결제 관광소비 국적별 비율 (한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도), 연 단위 집계, 2024-01~2026-10). 원본에 없는 국가는 행 없음'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_country_share.year_month_start IS '집계 시작 연월 (YYYY-MM)'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_country_share.year_month_end IS '집계 종료 연월 (YYYY-MM)'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_country_share.country IS '국가 (팀 ijto_* 테이블 표기: 싱가폴, 호주)'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_country_share.spending_share_pct IS '외국인 간편결제 소비 중 비율 (%)'""",
    # ── datalab_foreign_easypay_industry_monthly
    """CREATE TABLE IF NOT EXISTS datalab_foreign_easypay_industry_monthly (
    year_month character(7) NOT NULL,
    industry_large text NOT NULL,
    spending_krw bigint NOT NULL,
    is_filled boolean NOT NULL
)""",
    """CREATE INDEX IF NOT EXISTS datalab_foreign_easypay_industry_monthly_year_month_idx ON datalab_foreign_easypay_industry_monthly USING btree (year_month)""",
    """COMMENT ON TABLE datalab_foreign_easypay_industry_monthly IS '제주 외국인 간편결제 관광소비 업종(대분류)별 월별 (한국관광 데이터랩 외래객 지역별 방한현황(제주특별자치도), 2024-01~2026-10). 원본 천원 단위를 원으로 환산. industry_large=''전체'' 행은 총합. 원본에 없던 행은 0원으로 채우고 is_filled=true'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_industry_monthly.year_month IS '기준연월 (YYYY-MM), 팀 공통 키'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_industry_monthly.industry_large IS '업종 대분류 (''전체''는 총합 행)'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_industry_monthly.spending_krw IS '간편결제 소비금액 (원, 원본 천원×1000)'""",
    """COMMENT ON COLUMN datalab_foreign_easypay_industry_monthly.is_filled IS '원본에 행이 없어 0원으로 채운 행이면 true'""",
    # ── 기록에만 있던 표 (2026-12-21 DROP)
    "DROP TABLE IF EXISTS datalab_paid_attraction_monthly",
]


def upgrade() -> None:
    for sql in STATEMENTS:
        op.execute(sql)


def downgrade() -> None:
    raise RuntimeError("0004 는 되돌리지 않습니다: 팀 데이터가 든 표 6개가 지워집니다. 필요하면 새 번호 마이그레이션으로 고치세요.")
