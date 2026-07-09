from pydantic import BaseModel, ConfigDict


class StaffCreate(BaseModel):
    business_id: int
    name: str


class StaffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    name: str
    is_active: bool
