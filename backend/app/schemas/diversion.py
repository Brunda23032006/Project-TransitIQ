from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.diversion import DiversionStatus, DiversionType


class DiversionSkippedStopCreate(BaseModel):
    stop_id: int
    stop_name: str
    alternative_stop_name: str | None = None
    alternative_stop_id: int | None = None
    notes: str | None = None


class DiversionSkippedStopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    diversion_id: int
    stop_id: int
    stop_name: str
    alternative_stop_name: str | None = None
    alternative_stop_id: int | None = None
    notes: str | None = None


class DiversionTempStopCreate(BaseModel):
    stop_name: str
    sequence: int
    latitude: float
    longitude: float
    address: str | None = None


class DiversionTempStopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    diversion_id: int
    stop_name: str
    sequence: int
    latitude: float
    longitude: float
    address: str | None = None


class DiversionBase(BaseModel):
    route_id: int
    title: str = Field(max_length=200, examples=["Dasara Procession Sayyaji Rao Road Diversion"])
    reason: str = Field(examples=["Annual Dasara procession and chariot movement"])
    diversion_type: DiversionType = DiversionType.ROAD_CLOSURE
    status: DiversionStatus = DiversionStatus.DRAFT
    start_time: datetime
    end_time: datetime
    summary: str | None = None
    extra_distance_km: float = 0.0
    extra_duration_min: int = 0


class DiversionCreate(DiversionBase):
    skipped_stops: list[DiversionSkippedStopCreate] = []
    temporary_stops: list[DiversionTempStopCreate] = []


class DiversionUpdate(BaseModel):
    title: str | None = None
    reason: str | None = None
    diversion_type: DiversionType | None = None
    status: DiversionStatus | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    summary: str | None = None
    extra_distance_km: float | None = None
    extra_duration_min: int | None = None


class DiversionRead(DiversionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    route_number: str | None = None
    route_name: str | None = None
    skipped_stops: list[DiversionSkippedStopRead] = []
    temporary_stops: list[DiversionTempStopRead] = []
