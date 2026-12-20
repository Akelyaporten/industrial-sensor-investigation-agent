"""Look up operating evidence for a window of usable P0 readings."""

from .batch import Batch, Event, InputError, Interval, P0_STEP, parse_utc
from .quality import QualityChecker


def _match(event: Event, intervals: list[Interval], log_error: str | None) -> dict:
    """Match at measurement time. The interval beginning at a boundary owns it."""
    when = event.event_time
    matches = [i for i in intervals if i.start <= when < i.end_exclusive]
    if log_error is not None:
        coverage = "log_unavailable"
    elif not matches:
        coverage = "missing"
    elif len(matches) > 1:
        coverage = "overlap"
    elif matches[0].mode not in ("STARTUP", "RUNNING"):
        coverage = "unknown_mode"
    else:
        coverage = "covered"

    return {
        "event_id": event.event_id,
        "event_time": when.isoformat(),
        "coverage": coverage,
        "mode": matches[0].mode if coverage == "covered" else None,
        "matches": [
            {"log_id": i.log_id, "mode": i.mode, "start": i.start.isoformat(),
             "end_exclusive": i.end_exclusive.isoformat()}
            for i in matches
        ],
    }


class OperatingContext:
    """Bind the same validated batch used for quality checks and detection."""

    def __init__(self, batch: Batch):
        self._batch = batch
        self._quality = QualityChecker(batch)

    def get_operating_context(self, motor_id: str, start_time: str, end_time: str) -> dict:
        """Return log coverage for every sample, including the last one.

        Args:
            motor_id: Motor in the loaded batch.
            start_time: First sample's UTC timestamp from the detector.
            end_time: Last sample's UTC timestamp from the detector, inclusive.
        """
        batch = self._batch
        error = {"status": "error", "motor_id": motor_id}
        if motor_id not in batch.motors:
            return {**error, "code": "UNKNOWN_MOTOR"}
        try:
            start = parse_utc(start_time, "start_time")
            end = parse_utc(end_time, "end_time")
        except InputError as exc:
            return {**error, "code": "INVALID_TIME", "detail": str(exc)}
        if not batch.start <= start <= end < batch.end_exclusive:
            return {**error, "code": "INVALID_WINDOW"}
        if (start - batch.start) % P0_STEP or (end - batch.start) % P0_STEP:
            return {**error, "code": "OFF_GRID"}

        samples = [e for e in self._quality.samples(motor_id) if start <= e.event_time <= end]
        expected = (end - start) // P0_STEP + 1
        if len(samples) != expected:
            # Never use a log entry as a substitute for an absent measurement.
            present = {e.event_time for e in samples}
            grid = (start + index * P0_STEP for index in range(expected))
            return {**error, "code": "INCOMPLETE_SEQUENCE",
                    "unusable_slots": [t.isoformat() for t in grid if t not in present]}

        intervals = [i for i in batch.intervals if i.motor_id == motor_id]
        rows = [_match(e, intervals, batch.log_error) for e in samples]
        return {
            "status": "success",
            "policy_id": "P0",
            "motor_id": motor_id,
            "complete": all(row["coverage"] == "covered" for row in rows),
            "log_error": batch.log_error,
            "samples": rows,
        }
