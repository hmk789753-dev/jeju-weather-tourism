"""달 기준표 ORM 모델 (2026-12-21 김경철). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from sqlalchemy import CHAR, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DimMonth(Base):
    """연월마다 연·월·계절(봄 3~5 / 여름 6~8 / 가을 9~11 / 겨울 12~2)·그달 날수."""

    __tablename__ = "dim_month"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월 YYYY-MM")
    year: Mapped[int | None] = mapped_column(SmallInteger)
    month: Mapped[int | None] = mapped_column(SmallInteger)
    season: Mapped[str | None] = mapped_column(Text)
    days_in_month: Mapped[int | None] = mapped_column(SmallInteger)
