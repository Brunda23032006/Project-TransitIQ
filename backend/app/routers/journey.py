from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from datetime import datetime

from app.db.database import get_db
from app.models import Diversion, DiversionStatus
from app.services import journey_service

router = APIRouter(prefix="/journey", tags=["Journey Planner"])


@router.get("/plan", summary="Plan journey between origin and destination")
def plan_journey(
    origin: str = Query(..., description="Boarding stop name", examples=["City Bus Stand (CBS)"]),
    destination: str = Query(..., description="Destination stop name", examples=["Chamundi Hill Temple"]),
    db: Session = Depends(get_db),
):
    journeys = journey_service.find_journeys(db, origin, destination)
    return {
        "origin_query": origin,
        "destination_query": destination,
        "options_count": len(journeys),
        "journeys": journeys,
    }


@router.get("/stops", summary="List all distinct bus stops with coordinates")
def list_journey_stops(db: Session = Depends(get_db)):
    return journey_service.get_all_distinct_stops(db)


@router.get("/fare", summary="Calculate official fare by distance")
def calculate_fare_endpoint(
    distance_km: float = Query(..., ge=0.0, description="Journey distance in kilometres")
):
    try:
        fare = journey_service.calculate_fare(distance_km)
        return {
            "distance_km": distance_km,
            "fare": fare,
            "currency": "INR",
            "formatted": f"₹{fare:.2f}",
            "rate_per_km": 3.50,
            "minimum_fare": 5.00,
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/alerts", summary="Retrieve active passenger service alerts and disruptions")
def get_service_alerts(db: Session = Depends(get_db)):
    now = datetime.now()
    active_diversions = (
        db.execute(
            select(Diversion)
            .where(
                Diversion.status == DiversionStatus.ACTIVE,
                Diversion.start_time <= now,
                Diversion.end_time >= now,
            )
            .order_by(Diversion.start_time.desc())
        )
        .scalars()
        .all()
    )

    alerts = []
    for d in active_diversions:
        alerts.append(
            {
                "id": d.id,
                "route_id": d.route_id,
                "title": d.title,
                "reason": d.reason,
                "type": d.diversion_type.value,
                "start_time": d.start_time.isoformat(),
                "end_time": d.end_time.isoformat(),
                "summary": d.summary,
                "extra_duration_min": d.extra_duration_min,
                "skipped_stops": [
                    {
                        "stop_name": s.stop_name,
                        "alternative_stop": s.alternative_stop_name,
                        "notes": s.notes,
                    }
                    for s in d.skipped_stops
                ],
                "temporary_stops": [
                    {
                        "stop_name": ts.stop_name,
                        "latitude": ts.latitude,
                        "longitude": ts.longitude,
                        "address": ts.address,
                    }
                    for ts in d.temporary_stops
                ],
            }
        )

    return {
        "timestamp": now.isoformat(),
        "active_alerts_count": len(alerts),
        "alerts": alerts,
    }
