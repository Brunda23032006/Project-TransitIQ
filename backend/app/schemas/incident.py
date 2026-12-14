from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.incident import IncidentStatus


class IncidentBase(BaseModel):
    route_id: int | None = None
    stop_name: str | None = None
    title: str = Field(max_length=200)
    category: str = "other"
    severity: str = "medium"
    status: IncidentStatus = IncidentStatus.NEW
    resolution_notes: str | None = None
    is_conflict: bool = False
    conflict_details: str | None = None


class IncidentCreate(IncidentBase):
    pass


class IncidentUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    severity: str | None = None
    status: IncidentStatus | None = None
    resolution_notes: str | None = None
    is_conflict: bool | None = None
    conflict_details: str | None = None


class IncidentRead(IncidentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_count: int
    first_reported_at: datetime
    last_reported_at: datetime
