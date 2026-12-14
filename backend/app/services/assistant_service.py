"""Transport-Aware AI Chatbot Assistant for TransitIQ.

Grounded entirely in system database records (routes, stops, trips, active diversions, fares).
Detects multi-intents, extracts transit entities, and responds with verified real-time information.
"""

from __future__ import annotations

import re
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Diversion, DiversionStatus, Route, Stop
from app.services.journey_service import calculate_fare, find_journeys


def extract_entities_and_intents(db: Session, message: str) -> dict:
    text = message.lower().strip()

    intents = []
    entities = {
        "route_numbers": [],
        "stops_mentioned": [],
        "origin": None,
        "destination": None,
        "is_complaint": False,
        "complaint_category": None,
        "fare_inquiry": False,
        "diversion_inquiry": False,
        "journey_inquiry": False,
    }

    # 1. Detect routes
    routes = db.execute(select(Route.route_number, Route.route_name)).all()
    for r_num, r_name in routes:
        if re.search(rf"\b(route\s*)?{re.escape(r_num.lower())}\b", text) or r_name.lower() in text:
            entities["route_numbers"].append(r_num)

    # 2. Detect stops
    stops = db.execute(select(Stop.stop_name).distinct()).scalars().all()
    for s_name in stops:
        clean_s = s_name.lower().replace("(cbs)", "").strip()
        if clean_s and clean_s in text:
            entities["stops_mentioned"].append(s_name)

    # 3. Detect journey endpoints (from X to Y, reach Y from X)
    from_match = re.search(r"\bfrom\s+([a-zA-Z0-9\s\(\)]+?)\s+(?:to|towards)\s+([a-zA-Z0-9\s\(\)]+)", text)
    if from_match:
        entities["origin"] = from_match.group(1).strip()
        entities["destination"] = from_match.group(2).strip()
        entities["journey_inquiry"] = True
        intents.append("journey_planning")
    elif any(k in text for k in ("how to go", "how to reach", "plan journey", "which bus to", "bus to", "route to")):
        entities["journey_inquiry"] = True
        intents.append("journey_planning")
        # Try finding destination
        to_match = re.search(r"\b(?:to|reach|towards)\s+([a-zA-Z0-9\s\(\)]+)", text)
        if to_match:
            entities["destination"] = to_match.group(1).strip()

    # 4. Detect fare inquiries
    if any(k in text for k in ("fare", "ticket", "cost", "how much", "price", "charge", "rate", "₹", "rs")):
        entities["fare_inquiry"] = True
        intents.append("fare_inquiry")

    # 5. Detect diversion / disruption inquiries
    if any(k in text for k in ("diversion", "diverted", "skipped", "skip", "board at", "road closed", "disruption", "blocked")):
        entities["diversion_inquiry"] = True
        intents.append("diversion_inquiry")

    # 6. Detect complaints / delays
    if any(k in text for k in ("late", "delayed", "delay", "waiting", "hasn't arrived", "not arrived", "crowded", "dirty", "rude", "rash", "reckless")):
        entities["is_complaint"] = True
        intents.append("service_complaint")
        if "crowd" in text:
            entities["complaint_category"] = "crowding"
        elif any(k in text for k in ("delay", "late", "wait")):
            entities["complaint_category"] = "punctuality"
        elif any(k in text for k in ("clean", "smell", "dirty", "litter")):
            entities["complaint_category"] = "cleanliness"
        elif any(k in text for k in ("driver", "rude", "brake", "speed")):
            entities["complaint_category"] = "service_driver"

    if not intents:
        intents.append("general_transport_inquiry")

    return {"intents": intents, "entities": entities}


