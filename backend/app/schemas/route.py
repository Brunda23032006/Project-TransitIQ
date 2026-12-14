from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RouteBase(BaseModel):
    route_number: str = Field(max_length=20, examples=["201"])
    route_name: str = Field(max_length=150, examples=["City Bus Stand - Chamundi Hill"])
    origin: str = Field(max_length=120, examples=["City Bus Stand (CBS)"])
    destination: str = Field(max_length=120, examples=["Chamundi Hill Temple"])
    distance_km: float = Field(default=12.0, ge=0.0, description="Route travel distance in kilometres")
    estimated_duration_min: int = Field(default=35, ge=1, description="Estimated duration in minutes")
    active: bool = True


class RouteCreate(RouteBase):
    pass


class RouteUpdate(BaseModel):
    """Every field optional - PUT applies only what is supplied."""

    route_name: str | None = Field(default=None, max_length=150)
    origin: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=120)
    distance_km: float | None = Field(default=None, ge=0.0)
    estimated_duration_min: int | None = Field(default=None, ge=1)
    active: bool | None = None


class StopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    stop_name: str
    sequence: int
    latitude: float | None = None
    longitude: float | None = None
    address: str | None = None
    is_active: bool = True


class RouteRead(RouteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class RouteDetail(RouteRead):
    stops: list[StopRead] = []


class StopCreate(BaseModel):
    stop_name: str = Field(max_length=120)
    sequence: int = Field(ge=1)
    latitude: float | None = None
    longitude: float | None = None
    address: str | None = None
    is_active: bool = True
