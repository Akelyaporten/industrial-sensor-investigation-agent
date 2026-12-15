"""Small, independent P0 examples. No model or evaluation files required."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sensor_agent.batch import InputError, load_batch


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.source = self.directory / "measurements.json"
        self.log = self.directory / "operating_log.json"
        start = "2026-01-01T00:00:00Z"
        end = "2026-01-01T00:00:30Z"
        self.event = dict(event_id="A", motor_id="X", event_time=start,
                          received_at="2026-01-01T00:00:01Z", vibration_rms_mm_s=2.1)
        self.data = dict(start=start, end_exclusive=end, interval_seconds=10,
                         motors=["X", "Y"], events=[self.event])
        self.interval = dict(log_id="L", motor_id="X", mode="RUNNING",
                             start=start, end_exclusive=end)
        self.write_log([self.interval])

    def write_log(self, intervals):
        self.log.write_text(json.dumps({"intervals": intervals}), encoding="utf-8")

    def read(self, **changes):
        self.source.write_text(json.dumps({**self.data, **changes}), encoding="utf-8")
        return load_batch(self.directory)

    def test_receipt_order_repeats_and_late_sample_survive_loading(self):
        second = dict(self.event, event_id="B", event_time="2026-01-01T00:00:20Z",
                      received_at="2026-01-01T00:00:21Z")
        late = dict(self.event, received_at="2026-01-01T00:00:31Z")
        batch = self.read(events=[self.event, second, late])
        self.assertEqual([(e.event_id, e.position) for e in batch.events],
                         [("A", 0), ("B", 1), ("A", 2)])
        self.assertGreater(batch.events[-1].received_at, batch.end_exclusive)
        self.assertFalse(batch.rejected)
        self.assertEqual(batch.intervals[0].log_id, "L")
        self.assertIsNone(batch.log_error)

    def test_bad_rows_do_not_erase_valid_evidence(self):
        batch = self.read(events=[None, dict(self.event, motor_id="Z"), self.event])
        self.assertEqual([e.position for e in batch.events], [2])
        self.assertEqual([r.position for r in batch.rejected], [0, 1])
        issue = batch.rejected[1]
        self.assertEqual((issue.event_id, issue.motor_id), ("A", "Z"))
        self.assertIn("Unknown", issue.reason)

    def test_invalid_times_and_values_are_quarantined(self):
        changes = [
            {"event_time": self.data["end_exclusive"]},
            {"event_time": "2026-01-01T00:00:01Z"},
            {"event_time": "2026-01-01T00:00:10.0000001Z"},
            {"received_at": "2026-01-01T00:00:02"},
            {"event_time": "2026-02-31T00:00:00Z"},
            {"event_id": " "},
        ]
        for value in (True, None, "5", -1, float("nan"), float("inf")):
            changes.append({"vibration_rms_mm_s": value})
        for change in changes:
            with self.subTest(change=change):
                batch = self.read(events=[dict(self.event, **change)])
                self.assertFalse(batch.events)
                self.assertEqual(len(batch.rejected), 1)
                self.assertIn(next(iter(change)), batch.rejected[0].reason)

    def test_invalid_header_stops_loading(self):
        for change in (dict(motors=["X", "X"]), dict(motors=[]), dict(events={}),
                       dict(interval_seconds=5), dict(start=self.data["end_exclusive"]),
                       dict(end_exclusive="2026-01-01T00:00:31Z")):
            with self.subTest(change=change), self.assertRaises(InputError):
                self.read(**change)

    def test_unavailable_or_malformed_measurements_stop_loading(self):
        with self.assertRaisesRegex(InputError, "measurements.json"):
            load_batch(self.directory)
        self.source.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(InputError, "measurements.json"):
            load_batch(self.directory)

    def test_unavailable_log_preserves_measurements(self):
        self.log.unlink()
        batch = self.read()
        self.assertEqual(len(batch.events), 1)
        self.assertIn("operating_log.json", batch.log_error)
        self.assertFalse(batch.intervals)

    def test_invalid_interval_withholds_partial_context(self):
        for change in (dict(motor_id="Z"), dict(mode=None), dict(log_id=""),
                       dict(end_exclusive=self.interval["start"])):
            with self.subTest(change=change):
                self.write_log([self.interval, dict(self.interval, **change)])
                batch = self.read()
                self.assertEqual(len(batch.events), 1)
                self.assertIn("intervals[1]", batch.log_error)
                self.assertFalse(batch.intervals)

    def test_empty_or_overlapping_context_remains_visible(self):
        self.write_log([])
        batch = self.read()
        self.assertIsNone(batch.log_error)
        self.assertFalse(batch.intervals)
        self.write_log([self.interval, dict(self.interval, log_id="L2", mode="UNKNOWN")])
        self.assertEqual([i.log_id for i in self.read().intervals], ["L", "L2"])
