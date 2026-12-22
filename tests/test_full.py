"""Full mode setup uses generated input copies, never the private review kit."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sensor_agent.agent import DEMO, MODEL, ROOT, configured_agent
from sensor_agent.batch import InputError
from sensor_agent.full import prepare_full


class FullSetupTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        source = self.root / "agent_inputs"
        source.mkdir()
        self.policy = self.root / "examples" / "monitoring-policy.json"
        self.policy.parent.mkdir()
        self.policy.write_bytes((ROOT / "examples" / self.policy.name).read_bytes())
        self.measurements = source / "measurements.json"
        self.log = source / "operating_log.json"
        self.data = json.loads((DEMO / self.measurements.name).read_bytes())
        self.data["motors"].append("M02")
        self.measurements.write_text(json.dumps(self.data), encoding="utf-8")
        self.log.write_bytes((DEMO / self.log.name).read_bytes())

    def test_metadata_uses_exact_input_bytes_and_no_other_files(self):
        seen = []
        read = Path.read_bytes

        def observe(path):
            seen.append(path)
            return read(path)

        with patch.object(Path, "read_bytes", observe):
            batch, output, meta = prepare_full(self.root, MODEL)
        self.assertEqual(seen, [self.measurements, self.log, self.policy])
        self.assertEqual(batch.motors, ("M01", "M02"))
        self.assertEqual(output, self.root / "runs" / "full")
        self.assertFalse(output.exists())
        self.assertEqual(meta["sha256"], {p.name: sha256(p.read_bytes()).hexdigest() for p in seen})
        self.assertEqual(meta["model"], MODEL)

    def test_profile_selection_and_no_fallback(self):
        with patch("sensor_agent.agent.ROOT", self.root):
            self.assertEqual(len(configured_agent("full").tools), 4)
            self.log.unlink()
            with self.assertRaisesRegex(InputError, "operating_log"):
                configured_agent("full")
            with self.assertRaisesRegex(ValueError, "SENSOR_PROFILE"):
                configured_agent("typo")

    def test_unmarked_data_and_practice_only_batch_are_refused(self):
        for changed in ({"synthetic": False}, {"synthetic": 1}, {"motors": ["M01"]}):
            self.measurements.write_text(json.dumps({**self.data, **changed}), encoding="utf-8")
            with self.subTest(changed=changed), self.assertRaises(InputError):
                prepare_full(self.root, MODEL)

    def test_changed_policy_refused(self):
        policy = json.loads(self.policy.read_bytes())
        policy["threshold"] = 4
        self.policy.write_text(json.dumps(policy), encoding="utf-8")
        with self.assertRaisesRegex(InputError, "P0"):
            prepare_full(self.root, MODEL)

    def test_incomplete_coverage_allowed_but_broken_log_refused(self):
        self.log.write_text('{"synthetic": true, "intervals": []}', encoding="utf-8")
        batch, _, _ = prepare_full(self.root, MODEL)
        self.assertFalse(batch.intervals)
        self.log.write_text('{"synthetic": true, "intervals": [null]}', encoding="utf-8")
        with self.assertRaisesRegex(InputError, "intervals"):
            prepare_full(self.root, MODEL)
