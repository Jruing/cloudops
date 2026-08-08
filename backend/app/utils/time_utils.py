"""时间工具：统一使用 UTC+8（北京时间）作为业务时间。"""
from datetime import datetime, timedelta, timezone

TZ_UTC8 = timezone(timedelta(hours=8))

# 统一的时间显示格式：yyyy-mm-dd hh:mm:ss
FMT_DATETIME = "%Y-%m-%d %H:%M:%S"


def utc8_now() -> datetime:
    """返回当前 UTC+8 时间（带时区信息）。"""
    return datetime.now(TZ_UTC8)


def fmt_dt(dt: datetime | None) -> str | None:
    """格式化为 yyyy-mm-dd hh:mm:ss；None 原样返回。"""
    if dt is None:
        return None
    return dt.strftime(FMT_DATETIME)
