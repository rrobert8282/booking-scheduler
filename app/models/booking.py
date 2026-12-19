from datetime import datetime, timezone

from sqlalchemy import String, Integer, ForeignKey, DateTime, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (Index("ix_bookings_business_start", "business_id", "start_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), nullable=False)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), nullable=False)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), nullable=False)

    client_name: Mapped[str] = mapped_column(String, nullable=False)
    client_email: Mapped[str] = mapped_column(String, nullable=False)
    client_phone: Mapped[str] = mapped_column(String, nullable=True)

    start_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    status: Mapped[str] = mapped_column(String, nullable=False, server_default="confirmed")
    cancelled_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=True)
    rescheduled_from_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), nullable=True)

    custom_fields: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    # Set here because the column's database default is fixed at migration time.
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default="now()"
    )
