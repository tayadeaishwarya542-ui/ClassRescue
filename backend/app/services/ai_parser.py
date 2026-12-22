"""
AI-powered natural language disruption understanding module.

Supports:
- Google Gemini REST API (when GEMINI_API_KEY is configured)
- OpenAI Chat Completions REST API (when OPENAI_API_KEY is configured)
- Deterministic NLP fallback parser (works offline without API keys)

CRITICAL RULES:
- Never invent missing resources or times.
- If a message is ambiguous or missing essential details, return
  needs_clarification=True with a clear follow-up question.
- This module ONLY extracts structured disruption intent. Clash checking and
  scheduling decisions are strictly performed by clash_engine & rescheduler.
"""

import json
import re
from datetime import datetime
from typing import Dict, List, Optional

import httpx

from app.config import get_settings

settings = get_settings()

ORDINAL_PERIODS = {
    "first": 0, "1st": 0, "one": 0,
    "second": 1, "2nd": 1, "two": 1,
    "third": 2, "3rd": 2, "three": 2,
    "fourth": 3, "4th": 3, "four": 3,
    "fifth": 4, "5th": 4, "five": 4,
}


def _normalize_hour_to_hhmm(hour: int, minute: int = 0, meridiem: Optional[str] = None) -> str:
    """Convert natural college hour (e.g. '11', '1', '10 AM', '2 PM') to 24-hour HH:MM."""
    h = hour
    if meridiem:
        m = meridiem.lower().replace(".", "")
        if m == "pm" and h < 12:
            h += 12
        elif m == "am" and h == 12:
            h = 0
    else:
        # Standard college schedule heuristic: 1..7 without AM/PM means afternoon (13:00..19:00)
        if 1 <= h <= 7:
            h += 12
    return f"{h:02d}:{minute:02d}"


def _extract_time_range(text: str, time_slots: List[str]) -> tuple[Optional[str], Optional[str], List[str]]:
    lower = text.lower()
    affected_periods: List[str] = []

    # Full day keywords
    if any(k in lower for k in ["today", "all day", "whole day", "entire day", "full day", "completely"]):
        if not re.search(r"\b(after|post|from|at|before|until|till|for the|between)\b", lower):
            first_start = time_slots[0].split("-")[0] if time_slots else "09:00"
            return first_start, None, list(time_slots)

    # Check explicit "between X and Y" / "from X to Y" / "X-Y" / "X–Y"
    range_match = re.search(
        r"(?:from\s+|between\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\s*"
        r"(?:to|till|until|and|-|–)\s*"
        r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?",
        lower,
    )
    if range_match:
        h1, m1, mer1, h2, m2, mer2 = range_match.groups()
        # Avoid confusing "Lab 2" or "Room 301" with times: require valid clock hours
        ih1, ih2 = int(h1), int(h2)
        if 1 <= ih1 <= 23 and 1 <= ih2 <= 23:
            start = _normalize_hour_to_hhmm(ih1, int(m1 or 0), mer1)
            end = _normalize_hour_to_hhmm(ih2, int(m2 or 0), mer2)
            return start, end, affected_periods

    # Check ordinal lecture: "second lecture", "1st period", etc.
    ord_match = re.search(
        r"\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)\s+(?:lecture|period|class|slot|hour)\b",
        lower,
    )
    if ord_match and time_slots:
        idx = ORDINAL_PERIODS.get(ord_match.group(1))
        if idx is not None and 0 <= idx < len(time_slots):
            st, et = time_slots[idx].split("-")
            return st, et, [time_slots[idx]]

    # Check "after 11", "post 11", "from 10 AM", "starting 11", "since 10"
    after_match = re.search(
        r"\b(?:after|post|from|starting(?:\s+at)?|onwards?\s+from|since)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\b",
        lower,
    )
    if after_match:
        h, m, mer = after_match.groups()
        ih = int(h)
        if 1 <= ih <= 23:
            return _normalize_hour_to_hhmm(ih, int(m or 0), mer), None, affected_periods

    # Check "at 11", "at 10:00 AM", "for 11"
    at_match = re.search(
        r"\b(?:at|for)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\b",
        lower,
    )
    if at_match:
        h, m, mer = at_match.groups()
        ih = int(h)
        if 1 <= ih <= 23:
            start = _normalize_hour_to_hhmm(ih, int(m or 0), mer)
            # Default to a 1-hour slot if matching one exists
            end = None
            for slot in time_slots:
                st, et = slot.split("-")
                if st == start:
                    end = et
                    affected_periods.append(slot)
                    break
            return start, end, affected_periods

    # Fallback: if "today" or "all day" is present anywhere along with room/lab outage
    if any(k in lower for k in ["today", "all day", "whole day", "entire day", "full day"]):
        first_start = time_slots[0].split("-")[0] if time_slots else "09:00"
        return first_start, None, list(time_slots)

    return None, None, []


