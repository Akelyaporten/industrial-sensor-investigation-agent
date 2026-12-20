"""M4 sequence rules, including the public Q04 gap and the five-reading exercise."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from examples.anomaly_walkthrough import example_batch
from sensor_agent.anomalies import AnomalyDetector
from sensor_agent.batch import load_batch

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def readings(*values):
    batch = example_batch()
    events = tuple(replace(e, vibration_rms_mm_s=value)
                   for e, value in zip(batch.events[:len(values)], values, strict=True))
    return replace(batch, events=events, end_exclusive=batch.start + timedelta(seconds=10 * len(values)))


def detect(batch, motor="M01"):
    return AnomalyDetector(batch).detect_anomalies(motor, 5.0, 3)


class AnomalyTests(unittest.TestCase):
    def test_exercise_start_confirmation_peak_and_last_are_distinct(self):
        result = detect(example_batch())
        (window,) = result["windows"]
        self.assertEqual(window["event_ids"], ["S1", "S2", "S3", "S4", "S5"])
        self.assertEqual(window["start_time"], "2026-01-01T00:00:10+00:00")
        self.assertEqual(window["confirmed_at"], "2026-01-01T00:00:30+00:00")
        self.assertEqual(window["peak_time"], "2026-01-01T00:00:40+00:00")
        self.assertEqual(window["last_sample_time"], "2026-01-01T00:00:50+00:00")
        self.assertEqual((window["peak"], window["peak_event_id"]), (6.2, "S4"))
        self.assertEqual(window["span_seconds"], 40)
        json.dumps(result, allow_nan=False)

    def test_d01_threshold_is_inclusive_and_low_value_splits_runs(self):
        first, second = detect(readings(5, 5.1, 5, 4.99, 5))["windows"]
        self.assertTrue(first["persistent"])
        self.assertEqual(first["span_seconds"], 20)
        self.assertEqual(second["event_ids"], ["S4"])
        self.assertFalse(second["persistent"])
        self.assertIsNone(second["confirmed_at"])

    def test_d02_persistence_boundary_and_tied_peaks(self):
        for count in (2, 3, 4):
            with self.subTest(count=count):
                (window,) = detect(readings(*([5.0] * count)))["windows"]
                self.assertEqual(window["sample_count"], count)
                self.assertEqual(window["persistent"], count >= 3)
                self.assertEqual(window["peak_event_id"], "S0")

    def test_d03_q04_duplicate_does_not_bridge_gap(self):
        batch = load_batch(EXAMPLES / "quality-demo")
        windows = detect(batch)["windows"]
        self.assertEqual([w["event_ids"] for w in windows], [["E001", "E002"], ["E004"]])
        self.assertEqual([w["span_seconds"] for w in windows], [10, 0])
        self.assertFalse(any(w["persistent"] for w in windows))

    def test_d04_interleaved_motors_keep_separate_final_runs(self):
        batch = readings(5, 5, 5)
        events = []
        for e in batch.events:
            events.append(replace(e, position=len(events)))
            events.append(replace(e, motor_id="M02", position=len(events),
                                  vibration_rms_mm_s=2 if e.position == 0 else 6))
        batch = replace(batch, motors=("M01", "M02"), events=tuple(events))
        (a,) = detect(batch)["windows"]
        (b,) = detect(batch, "M02")["windows"]
        self.assertTrue(a["persistent"])
        self.assertFalse(b["persistent"])
        self.assertEqual(b["event_ids"], ["S1", "S2"])

    def test_unresolved_slot_breaks_run(self):
        batch = readings(5, 5, 5)
        conflict = replace(batch.events[1], position=3, vibration_rms_mm_s=6)
        windows = detect(replace(batch, events=batch.events + (conflict,)))["windows"]
        self.assertEqual([w["event_ids"] for w in windows], [["S0"], ["S2"]])

    def test_late_sample_restores_run_in_measurement_time(self):
        batch = readings(5, 6, 5)
        a, b, c = batch.events
        late = replace(b, position=2, received_at=batch.start + timedelta(seconds=31))
        (window,) = detect(replace(batch, events=(a, replace(c, position=1), late)))["windows"]
        self.assertEqual(window["event_ids"], ["S0", "S1", "S2"])
        self.assertTrue(window["persistent"])
        self.assertEqual(window["confirmed_at"], c.event_time.isoformat())

    def test_no_elevations_missing_evidence_and_unknown_motor(self):
        batch = readings(2, 3, 4)
        self.assertEqual(detect(batch)["windows"], [])
        self.assertEqual(detect(replace(batch, events=()))["code"], "NO_USABLE_SAMPLES")
        self.assertEqual(detect(batch, "M99")["code"], "UNKNOWN_MOTOR")

    def test_policy_mismatch_rejected(self):
        detector = AnomalyDetector(example_batch())
        for threshold, count in [(4.9, 3), (5, 2), (True, 3), (5, 3.0), (float("nan"), 3)]:
            with self.subTest(threshold=threshold, count=count):
                result = detector.detect_anomalies("M01", threshold, count)
                self.assertEqual(result["code"], "POLICY_MISMATCH")
                self.assertNotIn("windows", result)

    def test_settings_match_published_policy(self):
        policy = json.loads((EXAMPLES / "monitoring-policy.json").read_text(encoding="utf-8"))
        result = AnomalyDetector(example_batch()).detect_anomalies(
            "M01", policy["threshold"], policy["min_samples"])
        self.assertEqual(result["status"], "success")
        for field in ("policy_id", "threshold", "min_samples", "unit"):
            self.assertEqual(result[field], policy[field])
