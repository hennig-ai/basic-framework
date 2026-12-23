"""
CSV log line formatting for the stdlib-logging-backed LoggingObject.

CSV format (Level column added after Method, before Message):
Timestamp;Application;Version;PID;ThreadID;ThreadName;Class;Method;Level;Message

The Timestamp is taken in the time zone of the application and carries its
offset: `2026-12-19 13:57:47.370374+01:00`.
"""

import logging
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from .app_timezone import format_log_timestamp

CSV_LOG_HEADER: str = "Timestamp;Application;Version;PID;ThreadID;ThreadName;Class;Method;Level;Message"

_CSV_FORMAT: str = (
    "%(asctime)s;%(app_name)s;%(app_version)s;%(process)d;"
    "%(thread)d;%(threadName)s;%(classinfo)s;%(funcName)s;%(levelname)s;%(message)s"
)


class CsvLogFormatter(logging.Formatter):
    """Formats a LogRecord as one semicolon-separated CSV line.

    PID/ThreadID/ThreadName/Method/Level come from stdlib's own LogRecord
    fields (Method populated via the caller-supplied `stacklevel`).
    `app_name`/`app_version` are stamped by AppContextFilter; `classinfo` is
    supplied per-call via `extra=` by LoggingObject, since "class of the
    caller" is not a stdlib LogRecord concept.
    """

    def __init__(self, timezone: ZoneInfo) -> None:
        """
        Args:
            timezone: Time zone of the application; the Timestamp column is
                written in it, with offset, whatever the zone of the process.
        """
        super().__init__(fmt=_CSV_FORMAT)
        self._timezone: ZoneInfo = timezone

    def formatTime(self, record: logging.LogRecord, datefmt: Optional[str] = None) -> str:
        # base Formatter.formatTime() goes through time.struct_time in the
        # zone of the process, which has no fractional-second field and no
        # notion of the application's zone. datetime.fromtimestamp() with the
        # zone keeps the microseconds and yields the correct offset, also in
        # the repeated hour when daylight saving time ends.
        return format_log_timestamp(datetime.fromtimestamp(record.created, self._timezone))


class AppContextFilter(logging.Filter):
    """Stamps the constant-per-instance app_name/app_version onto every record."""

    def __init__(self, app_name: str, app_version: str) -> None:
        super().__init__()
        self._app_name = app_name
        self._app_version = app_version

    def filter(self, record: logging.LogRecord) -> bool:
        record.app_name = self._app_name  # type: ignore[attr-defined]
        record.app_version = self._app_version  # type: ignore[attr-defined]
        return True
