# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Patch versions are bumped automatically by CI on every push to `main`, so not
every patch number corresponds to a published release. Only versions listed
below were tagged and released.

## [Unreleased]

## [5.0.0] - 2026-12-23

Two incompatible changes (a new required INI key and a new timestamp format in
the log), see "Upgrading to 5.0.0" below. Contains everything from 4.0.0.

### Added
- **Time zone of the application.** A required IANA name (e.g. `Europe/Berlin`)
  that every wall-clock value of the framework uses, independent of the time zone
  of the process - Windows, Linux and a Docker container running in UTC behave
  the same. Daylight saving time follows from the name for every point in time
- Public functions `get_app_timezone()` (the `ZoneInfo`; `.key` is the IANA name),
  `now_in_app_timezone()` (aware `datetime`) and `to_app_timezone(moment)`
  (converts an aware `datetime`; a naive one raises `ValueError`, because only
  the caller knows whether it means UTC or local time). All three raise
  `RuntimeError` before `proc_frame_start()`
- `proc_frame_start(..., zeitzone="Europe/Berlin")`: required in console-only mode
- `tzdata` is now a dependency (`zoneinfo` has no time zone database on Windows)

### Changed
- **Breaking:** `[default] zeitzone` is a **required** INI key in full mode - missing,
  empty or unknown names abort the start (`ValueError`), no default. Passing the
  `zeitzone` parameter together with an INI file raises as well (one source only)
- **Breaking:** the `Timestamp` column of the log is written in the time zone of the
  application **with offset**: `2026-12-19 13:57:47.370374+01:00` instead of
  `2026-12-19 13:57:47.370374`. The offset keeps entries unambiguous in the
  repeated hour when daylight saving time ends
- **Breaking:** `LoggingObject(...)` takes a required keyword argument
  `timezone: ZoneInfo`; `CsvLogFormatter` and `ErrorCopyHandler` take it as well
- Log file name, names of error log copies and `get_format_now_stamp()` use the
  time zone of the application; `get_format_now_stamp()` therefore needs
  `proc_frame_start()` first (`RuntimeError` otherwise)
- In-memory containers are named `Memory:<n>`, a running number unique within the
  process, instead of `Memory:<timestamp>`. The name is only a label; it no longer
  depends on any clock, so `ContainerInMemory`, `MarkdownDocument` tables and
  `DatabaseContainer` work without `proc_frame_start()`, and two containers created
  within the same clock tick no longer share a name
- The fallback logger (before or without `proc_frame_start()`) writes UTC with
  `+00:00`, afterwards the time zone of the application - never the unmarked
  time of the process

### Upgrading to 5.0.0
1. Add to the `[default]` section of every INI file passed to `proc_frame_start()`:
   ```ini
   ; Zeitzone der Anwendung als IANA-Name (Pflicht). Sommer-/Winterzeit ergibt sich daraus.
   zeitzone = Europe/Berlin
   ```
2. Console-only mode: pass `zeitzone="Europe/Berlin"` to `proc_frame_start()`.
3. Anything that parses log lines must accept the offset after the microseconds,
   e.g. `^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{6}[+-]\d{2}:\d{2};`.
4. Code that constructs `LoggingObject` directly passes `timezone=ZoneInfo(...)`.
5. Replace `datetime.now()` for wall-clock values (dates, times shown to people,
   file and folder names) with `now_in_app_timezone()`.

## [4.0.0] - 2026-12-22

### Changed (breaking)

`MarkdownDocument` no longer loses table rows silently. Files that were accepted before —
with rows missing — now raise a `ValueError` that names the file and the line:

- **A table needs its separator line.** A line starting with `|` that is not followed by a
  separator line (`|---|---|`) is a table row without a table head — typically the rest of
  a table interrupted by a blank line, an HTML comment or a text line. Before, a single such
  row was dropped as a header-only table, and several such rows became a second table under
  the same heading that `create_table_dictionary()` discarded with a warning. Lines that do
  not start with `|` but contain pipes stay text, as before — and are now kept as content
  instead of being dropped.
- **`create_table_dictionary()` raises on a second table under the same heading** instead of
  keeping the first and logging a warning.
- **`create_table_dictionary()` raises on a table without heading** — one above the first
  heading of the file — instead of skipping it with a warning. Tables are named after their
  heading, so such a table could never be returned.
- **HTML comments are recognized.** Lines from `<!--` to `-->` stay content of their node but
  are never read as a table, list or heading — a table row inside a comment (e.g. a
  deactivated entry kept below a table) is not a table. A comment ends an open table, as in
  GitHub Markdown, so a comment between two rows is reported as an interrupted table. A
  comment that is never closed raises, since it would swallow the rest of the file. Inside
  code blocks and front matter `<!--` is ordinary content.

Unchanged: a complete table without data rows (head and separator only) creates no table
node; tables whose head has at least two pipes, with or without leading pipes, parse as
before.

