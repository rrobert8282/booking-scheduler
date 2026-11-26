from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class BookingCreate(BaseModel):
    """
    Create a new booking. `start_at_utc` should be one of the exact
    `start_at_utc` values returned by GET /availability - the server
    computes `end_at` from the service's duration and validates the
    slot is still open before confirming.
    """
    business_id: int
    staff_id: int
    service_id: int
    client_name: str
    client_email: EmailStr
    client_phone: str | None = None
    start_at_utc: datetime = Field(
        ..., description="UTC start time, typically copied from an /availability response"
    )
    custom_fields: dict = Field(
        default_factory=dict,
        description="Arbitrary business-specific data (e.g. {'notes': 'first-time client'})",
    )


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    staff_id: int
    service_id: int
    client_name: str
    client_email: str
    client_phone: str | None
    start_at: datetime
    end_at: datetime
    status: str
    custom_fields: dict


class BookingRescheduleRequest(BaseModel):
    new_start_at_utc: datetime = Field(
        ..., description="New UTC start time, typically copied from an /availability response"
    )


class BookingListItem(BookingResponse):
    """A booking in the business's own list, with the names a front desk reads."""
    service_name: str
    staff_name: str
