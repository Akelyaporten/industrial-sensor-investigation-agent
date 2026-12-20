"""Offline context lookup for detector windows under P0."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta

from examples.context_walkthrough import transition_batch
from sensor_agent.anomalies import AnomalyDetector
from sensor_agent.context import OperatingContext


def lookup(batch, start=10, end=50):
    def at(second):
        return (batch.start + timedelta(seconds=second)).isoformat()

    return OperatingContext(batch).get_operating_context("M01", at(start), at(end))


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.batch = transition_batch()
        self.startup, self.running = self.batch.intervals

    def test_c01_change_at_sample_and_last_sample_included(self):
        (window,) = AnomalyDetector(self.batch).detect_anomalies("M01", 5.0, 3)["windows"]
        result = OperatingContext(self.batch).get_operating_context(
            "M01", window["start_time"], window["last_sample_time"])
        rows = result["samples"]
        self.assertTrue(result["complete"])
        self.assertEqual([r["event_id"] for r in rows], window["event_ids"])
        self.assertEqual([r["mode"] for r in rows], ["STARTUP"] * 2 + ["RUNNING"] * 3)
        self.assertEqual([m["log_id"] for m in rows[2]["matches"]], ["L2"])
        self.assertEqual(rows[2]["event_time"], window["confirmed_at"])
        json.dumps(result, allow_nan=False)

    def test_one_sample_at_boundary_with_z_suffix(self):
        stamp = "2026-01-01T00:00:30Z"
        result = OperatingContext(self.batch).get_operating_context("M01", stamp, stamp)
        (row,) = result["samples"]
        self.assertEqual(row["mode"], "RUNNING")

    def test_receipt_after_transition_uses_measurement_time(self):
        events = list(self.batch.events)
        events[2] = replace(events[2], received_at=self.batch.start + timedelta(seconds=41))
        events[2:5] = [events[3], events[4], events[2]]
        events = tuple(replace(e, position=i) for i, e in enumerate(events))
        result = lookup(replace(self.batch, events=events), 20, 20)
        self.assertEqual(result["samples"][0]["mode"], "STARTUP")

    def test_uncovered_sample_does_not_inherit_neighboring_mode(self):
        later = replace(self.running, start=self.running.start + timedelta(seconds=1))
        result = lookup(replace(self.batch, intervals=(self.startup, later)))
        self.assertFalse(result["complete"])
        self.assertEqual([r["event_id"] for r in result["samples"]
                          if r["coverage"] == "missing"], ["S3"])
        self.assertIsNone(result["samples"][2]["mode"])

    def test_overlap_preserves_both_logs_even_when_modes_agree(self):
        for mode in ("RUNNING", "STARTUP"):
            with self.subTest(mode=mode):
                extra = replace(self.running, log_id="L3", mode=mode)
                result = lookup(replace(self.batch, intervals=(self.running, extra)), 30, 30)
                self.assertFalse(result["complete"])
                (row,) = result["samples"]
                self.assertEqual(row["coverage"], "overlap")
                self.assertIsNone(row["mode"])
                self.assertEqual([m["log_id"] for m in row["matches"]], ["L2", "L3"])

    def test_unknown_mode_keeps_original_evidence(self):
        unfamiliar = replace(self.running, mode="COASTING")
        result = lookup(replace(self.batch, intervals=(unfamiliar,)), 30, 30)
        (row,) = result["samples"]
        self.assertEqual(row["coverage"], "unknown_mode")
        self.assertIsNone(row["mode"])
        self.assertEqual(row["matches"][0]["mode"], "COASTING")

    def test_other_motor_does_not_fill_missing_coverage(self):
        other = replace(self.running, motor_id="M02")
        batch = replace(self.batch, motors=("M01", "M02"), intervals=(other,))
        result = lookup(batch, 30, 30)
        self.assertEqual(result["samples"][0]["coverage"], "missing")
        self.assertFalse(result["samples"][0]["matches"])

    def test_missing_source_retains_every_sample(self):
        batch = replace(self.batch, intervals=(), log_error="operating_log.json unavailable")
        result = lookup(batch)
        self.assertFalse(result["complete"])
        self.assertEqual(result["log_error"], batch.log_error)
        self.assertEqual([r["coverage"] for r in result["samples"]], ["log_unavailable"] * 5)

    def test_gap_in_measurements_cannot_be_filled_by_log(self):
        batch = replace(self.batch, events=self.batch.events[:3] + self.batch.events[4:])
        result = lookup(batch)
        self.assertEqual(result["code"], "INCOMPLETE_SEQUENCE")
        self.assertEqual(result["unusable_slots"], ["2026-01-01T00:00:30+00:00"])

    def test_bad_arguments_return_explicit_errors(self):
        reader = OperatingContext(self.batch)
        self.assertEqual(reader.get_operating_context("M99", "", "")["code"], "UNKNOWN_MOTOR")
        for value in (None, "invalid", "2026-01-01T00:00:00"):
            result = reader.get_operating_context("M01", value, self.batch.start.isoformat())
            self.assertEqual(result["code"], "INVALID_TIME")
        for start, end in [(30, 20), (-10, 0), (0, 70)]:
            self.assertEqual(lookup(self.batch, start, end)["code"], "INVALID_WINDOW")
        self.assertEqual(lookup(self.batch, 10, 29)["code"], "OFF_GRID")
