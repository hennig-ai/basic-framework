"""
Tests for the time zone of the application (basic_framework 5.0.0).

- proc_frame_start() requires [default] zeitzone (full mode) or the zeitzone
  parameter (console-only mode); missing, empty or unknown names abort the start.
- Log timestamps are written in that zone with offset, independent of the time
  zone of the process - in winter, in summer and in the repeated hour when
  daylight saving time ends.
- The fallback logger writes UTC with +00:00 before proc_frame_start().
- get_app_timezone(), now_in_app_timezone(), to_app_timezone().
"""

import logging
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Generator
from zoneinfo import ZoneInfo

import pytest

os.environ["BASIC_FRAMEWORK_DISABLE_BEEP"] = "1"

from basic_framework import proc_frame  # noqa: E402
from basic_framework import (  # noqa: E402
    get_app_timezone,
    now_in_app_timezone,
    to_app_timezone,
)
from basic_framework.csv_log_formatter import CsvLogFormatter  # noqa: E402
from basic_framework.logging_fallback import log_msg as fallback_log_msg  # noqa: E402

BERLIN = ZoneInfo("Europe/Berlin")
LONDON = ZoneInfo("Europe/London")

# Timestamp column with offset, as written into every log line
LOG_TIMESTAMP = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{6}[+-]\d{2}:\d{2}"


@pytest.fixture(autouse=True)
def reset_proc_frame_state() -> Generator[None, None, None]:
    """Reset proc_frame global state before and after each test."""
    _reset()
    yield
    _reset()


def _reset() -> None:
    if proc_frame._default_logger is not None:
        proc_frame._default_logger.close()
    proc_frame._default_logger = None
    proc_frame._initialized = False
    proc_frame._ini_config_file = None
    proc_frame._config_dir = None
    proc_frame._lock_file_handle = None
    proc_frame._lock_file_path = None


def _write_ini(temp_dir: Path, default_section: str) -> Path:
    config_path = temp_dir / "config.ini"
    config_path.write_text(
        f"""[default]
single_instance = false
{default_section}

[logging]
console_output = false
level = INFO
""",
        encoding="utf-8",
    )
    return config_path


def _format_at(formatter: CsvLogFormatter, moment_utc: datetime) -> str:
    """Timestamp column the formatter writes for a record created at moment_utc."""
    record = logging.LogRecord("test", logging.INFO, __file__, 1, "msg", None, None)
    record.created = moment_utc.timestamp()
    return formatter.formatTime(record)


# =============================================================================
# proc_frame_start(): required time zone
# =============================================================================


class TestZeitzoneInIni:
    """[default] zeitzone in full mode."""

    def test_missing_zeitzone_raises(self, temp_dir: Path) -> None:
        config_path = _write_ini(temp_dir, "")

        with pytest.raises(ValueError, match="'zeitzone' is required in section \\[default\\]"):
            proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path))

    def test_empty_zeitzone_raises(self, temp_dir: Path) -> None:
        config_path = _write_ini(temp_dir, "zeitzone =")

        with pytest.raises(ValueError, match="'zeitzone' cannot be empty"):
            proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path))

    def test_unknown_zeitzone_raises(self, temp_dir: Path) -> None:
        config_path = _write_ini(temp_dir, "zeitzone = Europe/Nirgendwo")

        with pytest.raises(ValueError, match="Unknown time zone 'Europe/Nirgendwo'"):
            proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path))

    def test_fixed_offset_name_is_not_an_iana_zone(self, temp_dir: Path) -> None:
        """A fixed offset knows no daylight saving time - not accepted."""
        config_path = _write_ini(temp_dir, "zeitzone = +01:00")

        with pytest.raises(ValueError, match="Unknown time zone"):
            proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path))

    def test_zeitzone_is_set(self, temp_dir: Path) -> None:
        config_path = _write_ini(temp_dir, "zeitzone = Europe/Berlin")

        proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path))

        assert get_app_timezone() == BERLIN
        assert get_app_timezone().key == "Europe/Berlin"

    def test_parameter_together_with_ini_raises(self, temp_dir: Path) -> None:
        """With an INI file the INI is the only source - no second one."""
        config_path = _write_ini(temp_dir, "zeitzone = Europe/Berlin")

        with pytest.raises(ValueError, match="only allowed in console-only mode"):
            proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path), zeitzone="Europe/London")

    def test_log_file_lines_carry_offset(self, temp_dir: Path) -> None:
        config_path = _write_ini(temp_dir, "zeitzone = Europe/Berlin")
        proc_frame.proc_frame_start("test_app", "1.0.0", str(config_path))

        proc_frame.log_info("Zeile mit Offset")

        log_path = proc_frame._default_logger.log_filepath  # type: ignore[union-attr]
        assert log_path is not None
        proc_frame.close_log()
        lines = Path(log_path).read_text(encoding="utf-8").splitlines()
        line = next(entry for entry in lines if "Zeile mit Offset" in entry)
        assert re.match(rf"^{LOG_TIMESTAMP};test_app;", line) is not None


class TestZeitzoneConsoleOnly:
    """zeitzone parameter in console-only mode."""

    def test_missing_parameter_raises(self) -> None:
        with pytest.raises(ValueError, match="'zeitzone' is required in console-only mode"):
            proc_frame.proc_frame_start("test_app", "1.0.0")

    def test_unknown_parameter_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown time zone 'Mitteleuropa'"):
            proc_frame.proc_frame_start("test_app", "1.0.0", zeitzone="Mitteleuropa")

    def test_empty_parameter_raises(self) -> None:
        with pytest.raises(ValueError, match="cannot be empty"):
            proc_frame.proc_frame_start("test_app", "1.0.0", zeitzone="")

    def test_parameter_is_set(self) -> None:
        proc_frame.proc_frame_start("test_app", "1.0.0", zeitzone="Europe/London")

        assert get_app_timezone() == LONDON

    def test_console_lines_carry_offset(self, capsys: pytest.CaptureFixture[str]) -> None:
        proc_frame.proc_frame_start("test_app", "1.0.0", zeitzone="Europe/Berlin")

        proc_frame.log_info("Konsole mit Offset")
        out = capsys.readouterr().out
        line = next(entry for entry in out.splitlines() if "Konsole mit Offset" in entry)

        assert re.match(rf"^{LOG_TIMESTAMP};test_app;", line) is not None