def _extract_reason(text: str, resource_type: Optional[str]) -> str:
    lower = text.lower()
    if any(k in lower for k in ["sick", "ill", "medical", "unwell", "hospital", "emergency"]):
        return "Medical / emergency leave"
    if any(k in lower for k in ["leave", "absent", "won't be there", "not coming", "unavailable", "out of station"]):
        if resource_type == "faculty":
            return "Faculty leave"
    if any(k in lower for k in ["pc", "computer", "system", "software", "projector", "network", "internet", "down", "malfunction", "not working", "broken", "power"]):
        return "Equipment / computer malfunction"
    if any(k in lower for k in ["reserved", "booked", "seminar", "workshop", "meeting", "event", "exam", "maintenance"]):
        return "Room reserved / maintenance"
    if resource_type == "faculty":
        return "Faculty unavailability"
    if resource_type in ("room", "lab"):
        return "Room/lab unavailability"
    return "Unexpected disruption"


def _match_resource(
    text: str,
    faculty_names: List[str],
    rooms: List[Dict[str, str]],  # [{"room_number": ..., "room_type": ...}]
) -> tuple[Optional[str], Optional[str], List[str]]:
    lower = text.lower()
    ambiguous_matches: List[str] = []

    # Check rooms & labs first if explicitly mentioned (word boundaries so "301" doesn't collide)
    matched_rooms = []
    for r in rooms:
        rnum = r["room_number"]
        rlow = rnum.lower()
        patterns = [re.escape(rlow)]
        if r["room_type"] == "lab":
            # Match "lab 2", "lab-2", "laboratory 2"
            digits = re.sub(r"[^0-9]", "", rlow)
            if digits:
                patterns.append(rf"lab(?:oratory)?\s*[-#]?\s*{digits}\b")
        else:
            patterns.append(rf"(?:room|classroom|hall)\s*[-#]?\s*{re.escape(rlow)}\b")

        if any(re.search(rf"\b{p}\b" if not p.startswith("lab(") and not p.startswith("(?:") else p, lower) for p in patterns):
            matched_rooms.append(r)

    matched_faculty = []
    for fname in faculty_names:
        parts = [p for p in re.split(r"[\s.]+", fname.lower()) if len(p) >= 3 and p not in {"prof", "dr", "mr", "mrs", "ms", "sir", "mam", "maam"}]
        if fname.lower() in lower or any(re.search(rf"\b{re.escape(p)}\b", lower) for p in parts):
            matched_faculty.append(fname)

    if len(matched_faculty) == 1 and len(matched_rooms) == 0:
        return "faculty", matched_faculty[0], []
    if len(matched_rooms) == 1 and len(matched_faculty) == 0:
        rtype = "lab" if matched_rooms[0]["room_type"].lower() == "lab" else "room"
        return rtype, matched_rooms[0]["room_number"], []
    if len(matched_faculty) > 1 or len(matched_rooms) > 1 or (matched_faculty and matched_rooms):
        ambiguous_matches = matched_faculty + [r["room_number"] for r in matched_rooms]
        return None, None, ambiguous_matches

    return None, None, []


