from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo


def combine_local_to_utc(local_date: date, local_time: time, tz_name: str) -> datetime:
    local = datetime.combine(local_date, local_time, tzinfo=ZoneInfo(tz_name))
    return local.astimezone(timezone.utc)


def utc_to_local(moment: datetime, tz_name: str) -> datetime:
    return moment.astimezone(ZoneInfo(tz_name))
