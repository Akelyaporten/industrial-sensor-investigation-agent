"""Offline publication checks using only synthetic development examples."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples.context_walkthrough import transition_batch
from examples.report_walkthrough import transition_draft
from sensor_agent.batch import load_batch
from sensor_agent.reports import ReportWriter


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "reports"
        self.batch = transition_batch()
        self.writer = ReportWriter(self.batch, self.directory)
        self.draft = transition_draft()
        self.finding = self.draft["M01"][0]

    def save(self, writer=None):
        return (writer or self.writer).save_investigation_report(json.dumps(self.draft))

    def read(self, result):
        self.assertEqual(result["status"], "success", result)
        return (self.directory / result["path"]).read_text(encoding="utf-8")

    def test_invented_event_rejected_before_io_then_corrected(self):
        self.finding["event_ids"][2] = "S999"
        result = self.save()
        self.assertEqual(result["code"], "INVALID_REPORT")
        self.assertIn("event_ids", result["detail"])
        self.assertFalse(self.directory.exists())
        self.finding["event_ids"][2] = "S3"
        text = self.read(self.save())
        self.assertIn("P0 confirmed at 2026-01-01T00:00:30+00:00 in measurement time (`S3`)", text)
        self.assertEqual(text.count("\n## "), 8)
        for expected in ("6.2 mm/s RMS", "Review transition", "S3", "L1", "L2", "40 s"):
            self.assertIn(expected, text)

    def test_log_citations_must_be_complete_and_unique(self):
        for ids in (["L1"], ["L1", "L99"], ["L1", "L2", "L2"], [None]):
            self.finding["log_ids"] = ids
            self.assertIn("log_ids", self.save()["detail"])
        self.assertFalse(self.directory.exists())

    def test_unsupported_claims_and_paths_rejected(self):
        for field in ("diagnosis", "destination", "peak", "summary"):
            self.finding[field] = "Bearing failure"
            self.assertEqual(self.save()["code"], "INVALID_REPORT")
            del self.finding[field]
        for claim in ("Bearing failure", "Engineering review", "Startup observation"):
            self.finding["disposition"] = claim
            self.assertIn("disposition", self.save()["detail"])
        self.assertFalse(self.directory.exists())

    def test_malformed_and_incomplete_drafts(self):
        for raw in ('{', '[]', '{}', '{"M01":[],"M01":[]}', '{"M01":[{}]}',
                    '{"M01":[]}', '{"M01":[],"M02":[]}'):
            with self.subTest(raw=raw):
                result = self.writer.save_investigation_report(raw)
                self.assertEqual(result["code"], "INVALID_REPORT")
        self.assertFalse(self.directory.exists())

    def test_unreported_motor_blocks_save(self):
        batch = replace(self.batch, motors=("M01", "M02"))
        self.assertIn("motor", self.save(ReportWriter(batch, self.directory))["detail"])
        self.assertFalse(self.directory.exists())

    def test_missing_mode_at_30_seconds(self):
        a, b = self.batch.intervals
        batch = replace(self.batch, intervals=(
            replace(a, end_exclusive=a.end_exclusive - timedelta(seconds=5)),
            replace(b, start=b.start + timedelta(seconds=5))))
        writer = ReportWriter(batch, self.directory)
        self.assertIn("unresolved_event_ids", self.save(writer)["detail"])
        self.finding["unresolved_event_ids"] = ["S3"]
        self.assertIn("disposition", self.save(writer)["detail"])
        self.finding["disposition"] = "Verify context"
        text = self.read(self.save(writer))
        self.assertIn("S3` at 2026-01-01T00:00:30+00:00 · missing", text)
        self.assertIn("Verify context", text)

    def test_unknown_mode_keeps_log_id(self):
        a, b = self.batch.intervals
        batch = replace(self.batch, intervals=(a, replace(b, mode="COASTING")))
        self.finding.update(disposition="Verify context", unresolved_event_ids=["S3", "S4", "S5"])
        text = self.read(self.save(ReportWriter(batch, self.directory)))
        self.assertIn("unknown_mode", text)
        self.assertIn("COASTING", text)

    def test_only_one_known_mode(self):
        for mode, decision in (("STARTUP", "Startup observation"), ("RUNNING", "Engineering review")):
            interval = replace(self.batch.intervals[0], mode=mode, end_exclusive=self.batch.end_exclusive)
            batch = replace(self.batch, intervals=(interval,))
            self.finding.update(disposition=decision, log_ids=["L1"])
            self.assertIn(decision, self.read(self.save(ReportWriter(batch, self.directory))))

    def test_short_runs_and_gap_are_visible(self):
        batch = load_batch(Path(__file__).resolve().parents[1] / "examples" / "quality-demo")
        self.draft = {"M01": [dict(event_ids=ids, log_ids=[], unresolved_event_ids=ids,
                                   disposition="Short observation")
                              for ids in (["E001", "E002"], ["E004"])]}
        text = self.read(self.save(ReportWriter(batch, self.directory)))
        self.assertIn("missing slots", text)
        self.assertIn("10:00:20Z", text)
        self.assertIn("Short observations · 2", text)
        self.assertNotIn("P0 confirmed", text)
        self.assertIn("`M01` · Sequence 2 · 2026-01-01T10:00:30+00:00 (single reading)", text)
        self.assertNotIn("1 readings", text)

    def test_sequence_numbers_restart_and_link_sections_for_each_motor(self):
        events = tuple(replace(e, motor_id="M02", event_id=f"B{i}", position=i + 7,
                               vibration_rms_mm_s=5.5 if i in (0, 3) else 2.0)
                       for i, e in enumerate(self.batch.events))
        batch = replace(self.batch, motors=("M01", "M02"), events=self.batch.events + events)
        self.draft["M02"] = [
            dict(event_ids=[eid], log_ids=[], unresolved_event_ids=[eid],
                 disposition="Short observation") for eid in ("B0", "B3")]
        text = self.read(self.save(ReportWriter(batch, self.directory)))
        self.assertIn("Numbering starts at 1 for each motor and includes short observations", text)
        self.assertIn("does not indicate severity", text)
        for section in ("Elevated sequences", "Operating context", "Incident classification",
                        "Supporting evidence", "Recommended follow-up"):
            body = text.split(f"## {section}\n", 1)[1].split("\n## ", 1)[0]
            for label in ("`M01` · Sequence 1", "`M02` · Sequence 1", "`M02` · Sequence 2"):
                self.assertIn(label, body)
        self.assertIn("`M02` · Sequence 2 · `B3`", text)
        self.assertNotIn("`M02` · Sequence 3", text)

    def test_no_elevations_and_no_usable_readings_are_distinct(self):
        self.draft = {"M01": []}
        empty = replace(self.batch, events=())
        self.assertIn("NO_USABLE_SAMPLES", self.save(ReportWriter(empty, self.directory))["detail"])
        low = replace(self.batch, events=tuple(replace(e, vibration_rms_mm_s=2) for e in self.batch.events))
        self.assertIn("No elevated observations", self.read(self.save(ReportWriter(low, self.directory))))

    def test_repeat_and_new_run_preserve_original(self):
        first = self.save()
        original = self.read(first)
        self.assertEqual(self.save()["code"], "DESTINATION_EXISTS")
        second = self.save(ReportWriter(self.batch, self.directory))
        self.assertNotEqual(first["path"], second["path"])
        self.assertEqual(original, self.read(first))
        self.assertEqual(len(list(self.directory.iterdir())), 2)

    def test_existing_destination_is_unchanged(self):
        self.directory.mkdir()
        path = self.directory / f"investigation-{self.writer._run_id}.md"
        path.write_text("original", encoding="utf-8")
        self.assertEqual(self.save()["code"], "DESTINATION_EXISTS")
        self.assertEqual(path.read_text(encoding="utf-8"), "original")
        self.assertEqual(list(self.directory.iterdir()), [path])

    def test_failed_publish_leaves_no_report_and_can_retry(self):
        with patch.object(Path, "hardlink_to", side_effect=PermissionError):
            self.assertEqual(self.save()["code"], "SAVE_FAILED")
        self.assertFalse(list(self.directory.iterdir()))
        self.read(self.save())