def fallback_parse_disruption(
    message: str,
    faculty_names: List[str],
    rooms: List[Dict[str, str]],
    time_slots: List[str],
) -> Dict:
    """Deterministic NLP fallback parser for natural-language disruption messages."""
    lower = message.lower().strip()
    today_str = datetime.now().strftime("%Y-%m-%d")

    resource_type, resource_name, ambiguous = _match_resource(message, faculty_names, rooms)
    start_time, end_time, affected_periods = _extract_time_range(message, time_slots)
    reason = _extract_reason(message, resource_type)

    # Check if message references an unknown generic resource
    if not resource_name:
        if ambiguous:
            return {
                "resource_type": None,
                "resource_name": None,
                "unavailable_from": start_time,
                "unavailable_until": end_time,
                "date": "today",
                "resolved_date": today_str,
                "reason": reason,
                "affected_periods": affected_periods,
                "needs_clarification": True,
                "clarification_question": (
                    f"Your message mentions multiple resources ({', '.join(ambiguous)}). "
                    "Please specify which single faculty member, room, or lab is unavailable."
                ),
                "parser_source": "fallback_nlp",
            }
        # Hint what type it seems to refer to
        hint_list = ""
        if any(k in lower for k in ["lab", "pc", "computer"]):
            labs = [r["room_number"] for r in rooms if r["room_type"] == "lab"]
            hint_list = f" Known labs: {', '.join(labs)}." if labs else ""
        elif any(k in lower for k in ["room", "hall", "class"]):
            cls_rooms = [r["room_number"] for r in rooms if r["room_type"] == "classroom"]
            hint_list = f" Known rooms: {', '.join(cls_rooms)}." if cls_rooms else ""
        else:
            hint_list = f" Known faculty: {', '.join(faculty_names)}. Known rooms/labs: {', '.join(r['room_number'] for r in rooms)}."

        return {
            "resource_type": None,
            "resource_name": None,
            "unavailable_from": start_time,
            "unavailable_until": end_time,
            "date": "today",
            "resolved_date": today_str,
            "reason": reason,
            "affected_periods": affected_periods,
            "needs_clarification": True,
            "clarification_question": (
                "I couldn't identify which faculty member, classroom, or lab is unavailable. "
                f"Could you specify the exact name or room number?{hint_list}"
            ),
            "parser_source": "fallback_nlp",
        }

    # For rooms/labs saying "down/not working/broken" without time, assume today;
    # for faculty leave without ANY time expression, ask for clarification instead of guessing!
    if not start_time:
        if resource_type in ("room", "lab") and any(k in lower for k in ["down", "not working", "broken", "malfunction", "out of order"]):
            start_time = time_slots[0].split("-")[0] if time_slots else "09:00"
            affected_periods = list(time_slots)
        else:
            return {
                "resource_type": resource_type,
                "resource_name": resource_name,
                "unavailable_from": None,
                "unavailable_until": None,
                "date": "today",
                "resolved_date": today_str,
                "reason": reason,
                "affected_periods": [],
                "needs_clarification": True,
                "clarification_question": (
                    f"From what time is {resource_name} unavailable today? "
                    "For example: 'after 11:00', '10:00 to 12:00', or 'all day'."
                ),
                "parser_source": "fallback_nlp",
            }

    return {
        "resource_type": resource_type,
        "resource_name": resource_name,
        "unavailable_from": start_time,
        "unavailable_until": end_time,
        "date": "today",
        "resolved_date": today_str,
        "reason": reason,
        "affected_periods": affected_periods,
        "needs_clarification": False,
        "clarification_question": None,
        "parser_source": "fallback_nlp",
    }