def process_chat_message(db: Session, message: str) -> dict:
    analysis = extract_entities_and_intents(db, message)
    intents = analysis["intents"]
    entities = analysis["entities"]
    now = datetime.now()

    response_paragraphs = []
    cards = []

    # Check active diversions first
    active_divs = (
        db.execute(
            select(Diversion)
            .options(
                selectinload(Diversion.route),
                selectinload(Diversion.skipped_stops),
                selectinload(Diversion.temporary_stops),
            )
            .where(
                Diversion.status == DiversionStatus.ACTIVE,
                Diversion.start_time <= now,
                Diversion.end_time >= now,
            )
        )
        .scalars()
        .all()
    )

    # 1. Check if user asked about a skipped stop or diversion
    skipped_hit = False
    for div in active_divs:
        for skipped in div.skipped_stops:
            s_name = skipped.stop_name.lower()
            if s_name in message.lower() or any(s_name in s.lower() for s in entities["stops_mentioned"]):
                skipped_hit = True
                route_num = div.route.route_number if div.route else ""
                alt_text = f" You can board at **{skipped.alternative_stop_name}**." if skipped.alternative_stop_name else ""
                response_paragraphs.append(
                    f"⚠️ **Notice on {skipped.stop_name}:** This stop is temporarily skipped on **Route {route_num}** "
                    f"due to *{div.title}* ({div.reason}).{alt_text} "
                    f"This active diversion is scheduled until {div.end_time.strftime('%I:%M %p')}."
                )
                cards.append(
                    {
                        "type": "diversion_alert",
                        "title": div.title,
                        "skipped_stop": skipped.stop_name,
                        "alternative_stop": skipped.alternative_stop_name,
                        "valid_until": div.end_time.strftime("%I:%M %p"),
                        "notes": skipped.notes,
                    }
                )

    # 2. Journey planning intent
    if "journey_planning" in intents and (entities["destination"] or entities["stops_mentioned"]):
        orig = entities["origin"] or "City Bus Stand (CBS)"
        dest = entities["destination"]
        if not dest and entities["stops_mentioned"]:
            dest = entities["stops_mentioned"][-1]

        if dest:
            journeys = find_journeys(db, orig, dest)
            if journeys:
                j = journeys[0]
                fare_txt = f"₹{j['fare']:.2f}"
                response_paragraphs.append(
                    f"🚌 **Route {j['route_number']}** connects **{orig}** to **{dest}**. "
                    f"The journey covers approximately **{j['distance_km']} km** and takes about **{j['estimated_duration_min']} minutes** "
                    f"({j['stops_count']} stops). Standard fare is **{fare_txt}**."
                )
                if j["has_disruption"]:
                    response_paragraphs.append(
                        f"⚠️ Note: There is an active diversion on this route (*{j['disruption']['title']}*). "
                        f"Skipped stops include: {', '.join(s['stop_name'] for s in j['affected_stops'])}."
                    )
                cards.append(
                    {
                        "type": "journey_card",
                        "route_number": j["route_number"],
                        "route_name": j["route_name"],
                        "origin": orig,
                        "destination": dest,
                        "distance_km": j["distance_km"],
                        "fare": j["fare"],
                        "duration_min": j["estimated_duration_min"],
                        "has_disruption": j["has_disruption"],
                    }
                )
            else:
                response_paragraphs.append(
                    f"I couldn't find a direct bus route from **{orig}** to **{dest}** in the current timetable. "
                    f"Most routes originate from **City Bus Stand (CBS)**. Please check the Journey Planner for connecting options."
                )

    # 3. Fare inquiry intent
    if "fare_inquiry" in intents and not any(c["type"] == "journey_card" for c in cards):
        response_paragraphs.append(
            "🎫 **TransitIQ Fare Structure:** Bus fares are computed at **₹3.50 per kilometre** with a "
            "minimum fare of **₹5.00** for trips up to 1.0 km (0 km = ₹0). Example rates: 2 km = ₹7.00, 5 km = ₹17.50, 10 km = ₹35.00."
        )

    # 4. Service complaint intent
    if "service_complaint" in intents:
        cat_str = f" regarding **{entities['complaint_category']}**" if entities["complaint_category"] else ""
        r_str = f" on Route **{entities['route_numbers'][0]}**" if entities["route_numbers"] else ""
        response_paragraphs.append(
            f"I have registered your report{cat_str}{r_str}. Our operations team monitors these reports and groups "
            f"recurring delays into operational incidents. You can also submit full structured ratings on the **Passenger Feedback** page."
        )

    # 5. Specific route inquiry
    if entities["route_numbers"] and not cards and not skipped_hit:
        r_num = entities["route_numbers"][0]
        route_row = db.execute(select(Route).where(Route.route_number == r_num)).scalar_one_or_none()
        if route_row:
            fare = calculate_fare(route_row.distance_km)
            response_paragraphs.append(
                f"ℹ️ **Route {route_row.route_number} ({route_row.route_name})** operates between **{route_row.origin}** "
                f"and **{route_row.destination}**. Total distance: **{route_row.distance_km} km**, "
                f"approximate travel time: **{route_row.estimated_duration_min} min**, standard full-length fare: **₹{fare:.2f}**."
            )

    # Fallback response if no specific branch triggered
    if not response_paragraphs:
        response_paragraphs.append(
            "Hello! I am your **TransitIQ Assistant** for Mysore City Buses. I can help you with:\n"
            "• **Journey Planning**: 'How do I go from City Bus Stand to Chamundi Hill?'\n"
            "• **Fare Inquiries**: 'What is the fare for 10 km?' or 'How much to Infosys?'\n"
            "• **Disruptions & Diversions**: 'Can I board at Mysore Palace today?'\n"
            "• **Route Inquiries**: 'Tell me about Route 119'\n"
            "• **Delays & Feedback**: 'Route 201 is 20 minutes late and overcrowded'"
        )

    return {
        "reply": "\n\n".join(response_paragraphs),
        "intents": intents,
        "entities": entities,
        "cards": cards,
        "timestamp": now.isoformat(),
    }