# =============================================================================
# Log timestamps: zone of the application, with offset
# =============================================================================


class TestLogTimestamp:
    """CsvLogFormatter writes the time zone of the application with offset."""

    def test_winter_berlin(self) -> None:
        moment = datetime(2026, 12, 19, 12, 57, 47, 250000, tzinfo=timezone.utc)

        assert _format_at(CsvLogFormatter(BERLIN), moment) == "2026-12-19 13:57:47.250000+01:00"

    def test_summer_berlin(self) -> None:
        moment = datetime(2026, 7, 1, 8, 0, 0, tzinfo=timezone.utc)

        assert _format_at(CsvLogFormatter(BERLIN), moment) == "2026-07-01 10:00:00.000000+02:00"

    def test_repeated_hour_when_dst_ends_stays_unambiguous(self) -> None:
        """25.10.2026: 02:30 Berlin time happens twice - the offset tells them apart."""
        formatter = CsvLogFormatter(BERLIN)
        first = datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc)
        second = first + timedelta(hours=1)

        assert _format_at(formatter, first) == "2026-10-25 02:30:00.000000+02:00"
        assert _format_at(formatter, second) == "2026-10-25 02:30:00.000000+01:00"

    def test_london_as_counter_check(self) -> None:
        formatter = CsvLogFormatter(LONDON)

        winter = datetime(2026, 12, 19, 12, 57, 47, 250000, tzinfo=timezone.utc)
        summer = datetime(2026, 7, 1, 8, 0, 0, tzinfo=timezone.utc)

        assert _format_at(formatter, winter) == "2026-12-19 12:57:47.250000+00:00"
        assert _format_at(formatter, summer) == "2026-07-01 09:00:00.000000+01:00"

    @pytest.mark.skipif(sys.platform == "win32", reason="time.tzset() exists only on Unix")
    def test_independent_of_process_time_zone(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A process in another zone (here New York) still logs Berlin time."""
        monkeypatch.setenv("TZ", "America/New_York")
        time.tzset()
        try:
            moment = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)

            assert _format_at(CsvLogFormatter(BERLIN), moment) == "2026-12-19 13:00:00.000000+01:00"
        finally:
            monkeypatch.undo()
            time.tzset()


# =============================================================================
# Fallback logger
# =============================================================================


class TestFallbackLogger:
    """logging_fallback writes UTC with +00:00 until the zone is known."""

    def test_before_proc_frame_start_utc_with_offset(self, capsys: pytest.CaptureFixture[str]) -> None:
        fallback_log_msg("vor dem Start")
        out = capsys.readouterr().out

        assert re.match(rf"^{LOG_TIMESTAMP} \[LOGGING_FALLBACK\] INFO: vor dem Start", out) is not None
        assert re.match(r"^\S+ \S+\+00:00 ", out) is not None

    def test_after_zone_is_set_app_zone(
        self, capsys: pytest.CaptureFixture[str], app_timezone_berlin: ZoneInfo
    ) -> None:
        fallback_log_msg("nach dem Setzen")
        out = capsys.readouterr().out

        expected_offset = datetime.now(app_timezone_berlin).isoformat()[-6:]
        assert re.match(rf"^\S+ \S+{re.escape(expected_offset)} \[LOGGING_FALLBACK\]", out) is not None


# =============================================================================
# Public functions
# =============================================================================


class TestPublicFunctions:
    """get_app_timezone(), now_in_app_timezone(), to_app_timezone()."""

    def test_get_before_start_raises(self) -> None:
        with pytest.raises(RuntimeError, match="Call proc_frame_start\\(\\) first"):
            get_app_timezone()

    def test_now_before_start_raises(self) -> None:
        with pytest.raises(RuntimeError, match="Call proc_frame_start\\(\\) first"):
            now_in_app_timezone()

    def test_now_is_aware_and_in_app_zone(self, app_timezone_berlin: ZoneInfo) -> None:
        now = now_in_app_timezone()

        assert now.tzinfo == app_timezone_berlin
        assert abs(now - datetime.now(timezone.utc)) < timedelta(seconds=5)

    def test_to_app_timezone_winter_and_summer(self, app_timezone_berlin: ZoneInfo) -> None:
        winter = to_app_timezone(datetime(2026, 12, 21, 11, 22, tzinfo=timezone.utc))
        summer = to_app_timezone(datetime(2026, 7, 1, 10, 0, tzinfo=timezone.utc))

        assert (winter.hour, winter.minute, winter.utcoffset()) == (12, 22, timedelta(hours=1))
        assert (summer.hour, summer.utcoffset()) == (12, timedelta(hours=2))

    def test_to_app_timezone_with_other_offset(self, app_timezone_berlin: ZoneInfo) -> None:
        moment = datetime(2026, 12, 22, 10, 0, tzinfo=timezone(timedelta(hours=-5)))

        assert to_app_timezone(moment).hour == 16

    def test_to_app_timezone_rejects_naive(self, app_timezone_berlin: ZoneInfo) -> None:
        with pytest.raises(ValueError, match="needs a timezone-aware datetime"):
            to_app_timezone(datetime(2026, 12, 22, 10, 0))
