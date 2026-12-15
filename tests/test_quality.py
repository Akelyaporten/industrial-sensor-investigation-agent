"""Per-motor checks for the public P0 exercise."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from sensor_agent.batch import Event, RejectedEvent, load_batch
from sensor_agent.quality import QualityChecker

DEMO = Path(__file__).resolve().parents[1] / "examples" / "quality-demo"


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.batch = load_batch(DEMO)

    def test_q04_duplicate_masks_a_gap(self):
        checker = QualityChecker(self.batch)
        result = checker.check_data_quality("M01")
        self.assertEqual(result["received_count"], 4)
        self.assertEqual(result["expected_count"], 4)
        self.assertEqual(result["unique_count"], 3)
        self.assertEqual(result["duplicates"][0]["event_id"], "E002")
        self.assertEqual(result["missing_slots"], ["2026-01-01T10:00:20Z"])
        self.assertEqual([e.position for e in checker.samples("M01")], [0, 1, 3])
        self.assertEqual(len(self.batch.events), 4)
        json.dumps(result, allow_nan=False)

    def checker(self, *rows):
        # Rows contain motor, ID, event second, receipt second and RMS value.
        def at(second):
            return self.batch.start + timedelta(seconds=second)

        events = tuple(Event(eid, motor, at(when), at(receipt), value, pos)
                       for pos, (motor, eid, when, receipt, value) in enumerate(rows))
        return QualityChecker(replace(self.batch, events=events, motors=("M01", "M02")))

    def test_q01_complete_grid_per_motor(self):
        checker = self.checker(
            ("M01", "A", 0, 1, 2), ("M02", "A", 0, 2, 3),
            ("M01", "B", 10, 11, 2), ("M01", "C", 20, 21, 2),
            ("M01", "D", 30, 31, 2),
        )
        report = checker.check_data_quality("M01")
        self.assertEqual(report["usable_count"], 4)
        self.assertEqual(report["received_count"], 4)
        self.assertFalse(report["missing_slots"])
        self.assertFalse(report["identity_conflicts"])
        self.assertEqual(checker.samples("M02")[0].vibration_rms_mm_s, 3)
        self.assertEqual(checker.check_data_quality("M02")["usable_count"], 1)

    def test_q02_earliest_receipt_wins_even_if_listed_second(self):
        checker = self.checker(("M01", "A", 0, 12, 5), ("M01", "A", 0, 2, 5))
        self.assertEqual([e.position for e in checker.samples("M01")], [1])
        report = checker.check_data_quality("M01")
        self.assertEqual(report["duplicates"][0]["positions"], [0, 1])
        self.assertEqual(report["delayed"][0]["position"], 0)

    def test_q03_same_id_with_conflicting_values(self):
        checker = self.checker(("M01", "A", 0, 1, 5), ("M01", "A", 0, 2, 4))
        report = checker.check_data_quality("M01")
        self.assertEqual(report["identity_conflicts"][0]["event_id"], "A")
        self.assertEqual(len(report["unresolved_slots"]), 1)
        self.assertEqual(len(report["missing_slots"]), 3)
        self.assertFalse(report["duplicates"])
        self.assertFalse(checker.samples("M01"))

    def test_conflict_across_slots_cannot_hide_a_competing_id(self):
        checker = self.checker(("M01", "A", 0, 1, 5), ("M01", "A", 10, 11, 5),
                               ("M01", "B", 10, 12, 5))
        report = checker.check_data_quality("M01")
        self.assertEqual([u["event_ids"] for u in report["unresolved_slots"]],
                         [["A"], ["A", "B"]])
        self.assertEqual(report["usable_count"], 0)

    def test_two_ids_at_one_time_are_ambiguous_even_if_values_match(self):
        checker = self.checker(("M01", "A", 10, 11, 5), ("M01", "B", 10, 12, 5))
        report = checker.check_data_quality("M01")
        self.assertFalse(report["identity_conflicts"])
        self.assertEqual(report["unresolved_slots"][0]["event_ids"], ["A", "B"])
        self.assertEqual(report["usable_count"], 0)

    def test_q05_late_sample_restores_event_order(self):
        checker = self.checker(("M01", "A", 0, 1, 5), ("M01", "C", 20, 21, 5),
                               ("M01", "B", 10, 31, 5))
        report = checker.check_data_quality("M01")
        self.assertEqual(report["delayed"][0]["delay_seconds"], 21)
        self.assertEqual(report["out_of_order"][0]["event_id"], "B")
        self.assertEqual([e.event_id for e in checker.samples("M01")], ["A", "B", "C"])
        self.assertEqual(report["missing_slots"], ["2026-01-01T10:00:30Z"])

    def test_compare_to_greatest_prior_time_per_motor(self):
        checker = self.checker(("M01", "D", 30, 31, 1), ("M02", "A", 0, 32, 1),
                               ("M01", "A", 0, 33, 1), ("M01", "B", 10, 34, 1))
        issues = checker.check_data_quality("M01")["out_of_order"]
        self.assertEqual([i["event_id"] for i in issues], ["A", "B"])
        self.assertEqual([i["prior_latest"]["event_id"] for i in issues], ["D", "D"])
        self.assertFalse(checker.check_data_quality("M02")["out_of_order"])

    def test_delay_limit_is_strict_and_independent_of_order(self):
        checker = self.checker(("M01", "A", 0, 10, 1), ("M01", "B", 10, 21, 1))
        report = checker.check_data_quality("M01")
        self.assertEqual([e["event_id"] for e in report["delayed"]], ["B"])
        self.assertFalse(report["out_of_order"])

    def test_rejected_receipt_does_not_fill_a_slot(self):
        issue = RejectedEvent(0, "A", "M01", "Invalid vibration_rms_mm_s")
        checker = QualityChecker(replace(self.batch, rejected=(issue,), events=()))
        report = checker.check_data_quality("M01")
        self.assertEqual(report["received_count"], 1)
        self.assertEqual(report["rejected"][0]["position"], 0)
        self.assertEqual(report["unique_count"], 0)
        self.assertEqual(len(report["missing_slots"]), 4)

    def test_unknown_motor_and_known_empty_motor(self):
        checker = self.checker()
        self.assertEqual(checker.check_data_quality("M99")["code"], "UNKNOWN_MOTOR")
        with self.assertRaisesRegex(ValueError, "Unknown motor"):
            checker.samples("M99")
        report = checker.check_data_quality("M02")
        self.assertEqual(report["received_count"], 0)
        self.assertEqual(len(report["missing_slots"]), 4)
