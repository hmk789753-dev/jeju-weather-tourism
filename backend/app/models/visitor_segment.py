"""입도객 세부(집단별) 테이블 ORM 모델 (2026-12-21 김경철). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음.
출처: 제주관광빅데이터플랫폼 (월 단위). 누게 오맨 탭의 집단별 계절 지수에 씁니다."""
from sqlalchemy import CHAR, Integer, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ForeignVisitorCountryMonthly(Base):
    """국가별 외국인 입도객 (월)."""

    __tablename__ = "ijto_foreign_visitor_country_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    region_group: Mapped[str] = mapped_column(Text, primary_key=True, comment="대륙/지역")
    country: Mapped[str] = mapped_column(Text, primary_key=True, comment="국가")
    visitors: Mapped[int] = mapped_column(Integer, comment="입도객 수(명)")


class DomesticVisitorPurposeMonthly(Base):
    """방문 목적별 내국인 입도객 (월)."""

    __tablename__ = "ijto_domestic_visitor_purpose_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    purpose: Mapped[str] = mapped_column(Text, primary_key=True, comment="방문 목적")
    visitors: Mapped[int] = mapped_column(Integer, comment="입도객 수(명)")


class DomesticVisitorTypeMonthly(Base):
    """방문 형태별 내국인 입도객 (월, 개별/패키지 등)."""

    __tablename__ = "ijto_domestic_visitor_type_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    type_group: Mapped[str] = mapped_column(Text, primary_key=True, comment="관광 구분")
    travel_type: Mapped[str] = mapped_column(Text, primary_key=True, comment="방문 형태")
    visitors: Mapped[int] = mapped_column(Integer, comment="입도객 수(명)")


class VisitorGenderAgeMonthly(Base):
    """제주 방문객 성별·연령대 (월)."""

    __tablename__ = "ijto_visitor_gender_age_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    gender: Mapped[str] = mapped_column(Text, primary_key=True, comment="성별 M/W")
    age_group: Mapped[int] = mapped_column(SmallInteger, primary_key=True, comment="연령대 (10=10대 … 70=70대 이상)")
    visitors: Mapped[int] = mapped_column(Integer, comment="방문객 수(명)")


class VisitorOriginSigunguMonthly(Base):
    """제주 방문 관광객 거주지 분포 (월 × 거주 시군구). 통신 기반 방문 건수라 사람 수가 아님."""

    __tablename__ = "ijto_visitor_origin_sigungu_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    origin_sido: Mapped[str] = mapped_column(Text, comment="거주 시도")
    origin_sigungu_cd: Mapped[str] = mapped_column(Text, primary_key=True, comment="거주 시군구 코드")
    origin_sigungu: Mapped[str] = mapped_column(Text, comment="거주 시군구")
    visitors: Mapped[int] = mapped_column(Integer, comment="방문 관광객 수(명)")


class CruiseForeignCountryMonthly(Base):
    """외국인 크루즈 승객 국가별 (월, 입항한 달 기준). 2024-01 전은 0으로 적재돼 있어 쓰지 않음."""

    __tablename__ = "ijto_cruise_foreign_country_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월")
    country: Mapped[str] = mapped_column(Text, primary_key=True, comment="국가")
    passengers: Mapped[int] = mapped_column(Integer, comment="크루즈 입국자 수(명)")


class CruiseShipMonthly(Base):
    """크루즈 선박별 승객 (월). 같은 배도 해마다 이름 표기가 다름 → services/cruise_service.py 에서 합침."""

    __tablename__ = "ijto_cruise_ship_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="입항 연월")
    ship_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="선박명")
    total_passengers: Mapped[int] = mapped_column(Integer, comment="총 승객")
    korean_passengers: Mapped[int] = mapped_column(Integer, comment="한국인 승객")
    foreign_passengers: Mapped[int] = mapped_column(Integer, comment="외국인 승객")
