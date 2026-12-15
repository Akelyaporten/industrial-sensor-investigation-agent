"""Check the real ADK entry point without contacting a model."""

import unittest

from sensor_agent.agent import root_agent
from sensor_agent.telemetry import get_motor_samples


class AgentRegistrationTests(unittest.TestCase):
    def test_lookup_registered(self):
        self.assertIn(get_motor_samples, root_agent.tools)
