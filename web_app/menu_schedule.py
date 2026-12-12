"""Read meal hours published in today's Hoya Eats menu."""

import re
from datetime import datetime, time

from app.meal_times import EASTERN

CLOCK = re.compile(
    r"^\s*(\d{1,2})(?::(\d{1,2}))?\s*(am|pm)\s*$",
    re.I,
)

SEPARATOR = re.compile(r"\s*[-–—]\s*")
PRIMARY_MEALS = {"breakfast", "lunch", "dinner"}


def parse_clock(value):
    """Convert a clock label such as 10:30am to Python time."""
    match = CLOCK.fullmatch(str(value))

    if match is None:
        return None

    hour = int(match.group(1))
    minute = int(match.group(2) or 0)

    if not (1 <= hour <= 12 and 0 <= minute <= 59):
        return None

    hour = hour % 12
    if match.group(3).lower() == "pm":
        hour += 12

    return time(hour, minute)


def clock_label(value):
    return value.strftime("%I:%M %p").lstrip("0").replace(":00", "")


def published_meal_status(menu, now=None):
    """Identify the current meal using the posted menu hours.

    Return None when hours cannot be reliably parsed.
    """

    required = {"meal_period", "meal_hours"}

    if (
        menu is None
        or menu.empty
        or not required.issubset(menu.columns)
    ):
        return None

    windows = []
    seen = set()

    for period, hours in menu[
        ["meal_period", "meal_hours"]
    ].itertuples(index=False, name=None):

        period = str(period).strip()
        key = period.casefold()

        if not period or key in seen:
            continue

        parts = SEPARATOR.split(str(hours).strip())

        if len(parts) != 2:
            continue

        start = parse_clock(parts[0])
        end = parse_clock(parts[1])

        if start is None or end is None or end <= start:
            continue

        seen.add(key)
        windows.append((start, end, period))

    if not windows:
        return None

    windows.sort(key=lambda entry: entry[0])

    current = (
        now or datetime.now(EASTERN)
    ).time().replace(tzinfo=None)

    def remaining(index):
        return max(
            1,
            sum(
                name.casefold() in PRIMARY_MEALS
                for _, _, name in windows[index:]
            ),
        )

    def next_primary(index):
        return next(
            (
                name
                for _, _, name in windows[index:]
                if name.casefold() in PRIMARY_MEALS
            ),
            None,
        )

    for index, (start, end, name) in enumerate(windows):
        if start <= current < end:
            return {
                "meal": name,
                "is_open": True,
                "closes_at": clock_label(end),
                "meals_left": remaining(index),
                "next_meal": next_primary(index + 1),
            }

        if current < start:
            return {
                "meal": name,
                "is_open": False,
                "closes_at": None,
                "meals_left": remaining(index),
                "next_meal": next_primary(index + 1),
            }

    return {
        "meal": "Breakfast",
        "is_open": False,
        "closes_at": None,
        "meals_left": 0,
        "next_meal": None,
    }
