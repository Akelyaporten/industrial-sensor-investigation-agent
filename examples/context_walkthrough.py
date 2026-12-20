"""Run python -i -m examples.context_walkthrough from the repository root."""

from dataclasses import replace
from datetime import timedelta

from examples.anomaly_walkthrough import example_batch
from sensor_agent.anomalies import AnomalyDetector
from sensor_agent.batch import Batch, Interval
from sensor_agent.context import OperatingContext


def transition_batch() -> Batch:
    batch = example_batch()
    change = batch.start + timedelta(seconds=30)
    return replace(batch, intervals=(
        Interval("L1", "M01", batch.start, change, "STARTUP"),
        Interval("L2", "M01", change, batch.end_exclusive, "RUNNING"),
    ))


if __name__ == "__main__":
    batch = transition_batch()
    detection = AnomalyDetector(batch).detect_anomalies("M01", 5.0, 3)
    window = detection["windows"][0]
    context = OperatingContext(batch).get_operating_context(
        "M01", window["start_time"], window["last_sample_time"])
    print("Event  Measurement time (UTC)      Mode     Log")
    for row in context["samples"]:
        print(row["event_id"], row["event_time"], row["mode"], row["matches"][0]["log_id"])
