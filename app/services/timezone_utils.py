from datetime import datetime, date, time
from zoneinfo import ZoneInfo


def local_day_bounds_to_utc(local_date: date, tz_name: str) -> tuple[datetime, datetime]:
    """
    Given a calendar date and an IANA timezone name, return the UTC
    datetime range covering that entire local day (midnight to midnight).
    """
    tz = ZoneInfo(tz_name)
    day_start_local = datetime.combine(local_date, time.min, tzinfo=tz)
    day_end_local = datetime.combine(local_date, time.max, tzinfo=tz)

    return (
        day_start_local.astimezone(ZoneInfo("UTC")),
        day_end_local.astimezone(ZoneInfo("UTC")),
    )


def combine_local_to_utc(local_date: date, local_time: time, tz_name: str) -> datetime:
    """
    Combine a date + time-of-day in the business's local timezone into
    a UTC-aware datetime.
    """
    tz = ZoneInfo(tz_name)
    local_dt = datetime.combine(local_date, local_time, tzinfo=tz)
    return local_dt.astimezone(ZoneInfo("UTC"))


def utc_to_local(dt_utc: datetime, tz_name: str) -> datetime:
    """Convert a UTC-aware datetime into the business's local timezone."""
    return dt_utc.astimezone(ZoneInfo(tz_name))
