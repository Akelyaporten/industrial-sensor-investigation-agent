"""From the repository root, run python -i -m examples.quality_walkthrough."""

from pathlib import Path
from pprint import pprint

from sensor_agent.batch import load_batch
from sensor_agent.quality import QualityChecker


if __name__ == "__main__":
    batch = load_batch(Path(__file__).parent / "quality-demo")
    print("Receipt order (position, ID, event time, receipt time, mm/s RMS)")
    for row in batch.events:
        print(row.position, row.event_id, row.event_time.time(), row.received_at.time(),
              row.vibration_rms_mm_s)

    checker = QualityChecker(batch)
    report = checker.check_data_quality("M01")
    print("\nQuality report")
    pprint(report, sort_dicts=False)

    samples = checker.samples("M01")
    print("\nUsable readings in measurement order (UTC)")
    for sample in samples:
        print(sample.event_time.time(), sample.event_id, sample.vibration_rms_mm_s)
