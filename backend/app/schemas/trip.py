from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.trip import TripStatus


class TripBase(BaseModel):
    route_id: int
    bus_id: int | None = None
    scheduled_departure: datetime
    scheduled_arrival: datetime
    actual_departure: datetime | None = None
    actual_arrival: datetime | None = None
    status: TripStatus = TripStatus.SCHEDULED

    @model_validator(mode="after")
    def check_arrival_after_departure(self) -> "TripBase":
        if self.scheduled_arrival <= self.scheduled_departure:
            raise ValueError("scheduled_arrival must be after scheduled_departure")
        if (
            self.actual_departure is not None
            and self.actual_arrival is not None
            and self.actual_arrival <= self.actual_departure
        ):
            raise ValueError("actual_arrival must be after actual_departure")
        return self


class TripCreate(TripBase):
    pass


class TripUpdate(BaseModel):
    bus_id: int | None = None
    scheduled_departure: datetime | None = None
    scheduled_arrival: datetime | None = None
    actual_departure: datetime | None = None
    actual_arrival: datetime | None = None
    status: TripStatus | None = None


class TripRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    bus_id: int | None
    scheduled_departure: datetime
    scheduled_arrival: datetime
    actual_departure: datetime | None
    actual_arrival: datetime | None
    status: TripStatus
    created_at: datetime
    # Computed on the model, not stored. See models/trip.py.
    departure_delay_minutes: float | None = Field(
        default=None, description="Positive means the bus departed late"
    )
    arrival_delay_minutes: float | None = None


# ---------------------------------------------------------------------------
# Buses - the fleet that runs the trips
# ---------------------------------------------------------------------------


class BusBase(BaseModel):
    registration_number: str = Field(max_length=20, examples=["BUS-1042"])
    model: str = Field(max_length=80, examples=["Volvo B8L"])
    capacity: int = Field(gt=0, le=300, examples=[85])
    active: bool = True


class BusCreate(BusBase):
    pass


class BusUpdate(BaseModel):
    model: str | None = Field(default=None, max_length=80)
    capacity: int | None = Field(default=None, gt=0, le=300)
    active: bool | None = None


class BusRead(BusBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
