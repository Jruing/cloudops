"""时间工具：统一使用 UTC+8（北京时间）作为业务时间。"""
from datetime import datetime, timedelta, timezone

TZ_UTC8 = timezone(timedelta(hours=8))


def utc8_now() -> datetime:
    """返回当前 UTC+8 时间（带时区信息）。"""
    return datetime.now(TZ_UTC8)
