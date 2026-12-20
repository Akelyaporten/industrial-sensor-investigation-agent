"""Offline P0 detection on each motor's usable, time-ordered samples."""

from .batch import Batch, Event, P0_STEP
from .quality import QualityChecker

P0_THRESHOLD = 5.0
P0_MIN_SAMPLES = 3


def _window(run: list[Event]) -> dict:
    first, last = run[0], run[-1]
    peak = max(run, key=lambda e: e.vibration_rms_mm_s)
    persistent = len(run) >= P0_MIN_SAMPLES
    return {
        "start_time": first.event_time.isoformat(),
        "last_sample_time": last.event_time.isoformat(),
        "span_seconds": (last.event_time - first.event_time).total_seconds(),
        "sample_count": len(run),
        "event_ids": [e.event_id for e in run],
        "persistent": persistent,
        "confirmed_at": run[P0_MIN_SAMPLES - 1].event_time.isoformat() if persistent else None,
        "peak": peak.vibration_rms_mm_s,
        "peak_time": peak.event_time.isoformat(),
        "peak_event_id": peak.event_id,
    }


class AnomalyDetector:
    """Apply the simulation policy to one validated batch."""

    def __init__(self, batch: Batch):
        self._motors = batch.motors
        self._quality = QualityChecker(batch)

    def detect_anomalies(self, motor_id: str, threshold: float, min_samples: int) -> dict:
        """Return elevated runs and their supporting IDs under the fixed P0 policy.

        Args:
            motor_id: Motor in the loaded batch.
            threshold: Inclusive vibration threshold in mm/s RMS. P0 requires 5.0.
            min_samples: Consecutive readings required for persistence. P0 requires 3.
        """
        policy = {"policy_id": "P0", "motor_id": motor_id, "threshold": P0_THRESHOLD,
                  "min_samples": P0_MIN_SAMPLES, "unit": "mm/s RMS"}
        if motor_id not in self._motors:
            return {**policy, "status": "error", "code": "UNKNOWN_MOTOR"}
        if (type(threshold) not in (int, float) or threshold != P0_THRESHOLD
                or type(min_samples) is not int or min_samples != P0_MIN_SAMPLES):
            return {**policy, "status": "error", "code": "POLICY_MISMATCH"}

        samples = self._quality.samples(motor_id)
        if not samples:
            return {**policy, "status": "error", "code": "NO_USABLE_SAMPLES"}

        windows = []
        run = []
        for sample in samples:
            elevated = sample.vibration_rms_mm_s >= threshold
            if run and (not elevated or sample.event_time - run[-1].event_time != P0_STEP):
                windows.append(_window(run))
                run = []
            # An elevated reading after a gap starts the next run immediately.
            if elevated:
                run.append(sample)
        if run:
            windows.append(_window(run))

        return {**policy, "status": "success", "windows": windows}
