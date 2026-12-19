from pydantic import BaseModel, ConfigDict, Field


class BusinessSettings(BaseModel):
    """The settings this API uses. Others stored on the business are ignored, so they never become public."""

    slot_increment_minutes: int = Field(default=15, ge=1, le=1440)
    cancellation_window_hours: int = Field(default=0, ge=0, le=8760)


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    timezone: str
    settings: BusinessSettings
