from pydantic import BaseModel, ConfigDict


class BusinessCreate(BaseModel):
    name: str
    timezone: str  # IANA timezone string, e.g. "America/Tijuana"


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    timezone: str
    settings: dict
