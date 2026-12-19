from sqlalchemy import Index, Integer, ForeignKey, Time, Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AvailabilityRule(Base):
    __tablename__ = "availability_rules"
    __table_args__ = (Index("ix_availability_rules_staff_day", "staff_id", "day_of_week"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Monday .. 6=Sunday
    start_time: Mapped[object] = mapped_column(Time, nullable=False)
    end_time: Mapped[object] = mapped_column(Time, nullable=False)


class AvailabilityException(Base):
    __tablename__ = "availability_exceptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), nullable=False)
    date: Mapped[object] = mapped_column(Date, nullable=False)
    exception_type: Mapped[str] = mapped_column(String, nullable=False)  # "CLOSED" | "CUSTOM_HOURS"
    start_time: Mapped[object] = mapped_column(Time, nullable=True)
    end_time: Mapped[object] = mapped_column(Time, nullable=True)
