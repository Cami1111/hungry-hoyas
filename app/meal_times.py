"""Works out which meal Leo's is serving right now (Eastern time)."""

from datetime import datetime, time
from zoneinfo import ZoneInfo  # came from Claude: zoneinfo time zones (Python standard library)

EASTERN = ZoneInfo("America/New_York")

# Hours from the 11/30 menu. Pre-lunch (10:30-11) counts as the gap before lunch.
MEALS = [
    {"meal": "Breakfast", "start": time(7, 0), "end": time(10, 30), "closes_at": "10:30 am"},
    {"meal": "Lunch", "start": time(11, 0), "end": time(16, 0), "closes_at": "4 pm"},
    {"meal": "Dinner", "start": time(16, 0), "end": time(20, 0), "closes_at": "8 pm"},
]


def current_meal(now=None):
    """Returns which meal is being served at `now` (default: right now in Eastern time).
    Example: {"meal": "Lunch", "is_open": True, "closes_at": "4 pm", "meals_left": 2, "next_meal": "Dinner"}
    Between meals: is_open is False and "meal" is the next meal.
    After dinner: "meal" is tomorrow's Breakfast and meals_left is 0."""
    if now is None:
        now = datetime.now(EASTERN)
    clock = now.time()

    for i, m in enumerate(MEALS):
        meals_left = len(MEALS) - i
        if i + 1 < len(MEALS):
            next_meal = MEALS[i + 1]["meal"]
        else:
            next_meal = None

        if m["start"] <= clock < m["end"]:
            return {"meal": m["meal"], "is_open": True, "closes_at": m["closes_at"],
                    "meals_left": meals_left, "next_meal": next_meal}
        if clock < m["start"]:
            return {"meal": m["meal"], "is_open": False, "closes_at": None,
                    "meals_left": meals_left, "next_meal": next_meal}

    return {"meal": "Breakfast", "is_open": False, "closes_at": None,
            "meals_left": 0, "next_meal": None}