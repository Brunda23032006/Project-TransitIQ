"""Generates the processed TransitIQ Mysore city bus dataset that seed_database.py loads.

    python scripts/process_dataset.py [--seed N] [--days N]

Writes five CSVs plus a manifest to data/processed/.
Features authentic Mysore City Bus (KSRTC) routes, stops with GPS coordinates,
realistic trip schedules, and multi-category commuter feedback.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = SCRIPT_DIR.parent / "data" / "processed"

RANDOM_SEED = 20260916
HISTORY_DAYS = 180

FIELDNAMES = {
    "routes": [
        "route_number",
        "route_name",
        "origin",
        "destination",
        "distance_km",
        "estimated_duration_min",
        "active",
    ],
    "stops": [
        "route_number",
        "stop_name",
        "sequence",
        "latitude",
        "longitude",
        "address",
        "is_active",
    ],
    "buses": ["registration_number", "model", "capacity", "active"],
    "trips": [
        "route_number",
        "registration_number",
        "scheduled_departure",
        "scheduled_arrival",
        "actual_departure",
        "actual_arrival",
        "status",
    ],
    "feedback": [
        "route_number",
        "scheduled_departure",
        "registration_number",
        "overall_rating",
        "punctuality_rating",
        "cleanliness_rating",
        "crowding_rating",
        "driver_behavior_rating",
        "category",
        "comment",
        "submitted_at",
    ],
}

# ---------------------------------------------------------------------------
# Mysore City Bus Network Definition
# ---------------------------------------------------------------------------

ROUTES = [
    {
        "route_number": "201",
        "route_name": "City Bus Stand - Chamundi Hill",
        "origin": "City Bus Stand (CBS)",
        "destination": "Chamundi Hill Temple",
        "distance_km": 13.5,
        "estimated_duration_min": 35,
        "active": True,
        "base_rating": 2.4,  # Heavily crowded tourist & pilgrim route
        "trend": -0.85,
        "feedback_per_day": 12,
        "run_minutes": 35,
        "issues": {
            "crowding": 5.5,
            "punctuality": 3.0,
            "cleanliness": 2.0,
            "service_driver": 1.5,
            "route_stop": 1.5,
            "other": 1.5,
        },
        "delay_minutes": 10,
    },
    {
        "route_number": "119",
        "route_name": "City Bus Stand - Infosys / Hebbal",
        "origin": "City Bus Stand (CBS)",
        "destination": "Infosys Shobha Gate",
        "distance_km": 14.8,
        "estimated_duration_min": 40,
        "active": True,
        "base_rating": 2.6,
        "trend": -0.7,
        "feedback_per_day": 8.5,
        "run_minutes": 40,
        "issues": {
            "crowding": 4.5,
            "punctuality": 4.5,
            "cleanliness": 1.5,
            "service_driver": 1.5,
            "route_stop": 1.0,
            "other": 1.5,
        },
        "delay_minutes": 8,
    },
    {
        "route_number": "62",
        "route_name": "City Bus Stand - Kuvempunagar Depot",
        "origin": "City Bus Stand (CBS)",
        "destination": "Kuvempunagar Bus Depot",
        "distance_km": 8.5,
        "estimated_duration_min": 25,
        "active": True,
        "base_rating": 3.8,
        "trend": 0.05,
        "feedback_per_day": 6.0,
        "run_minutes": 25,
        "issues": {
            "crowding": 2.5,
            "punctuality": 2.5,
            "cleanliness": 2.0,
            "service_driver": 2.0,
            "route_stop": 1.0,
            "other": 1.5,
        },
        "delay_minutes": 3,
    },
    {
        "route_number": "95",
        "route_name": "City Bus Stand - Vijayanagar 4th Stage",
        "origin": "City Bus Stand (CBS)",
        "destination": "Vijayanagar 4th Stage",
        "distance_km": 11.2,
        "estimated_duration_min": 30,
        "active": True,
        "base_rating": 3.4,
        "trend": 0.5,
        "feedback_per_day": 5.5,
        "run_minutes": 30,
        "issues": {
            "crowding": 3.0,
            "punctuality": 2.5,
            "cleanliness": 1.5,
            "service_driver": 1.5,
            "route_stop": 1.0,
            "other": 2.0,
        },
        "delay_minutes": 4,
    },
    {
        "route_number": "116",
        "route_name": "City Bus Stand - Srirangapatna",
        "origin": "City Bus Stand (CBS)",
        "destination": "Srirangapatna Bus Stand",
        "distance_km": 16.0,
        "estimated_duration_min": 42,
        "active": True,
        "base_rating": 3.1,
        "trend": -0.2,
        "feedback_per_day": 7.0,
        "run_minutes": 42,
        "issues": {
            "crowding": 3.0,
            "punctuality": 4.0,
            "cleanliness": 2.0,
            "service_driver": 2.5,
            "route_stop": 1.5,
            "other": 1.5,
        },
        "delay_minutes": 7,
    },
    {
        "route_number": "150",
        "route_name": "City Bus Stand - Bogadi 2nd Stage",
        "origin": "City Bus Stand (CBS)",
        "destination": "Bogadi Ring Road Junction",
        "distance_km": 9.8,
        "estimated_duration_min": 28,
        "active": True,
        "base_rating": 3.6,
        "trend": 0.3,
        "feedback_per_day": 5.0,
        "run_minutes": 28,
        "issues": {
            "crowding": 3.0,
            "punctuality": 2.0,
            "cleanliness": 1.5,
            "service_driver": 1.5,
            "route_stop": 1.0,
            "other": 2.0,
        },
        "delay_minutes": 3,
    },
    {
        "route_number": "135",
        "route_name": "City Bus Stand - J.P. Nagar / Vidyaranyapuram",
        "origin": "City Bus Stand (CBS)",
        "destination": "J.P. Nagar Last Bus Stand",
        "distance_km": 7.6,
        "estimated_duration_min": 22,
        "active": True,
        "base_rating": 3.3,
        "trend": -0.1,
        "feedback_per_day": 5.5,
        "run_minutes": 22,
        "issues": {
            "crowding": 2.5,
            "punctuality": 2.5,
            "cleanliness": 3.0,
            "service_driver": 3.0,
            "route_stop": 1.0,
            "other": 1.5,
        },
        "delay_minutes": 4,
    },
    {
        "route_number": "10",
        "route_name": "City Bus Stand - Bannimantap HUDCO",
        "origin": "City Bus Stand (CBS)",
        "destination": "Bannimantap HUDCO",
        "distance_km": 6.2,
        "estimated_duration_min": 20,
        "active": True,
        "base_rating": 3.0,
        "trend": -0.6,
        "feedback_per_day": 5.0,
        "run_minutes": 20,
        "issues": {
            "crowding": 4.0,
            "punctuality": 3.5,
            "cleanliness": 2.0,
            "service_driver": 2.0,
            "route_stop": 1.0,
            "other": 1.5,
        },
        "delay_minutes": 6,
    },
    {
        "route_number": "202",
        "route_name": "City Bus Stand - KRS Dam (Brindavan Gardens)",
        "origin": "City Bus Stand (CBS)",
        "destination": "KRS Dam / Brindavan Gardens",
        "distance_km": 19.5,
        "estimated_duration_min": 48,
        "active": True,
        "base_rating": 3.95,
        "trend": 0.1,
        "feedback_per_day": 6.0,
        "run_minutes": 48,
        "issues": {
            "crowding": 3.0,
            "punctuality": 2.0,
            "cleanliness": 1.5,
            "service_driver": 1.5,
            "route_stop": 1.0,
            "other": 2.0,
        },
        "delay_minutes": 4,
    },
    {
        "route_number": "301",
        "route_name": "Outer Ring Road Circular (Limited Service)",
        "origin": "City Bus Stand (CBS)",
        "destination": "City Bus Stand (CBS)",
        "distance_km": 22.0,
        "estimated_duration_min": 55,
        "active": False,
        "base_rating": 3.2,
        "trend": -0.5,
        "feedback_per_day": 0.4,
        "run_minutes": 55,
        "issues": {
            "crowding": 2.0,
            "punctuality": 4.5,
            "cleanliness": 2.0,
            "service_driver": 2.0,
            "route_stop": 2.0,
            "other": 2.0,
        },
        "delay_minutes": 8,
    },
]

MYSORE_STOPS: dict[str, list[tuple[str, float, float, str]]] = {
    "201": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 23, K.R. Circle"),
        ("Mysore Palace", 12.3052, 76.6552, "Varaha Gate, Palace South"),
        ("Hardinge Circle", 12.3081, 76.6593, "Jayachamarajendra Wadiyar Circle"),
        ("Mysore Zoo", 12.3022, 76.6644, "Sri Chamarajendra Zoological Gardens"),
        ("Race Course", 12.2965, 76.6675, "Mysore Race Club / Golf Club"),
        ("Administrative Training Institute", 12.2921, 76.6730, "Lalitha Mahal Road"),
        ("Chamundi Hill Foothills", 12.2850, 76.6780, "Tavarekatte Step Entrance"),
        ("Nandi Cross", 12.2785, 76.6755, "Nandi Monolith Bull Cross"),
        ("Chamundi Hill Temple", 12.2727, 76.6710, "Sri Chamundeshwari Temple Summit"),
    ],
    "119": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 2, K.R. Circle"),
        ("Mysore Railway Station", 12.3148, 76.6445, "Station Road, Medar Block"),
        ("Metropole Circle", 12.3115, 76.6402, "Jhansi Lakshmibai Road"),
        ("Vani Vilas Water Works", 12.3210, 76.6340, "VV Mohalla / Temple Road"),
        ("Gokulam 3rd Stage", 12.3290, 76.6235, "Temple Road, Gokulam"),
        ("Vijayanagar Water Tank", 12.3360, 76.6120, "Vijayanagar 1st Stage"),
        ("Sankranthi Circle", 12.3435, 76.6080, "Sankranthi Circle, Hebbal"),
        ("Hebbal Industrial Area", 12.3510, 76.6030, "Hebbal Industrial Sub-division"),
        ("Infosys Shobha Gate", 12.3582, 76.5980, "Infosys Campus Gate 1"),
    ],
    "62": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 14"),
        ("Sanskrit Pathashala", 12.3045, 76.6480, "Sayyaji Rao Road"),
        ("Ramaswamy Circle", 12.3028, 76.6432, "Ramaswamy Circle"),
        ("Chamarajapuram", 12.2980, 76.6380, "Railway Gate"),
        ("Ballal Circle", 12.2930, 76.6350, "Ashoka Circle"),
        ("Ashokapuram", 12.2890, 76.6310, "Police Station"),
        ("Kuvempunagar Complex", 12.2858, 76.6264, "Navodaya Complex"),
        ("Kuvempunagar Bus Depot", 12.2810, 76.6220, "Depot 3"),
    ],
    "95": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 8"),
        ("Ramaswamy Circle", 12.3028, 76.6432, "Ramaswamy Circle"),
        ("Saraswathipuram 1st Main", 12.3060, 76.6330, "Post Office"),
        ("Fire Brigade Circle", 12.3120, 76.6260, "Saraswathipuram Fire Brigade"),
        ("Maruthi Temple", 12.3200, 76.6150, "Gangothri Layout"),
        ("Vijayanagar 2nd Stage", 12.3275, 76.6025, "Vijayanagar Club"),
        ("Vijayanagar 4th Stage", 12.3340, 76.5910, "Terminal"),
    ],
    "116": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 19"),
        ("Gandhi Square", 12.3110, 76.6540, "Gandhi Square"),
        ("Irwin Road", 12.3135, 76.6520, "Govt Ayurveda College"),
        ("Five Light Circle", 12.3190, 76.6545, "St. Philomena's Circle"),
        ("Bannimantap Depot", 12.3361, 76.6508, "Torchlight Grounds"),
        ("Highway Circle", 12.3480, 76.6570, "Bangalore Highway Circle"),
        ("Siddalingapura", 12.3750, 76.6690, "Subrahmanya Temple"),
        ("Kalastavadi", 12.3980, 76.6810, "Kalastavadi Gate"),
        ("Srirangapatna Bus Stand", 12.4230, 76.6946, "Srirangapatna Town"),
    ],
    "150": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 11"),
        ("Ramaswamy Circle", 12.3028, 76.6432, "Ramaswamy Circle"),
        ("Saraswathipuram", 12.3060, 76.6330, "8th Main"),
        ("Kukkarahalli Lake", 12.3105, 76.6295, "Lake Gate"),
        ("Manasagangotri Campus", 12.3129, 76.6278, "University of Mysore Gate"),
        ("AIISH", 12.3140, 76.6210, "Speech & Hearing Institute"),
        ("Bogadi 2nd Stage", 12.3039, 76.6083, "Bogadi Stand"),
        ("Bogadi Ring Road Junction", 12.2980, 76.5950, "Outer Ring Road"),
    ],
    "135": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 16"),
        ("Agrahara Circle", 12.3010, 76.6510, "Agrahara 100ft Road"),
        ("Madhavachar Circle", 12.2940, 76.6490, "Sunnadakeri"),
        ("Vidyaranyapuram", 12.2880, 76.6475, "Police Station"),
        ("Silk Factory", 12.2820, 76.6465, "KSIC Silk Factory"),
        ("J.P. Nagar Goblimara", 12.2770, 76.6470, "JP Nagar 2nd Stage"),
        ("J.P. Nagar Last Bus Stand", 12.2741, 76.6482, "Water Tank"),
    ],
    "10": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 5"),
        ("Bamboo Bazar", 12.3180, 76.6500, "Bamboo Bazar"),
        ("St. Philomena's Church", 12.3213, 76.6586, "Cathedral Gate"),
        ("Subhash Nagar", 12.3280, 76.6540, "Subhash Nagar"),
        ("Bannimantap Post Office", 12.3330, 76.6520, "Bannimantap B-Layout"),
        ("Bannimantap HUDCO", 12.3390, 76.6490, "HUDCO Stand"),
    ],
    "202": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 20"),
        ("Mysore Railway Station", 12.3148, 76.6445, "Station Road"),
        ("Yadavagiri", 12.3240, 76.6380, "Industrial Estate"),
        ("Vontikoppal Temple", 12.3310, 76.6320, "Temple Junction"),
        ("Kumbarakoppal", 12.3420, 76.6210, "KRS Road"),
        ("Pump House / Belagola", 12.3780, 76.5920, "Belagola"),
        ("KRS Dam / Brindavan Gardens", 12.4244, 76.5724, "North Gate"),
    ],
    "301": [
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Platform 1"),
        ("Suburban Bus Stand", 12.3113, 76.6578, "Sub-urban Stand"),
        ("Nazarbad", 12.3100, 76.6660, "Police Station"),
        ("Siddhartha Nagar", 12.2980, 76.6800, "Siddhartha Layout"),
        ("Alanahalli Circle", 12.2850, 76.6900, "T. Narasipura Road"),
        ("Dattagalli Ring Road", 12.2790, 76.6120, "Ring Road"),
        ("Hootagalli Junction", 12.3480, 76.5780, "Industrial Area"),
        ("Highway Circle", 12.3480, 76.6570, "Bannimantap"),
        ("City Bus Stand (CBS)", 12.3086, 76.6531, "CBS Arrival"),
    ],
}

BUS_MODELS = [
    ("KSRTC City Mitra (Tata)", 60),
    ("Ashok Leyland JanBus", 65),
    ("Volvo 8400 AC Low Floor", 75),
    ("Tata Marcopolo City", 55),
    ("Eicher Skyline Pro", 45),
]
FLEET_SIZE = 22

DEPARTURES = [
    (6, 20),
    (7, 50),
    (8, 0),
    (8, 50),
    (9, 45),
    (10, 45),
    (12, 50),
    (14, 30),
    (16, 50),
    (17, 45),
    (17, 50),
    (18, 45),
    (19, 45),
    (21, 45),
    (23, 45),
]

HOUR_PENALTY = {
    6: 0.1,
    7: 0.35,
    8: 0.45,
    9: 0.15,
    10: 0.0,
    12: 0.0,
    14: 0.05,
    16: 0.55,
    17: 0.75,
    18: 0.6,
    19: 0.3,
    21: 0.05,
    23: 0.0,
}

CATEGORY_DIMENSION = {
    "crowding": "crowding_rating",
    "punctuality": "punctuality_rating",
    "cleanliness": "cleanliness_rating",
    "service_driver": "driver_behavior_rating",
    "route_stop": None,
    "other": None,
}

POSITIVE_COMMENTS = {
    "service_driver": [
        "Really polite conductor, helped elderly passengers with change.",
        "Smooth driving up Chamundi Hill ghat road, felt very safe.",
        "Courteous driver, waited for students running to the stop.",
    ],
    "other": [
        "Clean bus and on-time service to Infosys campus.",
        "Pleasant morning journey on Route 62.",
        "No complaints today, journey was fast and comfortable.",
    ],
}

COMMENTS = {
    "crowding": [
        "Route 201 was completely overflowing with passengers, couldn't even stand on footboard.",
        "Peak morning commute to Infosys Hebbal is unbearable, needs extra buses.",
        "Way too crowded near Mysore Zoo stop, conductors still pushing more people in.",
        "Squashed against the door from City Bus Stand all the way to Kuvempunagar.",
        "Full when it arrived at Ramaswamy Circle, had to wait 30 minutes for next bus.",
        "Aisle was packed solid near Saraswathipuram, couldn't reach the exit door.",
        "No room to breathe on the Chamundi Hill bus during weekend rush.",
        "Stood throughout the trip to Srirangapatna, every seat and aisle packed.",
        "Boarded at CBS Bay 2 and it was full before leaving platform.",
        "Severe overcrowding near Vijayanagar water tank stop.",
    ],
    "punctuality": [
        "Route 119 was delayed by 35 minutes, made me late for office shift.",
        "Bus never showed up at Kuvempunagar stop, timetable showed 8:00 AM.",
        "Sat at Mysore Railway Station stop for 40 minutes waiting for Route 202.",
        "Two buses on Route 116 showed up together after a huge 45-minute gap.",
        "Running badly behind schedule on the KRS road corridor all week.",
        "Conductor said bus was cancelled without prior announcement.",
        "Bus left City Bus Stand 10 minutes before the scheduled timetable.",
        "Arrived very late at Bannimantap HUDCO, missed morning appointment.",
        "Huge delay near Highway Circle due to irregular frequency.",
        "Waited an hour at Bogadi 2nd stage for Route 150.",
    ],
    "cleanliness": [
        "Seats on Route 10 were dirty and handrails covered in dust.",
        "Strong foul smell inside the bus, looked like it was not swept.",
        "Spit marks and litter thrown under the seats near back door.",
        "Window glass was too dusty and grimy to see out of.",
        "Plastic bottles and ticket papers scattered across the floor.",
        "Seat fabric was damp and torn near the conductor seat.",
        "Bus interior neglected and dirty at the end of the shift.",
        "Handrails were sticky and unhygienic.",
        "Dust flying inside the bus when windows are open.",
        "Floors clearly haven't been washed today.",
    ],
    "service_driver": [
        "Driver was braking abruptly near Hardinge circle, threw passengers forward.",
        "Conductor refused to return balance change of 10 rupees.",
        "Driver did not stop at the marked stop near Saraswathipuram post office.",
        "Conductor spoke very rudely when asked about the route stops.",
        "Drove recklessly on the Chamundi Hill curves, very scary.",
        "Driver pulled away before senior citizen could fully step on.",
        "Rude behaviour when passengers asked if bus stops at Palace.",
        "Speeding excessively on Ring Road junction.",
    ],
    "route_stop": [
        "Bus skipped Mysore Palace stop without any announcement.",
        "Driver claimed route was diverted due to Dasara but gave no alternate stop.",
        "No timetable board or route sign at Hebbal industrial area stop.",
        "Bus bypassed Vani Vilas stop completely, left 10 people waiting.",
        "Diverted away from Sayyaji Rao road without informing passengers.",
        "Stop moved 200 metres away near Ramaswamy Circle with no notice board.",
        "Long diversion added 20 minutes to my journey to Chamundi Hill.",
        "Conductor told us to alight 2 stops early because of road closure.",
        "No shelter at Bogadi ring road stop in hot sun.",
        "Timetable at City Bus Stand does not match actual arrival times.",
    ],
    "other": [
        "Digital destination display board was not working or showing wrong route.",
        "Electronic ticketing machine stopped working, caused long dispute.",
        "Bell cord was broken, had to shout for driver to stop.",
        "Fares feel high for short 2 km distance under new rates.",
        "AC was switched off on the Volvo bus despite paying premium fare.",
        "Vibrations and rattling noise from engine throughout the trip.",
        "No automated next-stop audio announcements on this bus.",
        "Interior ceiling lights flickering constantly during night trip.",
    ],
}

EMPTY_COMMENT_SHARE = 0.45


def clamp_rating(value: float) -> int:
    return max(1, min(5, int(round(value))))


def generate_buses() -> list[dict]:
    buses = []
    for index in range(FLEET_SIZE):
        model, capacity = BUS_MODELS[index % len(BUS_MODELS)]
        buses.append(
            {
                "registration_number": f"KA-09-F-{1001 + index:04d}",
                "model": model,
                "capacity": capacity,
                "active": True,
            }
        )
    return buses


def generate_stops() -> list[dict]:
    stops = []
    for route_number, stop_list in MYSORE_STOPS.items():
        for sequence, (name, lat, lon, addr) in enumerate(stop_list, start=1):
            stops.append(
                {
                    "route_number": route_number,
                    "stop_name": name,
                    "sequence": sequence,
                    "latitude": lat,
                    "longitude": lon,
                    "address": addr,
                    "is_active": True,
                }
            )
    return stops


def trend_shift(route: dict, day_offset: int, history_days: int) -> float:
    days_from_end = history_days - day_offset
    if days_from_end > 45:
        return 0.0
    if days_from_end <= 30:
        return route["trend"]
    return route["trend"] * (45 - days_from_end) / 15


def generate_trips_and_feedback(
    rng: random.Random, buses: list[dict], start: datetime, history_days: int
) -> tuple[list[dict], list[dict]]:
    trips: list[dict] = []
    feedback: list[dict] = []
    registrations = [bus["registration_number"] for bus in buses]

    for day_offset in range(history_days):
        day = start + timedelta(days=day_offset)
        for route in ROUTES:
            if not route["active"] and rng.random() > 0.35:
                continue

            shift = trend_shift(route, day_offset, history_days)
            expected_feedback = route["feedback_per_day"]

            for hour, minute in DEPARTURES:
                scheduled_dep = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
                bus_reg = rng.choice(registrations)

                penalty = HOUR_PENALTY.get(hour, 0.0)
                mean_delay = route["delay_minutes"] * (1.0 + penalty)
                delay = max(-2.0, rng.gauss(mean_delay, 4.0))

                actual_dep = scheduled_dep + timedelta(minutes=delay)
                run_time = route["run_minutes"] * rng.uniform(0.9, 1.25)
                scheduled_arr = scheduled_dep + timedelta(minutes=route["run_minutes"])
                actual_arr = actual_dep + timedelta(minutes=run_time)

                if delay > 15:
                    status = "delayed"
                elif rng.random() < 0.01:
                    status = "cancelled"
                    actual_dep = None
                    actual_arr = None
                else:
                    status = "completed"

                trips.append(
                    {
                        "route_number": route["route_number"],
                        "registration_number": bus_reg,
                        "scheduled_departure": scheduled_dep.isoformat(sep=" "),
                        "scheduled_arrival": scheduled_arr.isoformat(sep=" "),
                        "actual_departure": actual_dep.isoformat(sep=" ") if actual_dep else "",
                        "actual_arrival": actual_arr.isoformat(sep=" ") if actual_arr else "",
                        "status": status,
                    }
                )

                if status == "cancelled":
                    continue

                feedback_prob = expected_feedback / len(DEPARTURES)
                if rng.random() > feedback_prob:
                    continue

                overall_raw = route["base_rating"] + shift - penalty + rng.gauss(0, 0.6)
                overall = clamp_rating(overall_raw)

                if overall <= 2:
                    categories = list(route["issues"].keys())
                    weights = list(route["issues"].values())
                    category = rng.choices(categories, weights=weights, k=1)[0]
                else:
                    category = rng.choice(["service_driver", "other"])

                dim = CATEGORY_DIMENSION.get(category)
                ratings = {}
                for dimension in ("punctuality", "cleanliness", "crowding", "service_driver"):
                    field = f"{dimension}_rating"
                    if field == dim:
                        ratings[field] = clamp_rating(overall - rng.choice([0, 1]))
                    else:
                        ratings[field] = clamp_rating(overall + rng.choice([-1, 0, 1]))

                driver_rating = ratings["service_driver_rating"]

                comment = None
                if rng.random() > EMPTY_COMMENT_SHARE:
                    if overall >= 4 and category in POSITIVE_COMMENTS:
                        comment = rng.choice(POSITIVE_COMMENTS[category])
                    elif category in COMMENTS:
                        comment = rng.choice(COMMENTS[category])

                submitted_offset = timedelta(
                    minutes=rng.uniform(10, 180),
                    seconds=rng.randint(0, 59),
                )
                submitted_at = scheduled_dep + submitted_offset

                feedback.append(
                    {
                        "route_number": route["route_number"],
                        "scheduled_departure": scheduled_dep.isoformat(sep=" "),
                        "registration_number": bus_reg,
                        "overall_rating": overall,
                        "punctuality_rating": ratings["punctuality_rating"],
                        "cleanliness_rating": ratings["cleanliness_rating"],
                        "crowding_rating": ratings["crowding_rating"],
                        "driver_behavior_rating": driver_rating,
                        "category": category,
                        "comment": comment or "",
                        "submitted_at": submitted_at.isoformat(sep=" "),
                    }
                )

    return trips, feedback


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate processed TransitIQ demo dataset")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--days", type=int, default=HISTORY_DAYS)
    args = parser.parse_args()

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    print(f"Generating TransitIQ Mysore dataset: seed={args.seed}, days={args.days}")
    start = datetime.now() - timedelta(days=args.days)

    routes_data = [
        {
            "route_number": r["route_number"],
            "route_name": r["route_name"],
            "origin": r["origin"],
            "destination": r["destination"],
            "distance_km": r["distance_km"],
            "estimated_duration_min": r["estimated_duration_min"],
            "active": r["active"],
        }
        for r in ROUTES
    ]
    stops_data = generate_stops()
    buses_data = generate_buses()
    trips_data, feedback_data = generate_trips_and_feedback(rng, buses_data, start, args.days)

    datasets = {
        "routes": routes_data,
        "stops": stops_data,
        "buses": buses_data,
        "trips": trips_data,
        "feedback": feedback_data,
    }

    for name, rows in datasets.items():
        path = PROCESSED_DIR / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES[name])
            writer.writeheader()
            writer.writerows(rows)
        print(f"  Wrote {len(rows):>6,} rows to {path.name}")

    manifest = {
        "network": "TransitIQ - Mysore City Bus (KSRTC)",
        "generated_at": datetime.now().isoformat(),
        "seed": args.seed,
        "history_days": args.days,
        "routes_count": len(routes_data),
        "stops_count": len(stops_data),
        "buses_count": len(buses_data),
        "trips_count": len(trips_data),
        "feedback_count": len(feedback_data),
    }
    with (PROCESSED_DIR / "manifest.json").open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)

    print("\nDataset generation completed successfully.")


if __name__ == "__main__":
    main()
