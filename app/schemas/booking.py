from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


def as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]  # no timezone means UTC


class BookingCreate(BaseModel):
    business_id: int
    staff_id: int
    service_id: int
    client_name: str = Field(min_length=1, max_length=200)
    client_email: EmailStr
    client_phone: str | None = Field(default=None, max_length=50)
    start_at_utc: UtcDatetime
    custom_fields: dict = Field(default_factory=dict)


class BookingRescheduleRequest(BaseModel):
    new_start_at_utc: UtcDatetime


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


class BookingListItem(BookingResponse):
    service_name: str
    staff_name: str
