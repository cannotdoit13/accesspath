"""Deterministic natural-language extraction with explicit phrase evidence."""

import re

from app.schemas import HardConstraints, ParsedIntent, SoftPreferences

LOCATION_ALIASES = {
    "lobby": "L1_LOBBY",
    "main lobby": "L1_LOBBY",
    "cafe": "L1_CAFE",
    "café": "L1_CAFE",
    "conference room": "L2_CONF",
    "conference": "L2_CONF",
    "training room": "L2_TRAINING",
    "training": "L2_TRAINING",
    "second floor": "L2_CONF",
}


def _location(fragment: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9é ]", " ", fragment.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    for alias in sorted(LOCATION_ALIASES, key=len, reverse=True):
        if alias in normalized:
            return LOCATION_ALIASES[alias]
    code = re.search(r"\bL[12]_[A-Z_]+\b", fragment.upper())
    return code.group(0) if code else None


def parse_query(query: str) -> ParsedIntent:
    """Extract endpoints, hard constraints, and preferences without an LLM."""

    text = query.strip()
    lower = text.lower()
    match = re.search(r"\bfrom\s+(.+?)\s+to\s+(.+)", text, re.IGNORECASE)
    if not match:
        raise ValueError("Use the form 'from <place> to <place>'.")
    start = _location(match.group(1))
    destination = _location(match.group(2))
    if not start or not destination:
        raise ValueError("Unknown location. Try lobby, cafe, conference room, or training room.")
    if start == destination:
        raise ValueError("Start and destination must be different.")

    matched: list[str] = []
    step_free_phrases = ("wheelchair", "step-free", "step free", "no stairs")
    step_free = any(phrase in lower for phrase in step_free_phrases)
    if step_free:
        matched.append("step-free accessibility phrase")
    require_elevator = "must use elevator" in lower or "elevator only" in lower
    if require_elevator:
        matched.append("required elevator phrase")
    width_match = re.search(r"(?:at least|minimum)\s+(\d+(?:\.\d+)?)\s*m", lower)
    minimum_width = float(width_match.group(1)) if width_match else None
    if width_match:
        matched.append(width_match.group(0))

    preferences = SoftPreferences(
        prefer_elevator=("prefer elevator" in lower),
        avoid_narrow=("avoid narrow" in lower or "wide route" in lower),
        avoid_stairs=("avoid stairs" in lower),
    )
    for enabled, phrase in (
        (preferences.prefer_elevator, "prefer elevator"),
        (preferences.avoid_narrow, "avoid narrow"),
        (preferences.avoid_stairs, "avoid stairs"),
    ):
        if enabled:
            matched.append(phrase)

    assumptions = [
        "Location names are matched against the seeded building vocabulary.",
        "Unmentioned accessibility needs are not inferred.",
    ]
    return ParsedIntent(
        start_code=start,
        destination_code=destination,
        hard_constraints=HardConstraints(
            step_free=step_free,
            require_elevator=require_elevator,
            minimum_width_m=minimum_width,
        ),
        soft_preferences=preferences,
        matched_phrases=matched,
        assumptions=assumptions,
    )
