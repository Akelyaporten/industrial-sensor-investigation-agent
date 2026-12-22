"""Use the ADK Runner with scripted model responses. No API key or network."""

import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.genai.errors import ClientError, ServerError
from pydantic import PrivateAttr

from examples.context_walkthrough import transition_batch
from examples.report_walkthrough import transition_draft
from sensor_agent.agent import build_agent, DEMO, MAX_CALLS, MAX_ROUNDS, root_agent
from sensor_agent.batch import load_batch
from sensor_agent.quality import QualityChecker

QUALITY = ("check_data_quality", {"motor_id": "M01"})
DETECT = ("detect_anomalies", {"motor_id": "M01", "threshold": 5.0, "min_samples": 3})
CONTEXT = ("get_operating_context", {"motor_id": "M01", "start_time": "2026-01-01T00:00:10Z",
                                     "end_time": "2026-01-01T00:00:50Z"})
SAVE = ("save_investigation_report", {"report": json.dumps(transition_draft())})


class ScriptedModel(BaseLlm):
    model: str = "offline"
    _steps: list = PrivateAttr(default_factory=list)
    _requests: list = PrivateAttr(default_factory=list)

    async def generate_content_async(self, llm_request, stream=False):
        self._requests.append(llm_request)
        step = self._steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, LlmResponse):
            yield step
            return
        if isinstance(step, str):
            parts = [types.Part(text=step)]
        else:
            calls = step if isinstance(step, list) else [step]
            parts = [types.Part.from_function_call(name=name, args=args) for name, args in calls]
        yield LlmResponse(content=types.Content(role="model", parts=parts),
                          usage_metadata=types.GenerateContentResponseUsageMetadata(
                              prompt_token_count=0, candidates_token_count=0, total_token_count=0))


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.model = ScriptedModel()
        self.sessions = InMemorySessionService()
        self.bind(load_batch(DEMO))

    def bind(self, batch, **options):
        self.agent = build_agent(batch, self.directory, model=self.model, **options)
        self.runner = Runner(app_name="sensor_agent", agent=self.agent, session_service=self.sessions)
        self.addAsyncCleanup(self.runner.close)

    async def exercise(self, steps, session_id="run-a", *, new=True):
        self.model._steps = list(steps)
        if new:
            await self.sessions.create_session(app_name="sensor_agent", user_id="test", session_id=session_id)
        message = types.Content(role="user", parts=[types.Part(text="Exercise the test fixture.")])
        events = [event async for event in self.runner.run_async(
            user_id="test", session_id=session_id, new_message=message)]
        responses = [r.response for event in events for r in event.get_function_responses()]
        text = "".join(p.text or "" for p in (events[-1].content.parts or []))
        self.assertFalse(self.model._steps)
        return responses, text

    async def test_full_trace_groups_and_receipt(self):
        self.bind(load_batch(DEMO), metadata={"profile": "full", "policy": "P0"})
        responses, text = await self.exercise([[QUALITY, DETECT], CONTEXT, SAVE])
        receipt = responses[-1]
        self.assertIn(receipt["path"], text)
        path = (self.directory / receipt["path"]).with_suffix(".json")
        original = path.read_text(encoding="utf-8")
        trace = json.loads(original)
        self.assertEqual(trace["run_id"], receipt["run_id"])
        self.assertEqual(trace["report"], receipt["path"])
        self.assertEqual(trace["model_rounds"], 3)
        self.assertNotIn("Exercise the test fixture", original)
        self.assertEqual(len(trace["events"]), 6)
        self.assertEqual([x["tool"] for x in trace["events"][0]["calls"]], [QUALITY[0], DETECT[0]])
        self.assertEqual(trace["events"][2]["calls"][0]["args"], CONTEXT[1])
        self.assertEqual(trace["events"][-1]["responses"][0]["result"], receipt)
        _, repeat = await self.exercise([], new=False)
        self.assertIn("new session", repeat)
        self.assertEqual(path.read_text(encoding="utf-8"), original)

    async def test_full_trace_preserves_failure_without_raw_error(self):
        self.bind(load_batch(DEMO), metadata={"profile": "full"})
        _, text = await self.exercise([QUALITY, TimeoutError("SENSITIVE")])
        self.assertIn("TIMEOUT", text)
        path, = self.directory.glob("*.json")
        body = path.read_text(encoding="utf-8")
        trace = json.loads(body)
        self.assertIsNone(trace["report"])
        self.assertEqual(trace["model_rounds"], 2)
        self.assertEqual(len(trace["events"]), 2)
        self.assertNotIn("SENSITIVE", body)
        self.assertFalse(list(self.directory.glob("*.md")))

    async def test_full_trace_collision_warns_and_preserves_original(self):
        self.bind(load_batch(DEMO), metadata={"profile": "full"})
        from sensor_agent.full import run_id
        session = await self.sessions.create_session(app_name="sensor_agent", user_id="test",
                                                     session_id="run-a")
        path = self.directory / f"investigation-{run_id(session).hex}.json"
        path.write_text("original", encoding="utf-8")
        _, text = await self.exercise([SAVE], new=False)
        self.assertIn("Trace export failed", text)
        self.assertEqual(path.read_text(encoding="utf-8"), "original")
        self.assertTrue(path.with_suffix(".md").is_file())

    async def test_sequential_full_run_can_use_thirteen_rounds(self):
        self.bind(load_batch(DEMO), metadata={"profile": "full"})
        responses, text = await self.exercise([QUALITY] * 10 + [DETECT, CONTEXT, SAVE])
        self.assertIn(responses[-1]["path"], text)
        self.assertEqual(len(responses), 13)

    async def test_real_entry_point_and_declared_parameters(self):
        self.assertEqual(load_batch(DEMO), transition_batch())
        self.assertEqual([f.__name__ for f in root_agent.tools],
                         [QUALITY[0], DETECT[0], CONTEXT[0], SAVE[0]])
        await self.exercise([QUALITY, DETECT, CONTEXT, SAVE])
        request = self.model._requests[0]
        declarations = [d for tool in request.config.tools for d in tool.function_declarations]
        self.assertEqual({d.name: set(d.parameters_json_schema["properties"]) for d in declarations},
                         {name: set(args) for name, args in (QUALITY, DETECT, CONTEXT, SAVE)})

    async def test_rejection_recovery_and_independent_sessions(self):
        invalid = transition_draft()
        invalid["M01"][0]["event_ids"][1] = "S999"
        bad_save = (SAVE[0], {"report": json.dumps(invalid)})
        responses, text = await self.exercise([DETECT, QUALITY, CONTEXT, bad_save, DETECT, SAVE])
        self.assertEqual(responses[0]["windows"][0]["sample_count"], 5)
        self.assertEqual(responses[1]["usable_count"], 7)
        self.assertEqual(responses[2]["samples"][2]["mode"], "RUNNING")
        self.assertEqual(responses[3]["code"], "INVALID_REPORT")
        first = self.directory / responses[-1]["path"]
        self.assertIn(first.name, text)
        original = first.read_bytes()
        self.assertIn(b"Review transition", original)
        self.assertNotIn(b"S999", original)
        self.assertEqual(len(list(self.directory.iterdir())), 1)
        _, repeat = await self.exercise([], new=False)
        self.assertIn(first.name, repeat)
        responses, text = await self.exercise([QUALITY, DETECT, CONTEXT, SAVE], "run-b")
        second = self.directory / responses[-1]["path"]
        self.assertNotEqual(first, second)
        self.assertIn(second.name, text)
        self.assertTrue(second.is_file())
        self.assertEqual(first.read_bytes(), original)

    async def test_missing_field_failed_lookup_and_false_completion(self):
        missing = ("detect_anomalies", {"motor_id": "M01"})
        unknown = ("check_data_quality", {"motor_id": "M99"})
        changed = ("detect_anomalies", dict(DETECT[1], min_samples=2))
        invalid = (SAVE[0], {"report": "{}"})
        responses, text = await self.exercise([missing, unknown, changed, invalid, "Saved report.md"])
        self.assertIn("error", responses[0])
        self.assertEqual(responses[1]["code"], "UNKNOWN_MOTOR")
        self.assertEqual(responses[2]["code"], "POLICY_MISMATCH")
        self.assertEqual(responses[3]["code"], "INVALID_REPORT")
        self.assertIn("No validated report saved", text)
        self.assertNotIn("Saved report.md", text)
        self.assertFalse(list(self.directory.iterdir()))

    async def test_model_request_limit(self):
        responses, text = await self.exercise([QUALITY] * MAX_ROUNDS)
        self.assertEqual(len(responses), MAX_ROUNDS)
        self.assertIn("budget", text)
        self.assertFalse(list(self.directory.iterdir()))

    async def test_oversized_parallel_call_group_is_rejected_before_execution(self):
        responses, text = await self.exercise([[QUALITY] * MAX_CALLS + [SAVE]])
        self.assertEqual(responses, [])
        self.assertIn("budget", text)
        self.assertFalse(list(self.directory.iterdir()))

    async def test_model_failure_is_explicit(self):
        _, text = await self.exercise([TimeoutError("private diagnostic detail")])
        self.assertIn("Model request failed", text)
        self.assertIn("TIMEOUT", text)
        self.assertNotIn("private diagnostic detail", text)
        self.assertFalse(list(self.directory.iterdir()))

    async def test_provider_demand_and_safe_retry_hint(self):
        error = ServerError(503, {"error": {"status": "UNAVAILABLE",
            "message": "This model is currently experiencing high demand. SECRET_SENTINEL"}},
            httpx.Response(503, headers={"Retry-After": "25", "X-Secret": "SECRET_SENTINEL"}))
        responses, text = await self.exercise([error])
        self.assertEqual(responses, [])
        self.assertIn("HTTP 503 UNAVAILABLE", text)
        self.assertIn("high demand", text)
        self.assertIn("25 seconds", text)
        self.assertNotIn("SECRET_SENTINEL", text)
        self.assertNotIn("budget", text)
        self.assertFalse(list(self.directory.iterdir()))
        # A previous invocation's exception must not suppress normal validation.
        _, text = await self.exercise(["Saved report.md"], new=False)
        self.assertIn("No validated report saved", text)
        self.assertNotIn("503", text)

    async def test_rate_limit_after_lookup_is_distinct_from_session_limit(self):
        error = ClientError(429, {"error": {"status": "RESOURCE_EXHAUSTED",
            "message": "SECRET_SENTINEL"}}, httpx.Response(429, headers={"Retry-After": "SECRET_SENTINEL"}))
        responses, text = await self.exercise([QUALITY, error])
        self.assertEqual(len(responses), 1)
        self.assertIn("HTTP 429 RESOURCE_EXHAUSTED", text)
        self.assertIn("quota", text)
        self.assertNotIn("SECRET_SENTINEL", text)
        self.assertNotIn("budget", text)
        self.assertFalse(list(self.directory.iterdir()))

    async def test_response_codes_and_unknown_errors(self):
        for i, (failure, expected) in enumerate([
            (LlmResponse(error_code="MALFORMED_FUNCTION_CALL", error_message="SECRET_SENTINEL"),
             "MALFORMED_FUNCTION_CALL"),
            (LlmResponse(error_code="UNAVAILABLE", error_message="SECRET_SENTINEL"), "UNAVAILABLE"),
            (LlmResponse(error_code="SECRET_SENTINEL"), "No recognized model status"),
            (ClientError(403, {"status": "PERMISSION_DENIED"}), "HTTP 403 PERMISSION_DENIED"),
            (ServerError(503, {"status": "SECRET_SENTINEL", "message": "SECRET_SENTINEL"}), "HTTP 503"),
            (httpx.ReadTimeout("SECRET_SENTINEL"), "TIMEOUT"),
            (httpx.ConnectError("SECRET_SENTINEL"), "TRANSPORT_ERROR"),
            (ImportError("SECRET_SENTINEL"), "IMPORT_ERROR"),
            (ValueError("No API key was provided. SECRET_SENTINEL"), "MISSING_API_KEY"),
            (LlmResponse(error_code="429"), "HTTP 429"),
            (LlmResponse(error_code="quota_exceeded"), "QUOTA_EXCEEDED"),
            (ValueError("SECRET_SENTINEL 503 UNAVAILABLE"), "No recognized model status"),
        ]):
            with self.subTest(case=i):
                responses, text = await self.exercise([failure], f"error-{i}")
                self.assertEqual(responses, [])
                self.assertIn(expected, text)
                self.assertIn("No validated report saved", text)
                self.assertNotIn("SECRET_SENTINEL", text)
                self.assertNotIn("high demand", text)
                self.assertFalse(list(self.directory.iterdir()))

    async def test_tool_exception_and_failed_save(self):
        with patch.object(QualityChecker, "_analyze", side_effect=RuntimeError("private")):
            responses, text = await self.exercise([QUALITY, "Finished"])
        self.assertEqual(responses[0]["code"], "TOOL_FAILED")
        self.assertNotIn("private", str(responses))
        self.assertIn("incomplete", text)
        with patch.object(Path, "hardlink_to", side_effect=PermissionError):
            responses, text = await self.exercise([SAVE, "Saved anyway"], "write-failure")
        self.assertEqual(responses[0]["code"], "SAVE_FAILED")
        self.assertIn("incomplete", text)
        self.assertFalse(list(self.directory.iterdir()))

    async def test_same_peak_with_different_operating_modes(self):
        batch = transition_batch()
        for mode, decision in (("STARTUP", "Startup observation"), ("RUNNING", "Engineering review")):
            interval = replace(batch.intervals[0], mode=mode, end_exclusive=batch.end_exclusive)
            self.bind(replace(batch, intervals=(interval,)))
            draft = transition_draft()
            draft["M01"][0].update(log_ids=["L1"], disposition=decision)
            responses, _ = await self.exercise(
                [QUALITY, DETECT, CONTEXT, (SAVE[0], {"report": json.dumps(draft)})], mode)
            self.assertEqual(responses[1]["windows"][0]["peak"], 6.2)
            text = (self.directory / responses[-1]["path"]).read_text(encoding="utf-8")
            self.assertIn(decision, text)
            self.assertIn("L1", text)

    async def test_missing_log_preserves_evidence_and_requires_verification(self):
        self.bind(replace(transition_batch(), intervals=(), log_error="Operating log unavailable"))
        draft = transition_draft()
        finding = draft["M01"][0]
        finding.update(log_ids=[], unresolved_event_ids=finding["event_ids"], disposition="Verify context")
        corrected = (SAVE[0], {"report": json.dumps(draft)})
        responses, _ = await self.exercise([QUALITY, DETECT, CONTEXT, SAVE, corrected])
        self.assertFalse(responses[2]["complete"])
        self.assertEqual(responses[3]["code"], "INVALID_REPORT")
        text = (self.directory / responses[-1]["path"]).read_text(encoding="utf-8")
        self.assertIn("Verify context", text)
        self.assertIn("log_unavailable", text)

    async def test_schedule_parallel_lookups_then_save_at_exact_call_budget(self):
        responses, text = await self.exercise([[QUALITY, DETECT, CONTEXT] * 5, SAVE])
        self.assertEqual(len(responses), MAX_CALLS)
        self.assertIn(responses[-1]["path"], text)
        self.assertEqual(len(list(self.directory.iterdir())), 1)
