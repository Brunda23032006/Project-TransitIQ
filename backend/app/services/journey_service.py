"""Journey planning, route discovery, and fare calculation engine for TransitIQ.

Fare rule:
    fare = max(5.0, distance_km * 3.50)
    zero distance = 0.0
    negative distance is rejected
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Diversion, DiversionStatus, Route, Stop


def calculate_fare(distance_km: float) -> float:
    """Calculate journey bus fare in Indian Rupees (INR / ₹).

    Rules:
    - 0 km = ₹0.00
    - Negative distance is rejected
    - ₹3.50 per kilometre
    - Minimum fare: ₹5.00 for journeys up to and including 1.0 km
    - Formula: max(5.0, distance_km * 3.5)
    """
    if distance_km < 0:
        raise ValueError("Journey distance cannot be negative")
    if distance_km == 0:
        return 0.0
    return round(max(5.0, distance_km * 3.50), 2)


def get_all_distinct_stops(db: Session) -> list[dict]:
    """Retrieve all unique stop names with coordinates for search auto-completion."""
    stops = (
        db.execute(
            select(Stop.stop_name, Stop.latitude, Stop.longitude, Stop.address)
            .where(Stop.is_active.is_(True))
            .distinct()
            .order_by(Stop.stop_name)
        )
        .all()
    )
    # Deduplicate by stop_name while preserving first coordinate
    seen = set()
    result = []
    for s in stops:
        if s.stop_name not in seen:
            seen.add(s.stop_name)
            result.append(
                {
                    "stop_name": s.stop_name,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "address": s.address,
                }
            )
    return result


def find_journeys(
    db: Session,
    origin_name: str,
    destination_name: str,
) -> list[dict]:
    """Find valid bus journeys between origin and destination stops.

    Validates:
    - Origin and destination exist along the same route
    - Destination occurs AFTER origin in the route's stop sequence
    - Calculates proportional journey distance and duration
    - Checks for active diversions and skipped stops
    - Computes official fare
    """
    origin_clean = origin_name.strip().lower()
    dest_clean = destination_name.strip().lower()

    if not origin_clean or not dest_clean:
        return []

    # Load all active routes with their ordered stops and diversions
    routes = (
        db.execute(
            select(Route)
            .options(
                selectinload(Route.stops),
                selectinload(Route.diversions).selectinload(Diversion.skipped_stops),
                selectinload(Route.diversions).selectinload(Diversion.temporary_stops),
            )
            .where(Route.active.is_(True))
        )
        .scalars()
        .all()
    )

    journeys = []
    now = datetime.now()

    for route in routes:
        stops = sorted(route.stops, key=lambda s: s.sequence)
        origin_idx = None
        dest_idx = None

        for idx, stop in enumerate(stops):
            s_name = stop.stop_name.lower()
            if origin_clean in s_name or s_name in origin_clean:
                if origin_idx is None:
                    origin_idx = idx
            if dest_clean in s_name or s_name in dest_clean:
                if dest_idx is None and origin_idx is not None and idx > origin_idx:
                    dest_idx = idx

        # Valid journey found: destination must occur AFTER origin in stop sequence
        if origin_idx is not None and dest_idx is not None and dest_idx > origin_idx:
            journey_stops = stops[origin_idx : dest_idx + 1]
            total_stops_in_route = max(1, len(stops) - 1)
            stops_traversed = dest_idx - origin_idx

            # Proportional journey distance based on route total distance
            ratio = stops_traversed / total_stops_in_route
            journey_distance_km = round(route.distance_km * ratio, 1)
            journey_duration_min = max(5, int(round(route.estimated_duration_min * ratio)))

            # Active diversions affecting this route
            active_diversions = [
                d
                for d in route.diversions
                if d.status == DiversionStatus.ACTIVE
                and d.start_time <= now <= d.end_time
            ]

            disruption_info = None
            affected_stops_in_journey = []

            for d in active_diversions:
                skipped_ids = {ss.stop_id for ss in d.skipped_stops}
                skipped_in_this_journey = [
                    s for s in journey_stops if s.id in skipped_ids
                ]
                if skipped_in_this_journey:
                    affected_stops_in_journey.extend(
                        [
                            {
                                "stop_id": s.id,
                                "stop_name": s.stop_name,
                                "alternative_stop": next(
                                    (
                                        ss.alternative_stop_name
                                        for ss in d.skipped_stops
                                        if ss.stop_id == s.id
                                    ),
                                    None,
                                ),
                            }
                            for s in skipped_in_this_journey
                        ]
                    )
                    disruption_info = {
                        "diversion_id": d.id,
                        "title": d.title,
                        "reason": d.reason,
                        "summary": d.summary,
                        "extra_duration_min": d.extra_duration_min,
                    }
                    journey_duration_min += d.extra_duration_min
                    journey_distance_km += d.extra_distance_km

            fare = calculate_fare(journey_distance_km)

            journeys.append(
                {
                    "route_id": route.id,
                    "route_number": route.route_number,
                    "route_name": route.route_name,
                    "origin_stop": journey_stops[0].stop_name,
                    "destination_stop": journey_stops[-1].stop_name,
                    "stops_count": len(journey_stops),
                    "stops": [
                        {
                            "id": s.id,
                            "stop_name": s.stop_name,
                            "sequence": s.sequence,
                            "latitude": s.latitude,
                            "longitude": s.longitude,
                            "address": s.address,
                            "is_skipped": any(
                                aff["stop_id"] == s.id for aff in affected_stops_in_journey
                            ),
                        }
                        for s in journey_stops
                    ],
                    "distance_km": journey_distance_km,
                    "estimated_duration_min": journey_duration_min,
                    "fare": fare,
                    "has_disruption": bool(disruption_info),
                    "disruption": disruption_info,
                    "affected_stops": affected_stops_in_journey,
                }
            )

    # Sort journeys: undisrupted first, then by duration
    journeys.sort(key=lambda j: (j["has_disruption"], j["estimated_duration_min"]))
    return journeys
