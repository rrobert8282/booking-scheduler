from pydantic import BaseModel, ConfigDict


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    timezone: str
    settings: dict
