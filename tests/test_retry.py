"""Offline recovery tests. Inject failures at the Gemini model boundary."""

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, call, patch

import httpx
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.models.google_llm import Gemini
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.genai.errors import ClientError, ServerError

from examples.report_walkthrough import transition_draft
from sensor_agent.agent import build_agent, DEMO, MODEL
from sensor_agent.batch import load_batch
from sensor_agent.retry import gemini_model, RetryStopped


def failure(code=503, delay=None):
    headers = {"Retry-After": str(delay)} if delay is not None else {}
    cls = ServerError if code >= 500 else ClientError
    return cls(code, {"message": "SECRET_SENTINEL"}, httpx.Response(code, headers=headers))


def tool(name, **args):
    part = types.Part.from_function_call(name=name, args=args)
    return LlmResponse(content=types.Content(role="model", parts=[part]))


class RetryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.sleep = self.enterContext(patch("sensor_agent.retry.sleep", new_callable=AsyncMock))
        self.enterContext(patch("sensor_agent.retry.random", return_value=0.25))
        self.model = gemini_model(MODEL)
        self.requests = []

    def script(self, *steps):
        pending = iter(steps)

        async def send(model, request, stream=False):
            self.requests.append([item.role for item in request.contents])
            step = next(pending)
            if isinstance(step, Exception):
                raise step
            yield step

        self.enterContext(patch.object(Gemini, "generate_content_async", send))

    async def generate(self):
        return [r async for r in self.model.generate_content_async(LlmRequest(model=MODEL))]

    async def run_session(self, steps):
        self.script(*steps)
        directory = Path(self.enterContext(TemporaryDirectory()))
        agent = build_agent(load_batch(DEMO), directory, metadata={"profile": "full"})
        self.assertEqual(agent.model.retry_options.attempts, 1)
        sessions = InMemorySessionService()
        await sessions.create_session(app_name="sensor_agent", user_id="test", session_id="run")
        runner = Runner(app_name="sensor_agent", agent=agent, session_service=sessions)
        self.addAsyncCleanup(runner.close)
        message = types.Content(role="user", parts=[types.Part(text="Exercise the fixture")])
        events = [event async for event in runner.run_async(
            user_id="test", session_id="run", new_message=message,
            run_config=RunConfig(streaming_mode=StreamingMode.SSE))]
        path, = directory.glob("*.json")
        body = path.read_text(encoding="utf-8")
        self.assertNotIn("SECRET_SENTINEL", body + repr(events))
        return json.loads(body), list(directory.glob("*.md")), events[-1].content.parts[0].text

    async def test_recovers_mid_investigation_without_replaying_tools(self):
        trace, reports, text = await self.run_session([
            tool("check_data_quality", motor_id="M01"),
            failure(delay=5), failure(502),
            tool("detect_anomalies", motor_id="M01", threshold=5.0, min_samples=3),
            tool("get_operating_context", motor_id="M01", start_time="2026-01-01T00:00:10Z",
                 end_time="2026-01-01T00:00:50Z"),
            tool("save_investigation_report", report=json.dumps(transition_draft()))])
        self.assertEqual(self.sleep.await_args_list, [call(5), call(4.25)])
        self.assertEqual(len(self.requests), 6)
        self.assertEqual(self.requests[1:4], [self.requests[1]] * 3)
        self.assertEqual(trace["model_rounds"], 4)
        self.assertEqual(trace["model_retries"], {"2": [
            {"http_status": 503, "wait_seconds": 5}, {"http_status": 502, "wait_seconds": 4.25}]})
        self.assertGreaterEqual(trace["elapsed_seconds"], 0)
        self.assertEqual([c["tool"] for e in trace["events"] for c in e["calls"]],
                         ["check_data_quality", "detect_anomalies",
                          "get_operating_context", "save_investigation_report"])
        report, = reports
        self.assertEqual(trace["report"], report.name)
        self.assertIn(report.name, text)

    async def test_exhaustion_preserves_history_without_report(self):
        trace, reports, text = await self.run_session([failure() for _ in range(5)])
        self.assertEqual(len(self.requests), 5)
        self.assertEqual(self.sleep.await_args_list, [call(n + 0.25) for n in (2, 4, 8, 16)])
        self.assertIn("HTTP 503", text)
        self.assertIn("retry limit", text)
        self.assertEqual(len(trace["model_retries"]["1"]), 4)
        self.assertIsNone(trace["report"])
        self.assertFalse(reports)

    async def test_client_errors_do_not_retry(self):
        for code in (400, 401, 403, 404, 429):
            with self.subTest(code=code):
                self.script(failure(code))
                with self.assertRaises(ClientError):
                    await self.generate()
        self.sleep.assert_not_awaited()

    async def test_server_failures_recover_with_jitter(self):
        self.script(failure(500), failure(502), failure(503), failure(504), LlmResponse())
        reply, = await self.generate()
        self.assertEqual(len(reply.custom_metadata["sensor_retries"]), 4)
        self.assertEqual(self.sleep.await_args_list, [call(n + 0.25) for n in (2, 4, 8, 16)])

    async def test_server_delay_cannot_overrun_budget(self):
        self.script(failure(delay=40), failure(delay=30))
        with self.assertRaisesRegex(RetryStopped, "wait budget"):
            await self.generate()
        self.sleep.assert_awaited_once_with(40)

    async def test_retry_after_http_date(self):
        self.script(failure(delay="Tue, 22 Dec 2026 10:00:12 GMT"), LlmResponse())
        with patch("sensor_agent.retry.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
            await self.generate()
        self.sleep.assert_awaited_once_with(12)

    async def test_recovery_stops_when_error_changes_to_quota(self):
        trace, reports, text = await self.run_session([failure(), failure(429)])
        self.assertIn("HTTP 429", text)
        self.assertEqual(len(trace["model_retries"]["1"]), 1)
        self.assertFalse(reports)
        self.sleep.assert_awaited_once_with(2.25)

    async def test_partial_output_prevents_replay(self):
        async def partial(model, request, stream=False):
            yield LlmResponse(partial=True)
            raise failure()

        with patch.object(Gemini, "generate_content_async", partial):
            with self.assertRaises(ServerError):
                await self.generate()
        self.sleep.assert_not_awaited()

    async def test_cancellation_interrupts_sleep(self):
        self.script(failure())
        self.sleep.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.generate()
        self.assertEqual(len(self.requests), 1)
