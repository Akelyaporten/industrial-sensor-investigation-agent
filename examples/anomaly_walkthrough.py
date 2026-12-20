"""From the repository root, run python -i -m examples.anomaly_walkthrough."""

from datetime import datetime, timedelta, timezone
from pprint import pprint

from sensor_agent.anomalies import AnomalyDetector
from sensor_agent.batch import Batch, Event, P0_STEP


def example_batch() -> Batch:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    values = (2.1, 5.1, 5.4, 5.8, 6.2, 5.7, 2.3)
    events = []
    for index, value in enumerate(values):
        when = start + index * P0_STEP
        events.append(Event(f"S{index}", "M01", when, when + timedelta(seconds=1), value, index))
    return Batch(start, start + len(events) * P0_STEP, ("M01",), tuple(events), (), (), None)


if __name__ == "__main__":
    batch = example_batch()
    for event in batch.events:
        print(event.event_id, event.event_time.time(), event.vibration_rms_mm_s, "mm/s RMS")
    detector = AnomalyDetector(batch)
    report = detector.detect_anomalies("M01", threshold=5.0, min_samples=3)
    pprint(report, sort_dicts=False)
