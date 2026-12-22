"""Offline loader for the P0 simulation. Never register this as an ADK tool."""

import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

P0_STEP = timedelta(seconds=10)


class InputError(ValueError):
    """The source or row cannot be used as evidence."""


@dataclass(frozen=True)
class Event:
    event_id: str
    motor_id: str
    event_time: datetime
    received_at: datetime
    vibration_rms_mm_s: float
    position: int


@dataclass(frozen=True)
class Interval:
    log_id: str
    motor_id: str
    start: datetime
    end_exclusive: datetime
    mode: str


@dataclass(frozen=True)
class RejectedEvent:
    position: int
    event_id: str | None
    motor_id: str | None
    reason: str


@dataclass(frozen=True)
class Batch:
    start: datetime
    end_exclusive: datetime
    motors: tuple[str, ...]
    events: tuple[Event, ...]
    rejected: tuple[RejectedEvent, ...]
    intervals: tuple[Interval, ...]
    log_error: str | None


def _decode(raw: bytes | None, name: str, key: str) -> dict:
    if raw is None:
        raise InputError(f"{name} unavailable or invalid JSON")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise InputError(f"{name} unavailable or invalid JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        raise InputError(f"{name} requires a {key} list")
    return data


def _text(row: dict, key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"Missing or invalid {key}")
    return value


def parse_utc(value: str, key: str) -> datetime:
    """Apply the same timestamp contract to batch rows and context requests."""
    if not isinstance(value, str):
        raise InputError(f"Invalid UTC timestamp for {key}")
    # Require explicit UTC and avoid silently truncating sub-microsecond data.
    if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
    raise InputError(f"Invalid UTC timestamp for {key}")


def _window(row: dict) -> tuple[datetime, datetime]:
    start = parse_utc(row.get("start"), "start")
    end = parse_utc(row.get("end_exclusive"), "end_exclusive")
    if end <= start:
        raise InputError("end_exclusive must follow start")
    return start, end


def _motor(row: dict, motors: tuple[str, ...]) -> str:
    motor = _text(row, "motor_id")
    if motor not in motors:
        raise InputError("Unknown motor_id")
    return motor


def _intervals(raw: bytes | None, motors: tuple[str, ...]) -> tuple[Interval, ...]:
    result = []
    for pos, row in enumerate(_decode(raw, "operating_log.json", "intervals")["intervals"]):
        try:
            if not isinstance(row, dict):
                raise InputError("Expected an object")
            start, end = _window(row)
            result.append(Interval(_text(row, "log_id"), _motor(row, motors),
                                   start, end, _text(row, "mode")))
        except InputError as exc:
            raise InputError(f"intervals[{pos}] {exc}") from exc
    return tuple(result)


def load_batch(directory: Path) -> Batch:
    """Read two fixed filenames in an operator-selected directory, in file order."""
    try:
        measurements = (directory / "measurements.json").read_bytes()
    except OSError as exc:
        raise InputError("measurements.json unavailable or invalid JSON") from exc
    try:
        log = (directory / "operating_log.json").read_bytes()
    except OSError:
        log = None
    return parse_batch(measurements, log)


def parse_batch(measurements: bytes, log: bytes | None) -> Batch:
    """Parse the same bytes used for input fingerprints."""
    data = _decode(measurements, "measurements.json", "events")
    start, end = _window(data)
    seconds = data.get("interval_seconds")
    if type(seconds) is not int or seconds != P0_STEP.total_seconds() or (end - start) % P0_STEP:
        raise InputError("P0 requires a complete grid of 10-second slots")
    ids = data.get("motors")
    if not isinstance(ids, list) or not ids or not all(isinstance(m, str) and m.strip() for m in ids):
        raise InputError("Expected a nonempty list of motor IDs")
    if len(set(ids)) != len(ids):
        raise InputError("Duplicate motor in batch header")
    motors = tuple(ids)

    events, rejected = [], []
    for pos, row in enumerate(data["events"]):
        if not isinstance(row, dict):
            rejected.append(RejectedEvent(pos, None, None, "Expected an object"))
            continue
        try:
            event_id = _text(row, "event_id")
            motor = _motor(row, motors)
            when = parse_utc(row.get("event_time"), "event_time")
            received = parse_utc(row.get("received_at"), "received_at")
            if not start <= when < end or (when - start) % P0_STEP:
                raise InputError("event_time outside the batch or off grid")
            value = row.get("vibration_rms_mm_s")
            if type(value) not in (int, float) or value < 0 or not math.isfinite(value):
                raise InputError("Invalid vibration_rms_mm_s")
            events.append(Event(event_id, motor, when, received, value, pos))
        except (InputError, OverflowError) as exc:
            eid, mid = row.get("event_id"), row.get("motor_id")
            rejected.append(RejectedEvent(pos, eid if isinstance(eid, str) else None,
                                          mid if isinstance(mid, str) else None, str(exc)))

    # Dropping one invalid interval could hide an overlap. Withhold context as a unit.
    try:
        intervals = _intervals(log, motors)
        log_error = None
    except InputError as exc:
        intervals, log_error = (), str(exc)
    return Batch(start, end, motors, tuple(events), tuple(rejected), intervals, log_error)
