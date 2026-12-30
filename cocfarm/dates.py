"""Moments as the player reads them."""
import time

DAY = 86400


def time_of(moment: float) -> str:
    """1:45 PM"""
    return time.strftime("%I:%M %p", time.localtime(moment)).lstrip("0")


def hour_of(moment: float) -> str:
    """5 PM"""
    hour = time.localtime(moment).tm_hour
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def day_of(moment: float) -> str:
    """Dec 22"""
    return f"{time.strftime('%b', time.localtime(moment))} {time.localtime(moment).tm_mday}"


def minute_of(moment: float) -> str:
    """Dec 22, 1:45 PM"""
    return f"{day_of(moment)}, {time_of(moment)}"


def lately(moment: float) -> str:
    """The time, or the day if that was more than a day ago."""
    return time_of(moment) if time.time() - moment < DAY else day_of(moment)


def soon(moment: float) -> str:
    """A moment that is to come: "at 1:45 PM", "tomorrow at 1:45 PM" or "on Fri at 1:45 PM"."""
    now, then = time.localtime(time.time()), time.localtime(moment)
    noon = lambda day: time.mktime((day.tm_year, day.tm_mon, day.tm_mday, 12, 0, 0, 0, 0, -1))
    days = round((noon(then) - noon(now)) / DAY)
    day = "" if days < 1 else "tomorrow " if days == 1 else f"on {time.strftime('%a', then)} " if days < 7 else f"on {day_of(moment)} "
    return f"{day}at {time_of(moment)}"
