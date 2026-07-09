from datetime import time
from pydantic import BaseModel


class AvailabilitySlotResponse(BaseModel):
    start_at_utc: str
    end_at_utc: str
    start_at_local: str
    end_at_local: str


class AvailabilityRuleCreate(BaseModel):
    staff_id: int
    day_of_week: int  # 0=Monday .. 6=Sunday
    start_time: time
    end_time: time


class AvailabilityRuleResponse(BaseModel):
    id: int
    staff_id: int
    day_of_week: int
    start_time: time
    end_time: time

    class Config:
        from_attributes = True