def _build_llm_prompt(message: str, faculty_names: List[str], rooms: List[Dict[str, str]], time_slots: List[str]) -> str:
    rooms_str = ", ".join(f"{r['room_number']} ({r['room_type']})" for r in rooms)
    return (
        "You are a precise JSON extraction engine for a college timetable system called ClassRescue.\n"
        f"Known faculty: {', '.join(faculty_names)}\n"
        f"Known rooms and labs: {rooms_str}\n"
        f"Daily time slots (24h): {', '.join(time_slots)}\n\n"
        "Extract the disruption from the coordinator's message into STRICT JSON with ONLY these keys:\n"
        "{\n"
        '  "resource_type": "faculty" | "room" | "lab" | null,\n'
        '  "resource_name": string | null,  // MUST match one of the known faculty or room numbers exactly, or null\n'
        '  "unavailable_from": "HH:MM" | null,  // 24-hour format e.g. "11:00", "13:00"\n'
        '  "unavailable_until": "HH:MM" | null, // null means until end of day\n'
        '  "date": "today" | "YYYY-MM-DD",\n'
        '  "reason": string,\n'
        '  "affected_periods": string[],\n'
        '  "needs_clarification": boolean,\n'
        '  "clarification_question": string | null\n'
        "}\n\n"
        "RULES:\n"
        "1. NEVER invent a faculty name, room, or time not stated in the message.\n"
        "2. If 'today' or 'all day' is stated for a room/lab outage without a start time, use the first slot's start time.\n"
        "3. For college hours without AM/PM, 1..7 means PM (13:00..19:00), 8..11 means AM.\n"
        "4. 'after 11' or 'post 11' means unavailable_from='11:00', unavailable_until=null.\n"
        "5. If the resource OR time is unclear/missing/ambiguous, set needs_clarification=true and ask a concise question.\n"
        "6. Output ONLY raw JSON with no markdown fences.\n\n"
        f"Coordinator message: {message}"
    )


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_with_gemini(prompt: str) -> Optional[Dict]:
    if not settings.GEMINI_API_KEY:
        return None
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(_strip_json_fences(text))
            parsed["parser_source"] = "gemini"
            return parsed
    except Exception:
        return None


def _parse_with_openai(prompt: str) -> Optional[Dict]:
    if not settings.OPENAI_API_KEY:
        return None
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": settings.OPENAI_MODEL,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return only valid JSON matching the requested schema."},
            {"role": "user", "content": prompt},
        ],
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            parsed = json.loads(_strip_json_fences(text))
            parsed["parser_source"] = "openai"
            return parsed
    except Exception:
        return None


def parse_disruption_message(
    message: str,
    faculty_names: List[str],
    rooms: List[Dict[str, str]],
    time_slots: List[str],
) -> Dict:
    """
    Parse a natural-language disruption using the configured LLM API,
    falling back seamlessly to the deterministic NLP parser if no API key
    is set or the external API fails.
    """
    provider = settings.active_ai_provider
    parsed: Optional[Dict] = None

    if provider in ("gemini", "openai"):
        prompt = _build_llm_prompt(message, faculty_names, rooms, time_slots)
        if provider == "gemini":
            parsed = _parse_with_gemini(prompt)
        elif provider == "openai":
            parsed = _parse_with_openai(prompt)

    if parsed is None:
        parsed = fallback_parse_disruption(message, faculty_names, rooms, time_slots)

    # Sanity guard: verify LLM didn't invent an unknown resource name
    known_faculty_map = {f.lower(): f for f in faculty_names}
    known_room_map = {r["room_number"].lower(): r for r in rooms}
    rname = (parsed.get("resource_name") or "").strip()

    if rname:
        if parsed.get("resource_type") == "faculty" and rname.lower() not in known_faculty_map:
            parsed["needs_clarification"] = True
            parsed["resource_name"] = None
            parsed["clarification_question"] = (
                f"Faculty '{rname}' was not found in your college database. "
                f"Known faculty: {', '.join(faculty_names)}."
            )
        elif parsed.get("resource_type") in ("room", "lab") and rname.lower() not in known_room_map:
            parsed["needs_clarification"] = True
            parsed["resource_name"] = None
            parsed["clarification_question"] = (
                f"Room/lab '{rname}' was not found in your college database. "
                f"Known rooms/labs: {', '.join(r['room_number'] for r in rooms)}."
            )
        elif parsed.get("resource_type") == "faculty":
            parsed["resource_name"] = known_faculty_map[rname.lower()]
        elif parsed.get("resource_type") in ("room", "lab"):
            room_obj = known_room_map[rname.lower()]
            parsed["resource_name"] = room_obj["room_number"]
            parsed["resource_type"] = "lab" if room_obj["room_type"] == "lab" else "room"

    parsed.setdefault("date", "today")
    parsed.setdefault("resolved_date", datetime.now().strftime("%Y-%m-%d"))
    parsed.setdefault("affected_periods", [])
    parsed.setdefault("needs_clarification", False)
    parsed.setdefault("clarification_question", None)
    return parsed

