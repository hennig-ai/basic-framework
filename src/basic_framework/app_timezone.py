"""
Time zone of the application.

proc_frame_start() sets it once: from the required INI key `[default] zeitzone`
or, in console-only mode, from its `zeitzone` parameter. The value is an IANA
name such as `Europe/Berlin`; daylight saving time follows from the name for
every single point in time.

Every wall-clock value of the framework uses this zone: log timestamps, the log
file name, error log copies and get_format_now_stamp(). (In-memory containers
are named with a running number, not a timestamp.) Applications use
now_in_app_timezone() and to_app_timezone() for the same purpose. The time zone
of the process (TZ, /etc/localtime, the Windows setting, a container running in
UTC) plays no part.

This module imports nothing else from the framework, so the low-level logging
modules can use it. Errors are logged lazily through proc_frame.log_and_raise,
which is fully loaded by the time any of these functions runs.
"""

from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Set by proc_frame_start() via set_app_timezone(); None until then.
_app_timezone: Optional[ZoneInfo] = None


def load_timezone(name: str) -> ZoneInfo:
    """Load an IANA time zone by name.

    Args:
        name: IANA name such as "Europe/Berlin". Surrounding whitespace is ignored.

    Returns:
        The ZoneInfo for the name.

    Raises:
        ValueError: If the name is empty or not a known IANA time zone.
    """
    from .proc_frame import log_and_raise

    stripped = name.strip()
    if not stripped:
        log_and_raise("Time zone name cannot be empty (expected an IANA name such as 'Europe/Berlin')")
    try:
        return ZoneInfo(stripped)
    except (ZoneInfoNotFoundError, ValueError):
        log_and_raise(f"Unknown time zone '{stripped}' (expected an IANA name such as 'Europe/Berlin')")


def set_app_timezone(zone: ZoneInfo) -> None:
    """Set the time zone of the application. Called by proc_frame_start() only."""
    global _app_timezone
    _app_timezone = zone


def clear_app_timezone() -> None:
    """Forget the time zone of the application. For tests that reset the framework state."""
    global _app_timezone
    _app_timezone = None


def current_app_timezone() -> Optional[ZoneInfo]:
    """The time zone of the application, or None before proc_frame_start().

    Only for the fallback logger, which must also log before proc_frame_start()
    (it then writes UTC with an explicit +00:00). Everything else uses
    get_app_timezone(), which fails when the zone is not set.
    """
    return _app_timezone


def get_app_timezone() -> ZoneInfo:
    """The time zone of the application, as set by proc_frame_start().

    `get_app_timezone().key` is the IANA name from the INI.

    Raises:
        RuntimeError: If proc_frame_start() has not been called yet.
    """
    if _app_timezone is None:
        from .proc_frame import log_and_raise

        log_and_raise(RuntimeError("Time zone of the application not set. Call proc_frame_start() first."))
    return _app_timezone


def now_in_app_timezone() -> datetime:
    """The current time in the time zone of the application (timezone-aware).

    Raises:
        RuntimeError: If proc_frame_start() has not been called yet.
    """
    return datetime.now(get_app_timezone())


def to_app_timezone(moment: datetime) -> datetime:
    """Convert a point in time into the time zone of the application.

    Args:
        moment: A timezone-aware datetime. A naive datetime is rejected: whether
            it means UTC or some local time is the caller's decision, so the
            caller attaches the zone first (e.g. `moment.replace(tzinfo=timezone.utc)`).

    Returns:
        The same point in time, expressed in the time zone of the application.

    Raises:
        ValueError: If `moment` is naive.
        RuntimeError: If proc_frame_start() has not been called yet.
    """
    if moment.tzinfo is None or moment.utcoffset() is None:
        from .proc_frame import log_and_raise

        log_and_raise(
            f"to_app_timezone() needs a timezone-aware datetime, got naive {moment.isoformat()}"
        )
    return moment.astimezone(get_app_timezone())


def format_log_timestamp(moment: datetime) -> str:
    """Timestamp format of the log: `2026-12-19 13:57:47.370374+01:00`.

    The offset keeps entries unambiguous in the repeated hour when daylight
    saving time ends.

    Args:
        moment: A timezone-aware datetime.
    """
    return moment.isoformat(sep=" ", timespec="microseconds")
