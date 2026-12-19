import json
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


def as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]  # no timezone means UTC


MAX_CUSTOM_FIELDS = 20
MAX_CUSTOM_FIELDS_LENGTH = 4000


def check_custom_fields(fields: dict) -> dict:
    if len(fields) > MAX_CUSTOM_FIELDS:
        raise ValueError(f"At most {MAX_CUSTOM_FIELDS} custom fields are allowed")
    if len(json.dumps(fields)) > MAX_CUSTOM_FIELDS_LENGTH:
        raise ValueError(f"Custom fields may take at most {MAX_CUSTOM_FIELDS_LENGTH} characters as JSON")
    return fields


class BookingCreate(BaseModel):
    business_id: int
    staff_id: int
    service_id: int
    client_name: str = Field(min_length=1, max_length=200)
    client_email: EmailStr
    client_phone: str | None = Field(default=None, max_length=50)
    start_at_utc: UtcDatetime
    custom_fields: Annotated[dict, AfterValidator(check_custom_fields)] = Field(default_factory=dict)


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
