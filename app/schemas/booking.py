from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr


class BookingCreate(BaseModel):
    business_id: int
    staff_id: int
    service_id: int
    client_name: str
    client_email: EmailStr
    client_phone: str | None = None
    start_at_utc: datetime  # client picks a slot from /availability, sends its start_at_utc back
    custom_fields: dict = {}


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
    new_start_at_utc: datetime
