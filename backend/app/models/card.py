"""카드 매출 테이블 ORM 모델 (2026-12-21 최글라라). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from sqlalchemy import CHAR, BigInteger, Text, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CardRegionIndustrySales(Base):
    """읍면동·업종별 카드 매출액과 이용건수 (도민/내국인 관광객, 2020-01~). 같은 연월·구분·읍면동·업종에 여러 행이 있음."""

    __tablename__ = "card_region_industry_sales"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="행 번호")
    year_month: Mapped[str] = mapped_column(CHAR(7), comment="기준연월 YYYY-MM")
    consumer_type: Mapped[str] = mapped_column(Text, comment="관광객 구분 (도민/내국인 관광객)")
    region_name: Mapped[str] = mapped_column(Text, comment="읍면동 이름")
    adm_cd: Mapped[str] = mapped_column(VARCHAR(10), comment="행정동 코드")
    industry_name: Mapped[str] = mapped_column(Text, comment="업종명")
    sales_krw: Mapped[int | None] = mapped_column(BigInteger, comment="카드 매출액 (원)")
    txn_cnt: Mapped[int | None] = mapped_column(BigInteger, comment="카드 이용건수 (건)")
