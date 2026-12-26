"""The calendar clerk: turns "parso" into a real date. All dates are Indian dates."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
FURTHEST = 3  # the courier accepts today to 3 days ahead
SUNDAY = 6
OFFSETS = {"today": 0, "tomorrow": 1, "day_after_tomorrow": 2, "in_three_days": 3}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
SLOT_ENDS = {"morning": time(12), "afternoon": time(16), "evening": time(20)}


def now():
    return datetime.now(IST)


def work_out(day, day_of_month, today):
    """The date the customer means, whether or not we can deliver on it. None if they named none."""
    if day in OFFSETS:
        return today + timedelta(days=OFFSETS[day])
    if day in WEEKDAYS:
        return today + timedelta(days=(WEEKDAYS.index(day) - today.weekday()) % 7)
    if day_of_month:  # "the 28th": the next 28th there is
        for ahead in range(62):
            if (today + timedelta(days=ahead)).day == day_of_month:
                return today + timedelta(days=ahead)
    return None


def problem_with(wanted, slot, moment):
    """Why we can't deliver then, or None if we can."""
    today = moment.date()
    if wanted < today:
        return "past"
    if wanted > today + timedelta(days=FURTHEST):
        return "too_far"
    if wanted.weekday() == SUNDAY:
        return "sunday"
    if wanted == today and moment.time() >= SLOT_ENDS.get(slot, SLOT_ENDS["evening"]):
        return "slot_over"
    return None


def nearest(wanted, slot, moment):
    """The allowed date closest to the one asked for, a later one if two are equally close."""
    days = [moment.date() + timedelta(days=ahead) for ahead in range(FURTHEST + 1)]
    allowed = [day for day in days if problem_with(day, slot, moment) is None]
    return min(allowed, key=lambda day: (abs(day - wanted), wanted > day))


def parse(text):
    return date.fromisoformat(text)
