from datetime import time
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


class AvailabilitySlotResponse(BaseModel):
    start_at_utc: str
    end_at_utc: str
    start_at_local: str
    end_at_local: str


class WorkingHours(BaseModel):
    day_of_week: int = Field(ge=0, le=6, description="0=Monday .. 6=Sunday")
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def check_times(self) -> Self:
        if self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("Times are local to the business and take no timezone")
        if self.start_time >= self.end_time:
            raise ValueError("start_time must be before end_time")
        return self


class AvailabilityRuleCreate(WorkingHours):
    staff_id: int


def check_days(week: list[WorkingHours]) -> list[WorkingHours]:
    if len({day.day_of_week for day in week}) < len(week):
        raise ValueError("Each day can appear only once")
    return week


WorkingWeek = Annotated[list[WorkingHours], AfterValidator(check_days)]


class AvailabilityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    staff_id: int
    day_of_week: int
    start_time: time
    end_time: time