### Fixed
- Log file name now ends with the process id: `{app_name}_log_{YYYYMMDD_HHMM_SS}_{pid}.txt`. Processes that started within the same second (for example the pre-warmed job processes of livekit-agents on Linux) got the same file name before; since `CsvFileHandler` opens with `mode="w"`, each process truncated the file and they overwrote each other's lines

## [3.6.2] - 2026-08-22

No functional changes over 3.6.1 — the source is identical apart from this
changelog and the version number. Released so that deployments can pin the
version the `main` branch actually carries; 3.6.2 was created by CI's automatic
patch bump and was previously unpublished, which forced consumers back to the
3.6.1 pin.

## [3.6.1] - 2026-07-26

### Fixed
- `ColorConsoleHandler` no longer subscripts `logging.StreamHandler` at runtime. The subscript is only valid in the typeshed stubs and in Python 3.11+, so importing `basic_framework` on Python 3.10 raised `TypeError: 'type' object is not subscriptable`. It is now evaluated under `TYPE_CHECKING` only; type information for static checkers is preserved

## [3.6.0] - 2026-07-25

Not published to PyPI — superseded by 3.6.1.

### Added
- Per-call log level family: `log_debug()`, `log_info()`, `log_warning()`, `log_error()` — all exported at package level. Note that `log_error` was removed in 2.0.0 and is reintroduced here with different semantics: it logs an error without raising, whereas the old one was replaced by `log_and_raise()`
- `level` parameter on `log_msg()` for explicit per-call levels
- Global level threshold via INI `[logging] level` (`DEBUG`/`INFO`/`WARNING`/`ERROR`, case-insensitive). **Required** in full mode — missing or empty raises `ValueError`, no silent default. Capped at `ERROR`, since errors must always be logged
- `level` parameter on `proc_frame_start()`, effective in console-only mode (`config_file_path=None`); default `logging.INFO`
- `Level` column in the CSV log format, between `Method` and `Message`: `Timestamp;Application;Version;PID;ThreadID;ThreadName;Class;Method;Level;Message`

### Changed
- Logging is now internally backed by the standard library's `logging` module (migration phase 1). CSV formatting, red error console output and thread-filtered error-log copies are implemented as stdlib handlers: `CsvLogFormatter`, `CsvFileHandler`, `ColorConsoleHandler`, `ErrorCopyHandler`
- Caller method and line are resolved via stdlib's `stacklevel` instead of manual frame inspection; only the caller's class name still uses a dedicated frame walk
- `log_and_raise()` continues to log, beep and raise; it shares message building and the copy-on-error trigger with `log_error()`
- Internal console-only logging module renamed `logging.py` → `logging_fallback.py`. It exists solely to break circular imports for low-level modules and must not be used by application code
- Corrected the API used for console output

### Removed
- `error_only` parameter of `proc_frame_start()` — fully subsumed by `level=logging.ERROR` (or INI `[logging] level = ERROR`). A leftover `error_only` entry in `[logging]` now raises a clear error instead of being silently ignored. This was a deliberate, one-time exception to the project's API-stability rule

## [3.5.1] - 2026-04-12

### Changed
- `py.typed` is declared as package-data, so the type marker is reliably delivered in the wheel

### Removed
- Optional `chardet` support in `markdown_document`. It was an `ImportError`-guarded soft dependency that silently fell back to BOM-only detection — a graceful-degradation pattern at odds with the project's fail-fast rule. Encoding detection is now purely BOM-based. `chardet` was never a declared runtime dependency, so nothing changes for installs

## [3.4.1] - 2026-03-25

First release published to PyPI.

### Added
- `error_only` logging mode (removed again in 3.6.0)
- PyPI publish workflow using a Trusted Publisher (OIDC), triggered by publishing a GitHub release

## [3.3.0] - 2026-03-24

Tagged but not published to PyPI.

### Changed
- Full pyright strict-mode compliance across the codebase (146 errors → 0), including suppression of platform-specific type checks on Linux CI
- Dev dependencies consolidated into `pyproject.toml`
- Default branch renamed from `master` to `main`

## [2.0.0] - 2025-01-09

### Changed
- Version number now read from `pyproject.toml` via `importlib.metadata`
- Replaced `log_error` with `log_and_raise` for fail-fast error handling
- Updated documentation to reflect current API

### Removed
- Excel operations (ExcelBook, openpyxl dependency)
- `log_error` function (use `log_and_raise` instead)

### Added
- Environment variable support: `env_par_exists`, `get_env_value`, `get_env_int_value`, `get_env_float_value`, `get_env_bool_value`
- Automatic version bumping via GitHub Actions

## [1.0.0] - 2024-09-02

### Added
- Initial release as standalone package
- Abstract containers and iterators
- Condition system (equals, and, not)
- INI configuration with section inheritance
- Process framework with structured logging
- File system extensions
- Text file as table processing
