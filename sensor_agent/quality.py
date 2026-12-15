"""Deterministic P0 quality checks on a fixed, validated batch."""

from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta

from .batch import Batch, Event, InputError, P0_STEP

P0_DELAY_LIMIT = timedelta(seconds=10)


def _utc(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _reference(event: Event) -> dict:
    return {
        "event_id": event.event_id,
        "position": event.position,
        "event_time": _utc(event.event_time),
        "received_at": _utc(event.received_at),
    }


def _timing(events: list[Event]) -> tuple[list, list]:
    """Inspect receipt order before grouping or sorting."""
    delayed, out_of_order = [], []
    latest = None
    for event in events:
        delay = event.received_at - event.event_time
        if delay > P0_DELAY_LIMIT:
            delayed.append({**_reference(event), "delay_seconds": delay.total_seconds()})
        if latest is not None and event.event_time < latest.event_time:
            out_of_order.append({**_reference(event), "prior_latest": _reference(latest)})
        else:
            latest = event
    return delayed, out_of_order


def _resolve_ids(by_id: dict[str, list[Event]]) -> tuple[dict, list, list]:
    """Keep the earliest equivalent receipt and withhold conflicting identities."""
    kept, duplicates, conflicts = {}, [], []
    for event_id, receipts in by_id.items():
        by_payload = defaultdict(list)
        for event in receipts:
            by_payload[event.event_time, event.vibration_rms_mm_s].append(event)
        for copies in by_payload.values():
            if len(copies) > 1:
                duplicates.append({
                    "event_id": event_id,
                    "event_time": _utc(copies[0].event_time),
                    "positions": [e.position for e in copies],
                })
        if len(by_payload) > 1:
            conflicts.append({
                "event_id": event_id,
                "receipts": [{**_reference(e), "vibration_rms_mm_s": e.vibration_rms_mm_s}
                             for e in receipts],
            })
        else:
            kept[event_id] = min(receipts, key=lambda e: (e.received_at, e.position))
    return kept, duplicates, conflicts


class QualityChecker:
    """Bind the batch once so callers only select a motor."""

    def __init__(self, batch: Batch):
        self._batch = batch

    def check_data_quality(self, motor_id: str) -> dict:
        """Return P0 counts, timing evidence and unusable slots for one motor."""
        if motor_id not in self._batch.motors:
            return {"status": "error", "code": "UNKNOWN_MOTOR", "motor_id": motor_id}
        report, _ = self._analyze(motor_id)
        return report

    def samples(self, motor_id: str) -> tuple[Event, ...]:
        """Provide usable samples in event-time order for later persistence checks."""
        if motor_id not in self._batch.motors:
            raise InputError("Unknown motor_id")
        _, samples = self._analyze(motor_id)
        return samples

    def _analyze(self, motor_id: str) -> tuple[dict, tuple[Event, ...]]:
        batch = self._batch
        events = [e for e in batch.events if e.motor_id == motor_id]
        rejected = [asdict(r) for r in batch.rejected if r.motor_id == motor_id]
        delayed, out_of_order = _timing(events)

        by_id = defaultdict(list)
        slot_ids = defaultdict(set)
        for event in events:
            by_id[event.event_id].append(event)
            slot_ids[event.event_time].add(event.event_id)
        kept, duplicates, conflicts = _resolve_ids(by_id)

        # Visit every expected slot. A repeat at one time cannot fill a different slot.
        expected = (batch.end_exclusive - batch.start) // P0_STEP
        samples, missing, unresolved = [], [], []
        for index in range(expected):
            when = batch.start + index * P0_STEP
            ids = slot_ids.get(when)
            if not ids:
                missing.append(_utc(when))
                continue
            if len(ids) == 1:
                (event_id,) = ids
                if event_id in kept:
                    samples.append(kept[event_id])
                    continue
            unresolved.append({"event_time": _utc(when), "event_ids": sorted(ids)})

        report = {
            "status": "success",
            "policy_id": "P0",
            "motor_id": motor_id,
            "received_count": len(events) + len(rejected),
            "rejected": rejected,
            "unique_count": len(by_id),
            "expected_count": expected,
            "usable_count": len(samples),
            "duplicates": duplicates,
            "identity_conflicts": conflicts,
            "delayed": delayed,
            "out_of_order": out_of_order,
            "missing_slots": missing,
            "unresolved_slots": unresolved,
        }
        return report, tuple(samples)
