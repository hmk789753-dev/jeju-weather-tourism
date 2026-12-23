"""관광 소비·외식 물가 테이블 ORM 모델 (2026-12-22 김경철). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from datetime import date

from sqlalchemy import CHAR, BigInteger, Boolean, Date, Integer, Numeric, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DatalabTourSpendingMonthly(Base):
    """제주 관광 총소비 월별 (한국관광 데이터랩). 업종 구분 없음, 구분이 4개(내국인/외국인/외지인/현지인)."""

    __tablename__ = "datalab_tour_spending_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="소비 주체 구분 (내국인/외국인/외지인/현지인)")
    category: Mapped[str] = mapped_column(Text, primary_key=True, comment="대분류 (관광총소비)")
    spending_krw: Mapped[int | None] = mapped_column(BigInteger, comment="관광 지출액 (원)")


class DatalabTourSpendingIndustryMonthly(Base):
    """제주 관광 소비액 월별·업종(대·중분류)별 (한국관광 데이터랩, 내국인/외국인). industry_large='전체' 행이 총합."""

    __tablename__ = "datalab_tour_spending_industry_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="내외국인 구분 (내국인/외국인)")
    industry_large: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종 대분류 (총합 행은 '전체')")
    industry_mid: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종 중분류 ('관광총소비'는 총합 행)")
    spending_krw: Mapped[int | None] = mapped_column(BigInteger, comment="관광 지출액 (원)")


class DatalabTourSpendingIndustryDaily(Base):
    """제주 관광 소비액 일별·업종(대·중분류)별 (한국관광 데이터랩, 내국인/외국인). 분석 API 전용, 화면에는 월별만 씀."""

    __tablename__ = "datalab_tour_spending_industry_daily"

    base_date: Mapped[date] = mapped_column(Date, primary_key=True, comment="기준일")
    year_month: Mapped[str] = mapped_column(CHAR(7), comment="기준연월 YYYY-MM")
    visitor_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="내외국인 구분 (내국인/외국인)")
    industry_large: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종 대분류 (총합 행은 '전체')")
    industry_mid: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종 중분류 ('관광총소비'는 총합 행)")
    spending_krw: Mapped[int] = mapped_column(BigInteger, comment="관광 지출액 (원)")
    is_filled: Mapped[bool] = mapped_column(Boolean, comment="원본에 행이 없어 0원으로 채운 행")


class BccardIndustrySpendingMonthly(Base):
    """BC카드 업종별 이용금액 월별 — 도민/내국인 관광객/외국인 관광객."""

    __tablename__ = "bccard_industry_spending_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    consumer_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="소비주체 구분 (도민/내국인 관광객/외국인 관광객)")
    industry_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종명")
    spending_krw: Mapped[int | None] = mapped_column(BigInteger, comment="소비금액 (원)")


class IjtoForeignSpendingCountryMonthly(Base):
    """국가별·업종별 외국인 카드 소비 (월, 제주관광공사). 한 조합에 여러 행(row_no) → 분석할 때 반드시 합계."""

    __tablename__ = "ijto_foreign_spending_country_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    industry: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종")
    country: Mapped[str] = mapped_column(Text, primary_key=True, comment="카드 발급 국가")
    row_no: Mapped[int] = mapped_column(SmallInteger, primary_key=True, comment="같은 연월·업종·국가 안의 원본 행 순번")
    use_count: Mapped[int] = mapped_column(Integer, comment="이용 건수")
    spending_krw: Mapped[int] = mapped_column(BigInteger, comment="소비 금액 (원)")


class DatalabForeignSpendingCountryShareMonthly(Base):
    """외국인 관광소비 국가별 비율 (월, 데이터랩, %). 업종 구분 없음, 원본에 없는 나라는 행 없음.
    여러 달을 합칠 때는 그 달 외국인 소비 금액으로 가중 평균. 열 정의는 db/migrations/versions/0007_foreign_country_monthly.py."""

    __tablename__ = "datalab_foreign_spending_country_share_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    country: Mapped[str] = mapped_column(Text, primary_key=True, comment="국가 ('기타' 포함)")
    spending_share_pct: Mapped[float] = mapped_column(Numeric(5, 1), comment="그 달 외국인 관광소비 중 비율 (%)")


class IjtoDiningPriceMonthly(Base):
    """제주 외식 물가 메뉴별 (월, 제주관광공사). 소비 변화 분해에서 물가 근사치로 씀."""

    __tablename__ = "ijto_dining_price_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    region: Mapped[str] = mapped_column(Text, primary_key=True, comment="지역")
    menu: Mapped[str] = mapped_column(Text, primary_key=True, comment="메뉴")
    price_krw: Mapped[int] = mapped_column(Integer, comment="가격 (원)")


class DatalabIndustryGenderAgeSpendingShare(Base):
    """제주시·서귀포시 업종별 관광소비 금액의 성별·연령별 구성비 (월, 데이터랩, %). 성별 행은 age_group='전체', 연령 행은 gender='전체'.
    내국인·외국인 구분 없음, 서귀포시 렌터카 없음. 열 정의는 db/migrations/versions/0005_industry_demand.py."""

    __tablename__ = "datalab_industry_gender_age_spending_share"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    sigungu_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="시군구명 (제주시/서귀포시)")
    industry_mid: Mapped[str] = mapped_column(Text, primary_key=True, comment="업종 중분류 ('관광총소비'는 총합 행)")
    gender: Mapped[str] = mapped_column(Text, primary_key=True, comment="성별 (남성/여성, 연령 행은 '전체')")
    age_group: Mapped[str] = mapped_column(Text, primary_key=True, comment="연령대 (10대~80대, 성별 행은 '전체')")
    share_pct: Mapped[float] = mapped_column(Numeric(5, 2), comment="구성비 (%) — 시군구·업종·월마다 연령 합 100")
    is_filled: Mapped[bool] = mapped_column(Boolean, comment="원본에 없는 연령 구간을 0으로 채운 행")


class DatalabRegionGenderAgeSpendingShare(Base):
    """읍면동별 관광소비 금액의 성별·연령별 구성비 (월, 데이터랩, %). 성별 행은 age_group='전체', 연령 행은 gender='전체'.
    내국인 카드 결제 기준이라 현지인(도민) 관광소비가 약 5% 섞여 있음. 열 정의는 db/migrations/versions/0003_region_gender_age.py."""

    __tablename__ = "datalab_region_gender_age_spending_share"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="기준연월 YYYY-MM")
    sigungu_name: Mapped[str] = mapped_column(Text, comment="시군구명 (제주시/서귀포시)")
    region_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="읍면동(행정동) 이름")
    adm_cd: Mapped[str] = mapped_column(CHAR(10), comment="행정동 코드")
    gender: Mapped[str] = mapped_column(Text, primary_key=True, comment="성별 (남성/여성, 연령 행은 '전체')")
    age_group: Mapped[str] = mapped_column(Text, primary_key=True, comment="연령대 (10대~80대, 성별 행은 '전체')")
    share_pct: Mapped[float] = mapped_column(Numeric(5, 2), comment="구성비 (%) — 읍면동·월마다 연령 합 100")
    is_filled: Mapped[bool] = mapped_column(Boolean, comment="원본에 없는 연령 구간을 0으로 채운 행")
