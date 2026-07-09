from datetime import time
from pydantic import BaseModel, ConfigDict, Field


class AvailabilitySlotResponse(BaseModel):
    """
    An open booking slot. Both UTC and business-local representations
    are provided so a client can render local time correctly without
    doing its own timezone math.
    """
    start_at_utc: str
    end_at_utc: str
    start_at_local: str
    end_at_local: str


class AvailabilityRuleCreate(BaseModel):
    staff_id: int
    day_of_week: int = Field(..., ge=0, le=6, description="0=Monday .. 6=Sunday")
    start_time: time
    end_time: time


class AvailabilityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    staff_id: int
    day_of_week: int
    start_time: time
    end_time: time
