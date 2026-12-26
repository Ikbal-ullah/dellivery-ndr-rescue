from datetime import date, datetime

import pytest

import dates

FRIDAY = datetime(2026, 12, 25, 10, tzinfo=dates.IST)


@pytest.mark.parametrize("day, expected", [
    ("today", 25), ("tomorrow", 26), ("day_after_tomorrow", 27), ("in_three_days", 28),
    ("friday", 25), ("monday", 28), ("thursday", 31),
])
def test_words_become_dates(day, expected):
    assert dates.work_out(day, None, FRIDAY.date()) == date(2026, 12, expected)


def test_a_date_number_means_the_next_one():
    assert dates.work_out(None, 28, FRIDAY.date()) == date(2026, 12, 28)
    assert dates.work_out(None, 2, FRIDAY.date()) == date(2027, 1, 2)


@pytest.mark.parametrize("day, slot, problem", [
    (25, "evening", None), (26, "morning", None), (27, "morning", "sunday"), (28, "morning", None),
    (29, "morning", "too_far"), (24, "morning", "past"),
])
def test_the_delivery_rules(day, slot, problem):
    assert dates.problem_with(date(2026, 12, day), slot, FRIDAY) == problem


def test_a_slot_that_is_over_today_is_refused():
    afternoon = FRIDAY.replace(hour=17)
    assert dates.problem_with(FRIDAY.date(), "morning", afternoon) == "slot_over"
    assert dates.problem_with(FRIDAY.date(), "evening", afternoon) is None


def test_the_nearest_day_we_can_offer():
    assert dates.nearest(date(2026, 12, 27), "evening", FRIDAY) == date(2026, 12, 28)
    assert dates.nearest(date(2026, 12, 31), "evening", FRIDAY) == date(2026, 12, 28)
