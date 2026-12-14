"""Run from the repository root with python -m unittest discover -s tests -v."""

import unittest
from unittest.mock import patch

from sensor_agent import telemetry


class MotorLookupTests(unittest.TestCase):
    def test_known_motor(self):
        result = telemetry.get_motor_samples("M01")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["unit"], "mm/s RMS")
        rows = result["samples"]
        self.assertEqual([r["event_id"] for r in rows], ["DEMO-101", "DEMO-102", "DEMO-103"])
        self.assertEqual([r["vibration_rms_mm_s"] for r in rows], [2.14, 5.37, 2.26])

    def test_unknown_motor_and_path_are_rejected(self):
        for motor in ("M99", "../private"):
            with self.subTest(motor=motor):
                result = telemetry.get_motor_samples(motor)
                self.assertEqual(result["code"], "UNKNOWN_MOTOR")
                self.assertNotIn("samples", result)

    @patch.object(telemetry, "DEMO_FILE")
    def test_missing_source(self, source):
        source.read_text.side_effect = FileNotFoundError
        self.assertEqual(telemetry.get_motor_samples("M01")["code"], "SOURCE_UNAVAILABLE")

    @patch.object(telemetry, "DEMO_FILE")
    def test_bad_json_or_structure(self, source):
        for raw in ('{', '[]', '{"motors":["M01"],"events":[null]}'):
            with self.subTest(raw=raw):
                source.read_text.return_value = raw
                self.assertEqual(telemetry.get_motor_samples("M01")["code"], "INVALID_SOURCE")

    @patch.object(telemetry, "DEMO_FILE")
    def test_other_motor_does_not_fill_empty_result(self, source):
        source.read_text.return_value = '{"motors":["M01","M02"],"events":[{"motor_id":"M02"}]}'
        self.assertEqual(telemetry.get_motor_samples("M01")["code"], "NO_SAMPLES")
