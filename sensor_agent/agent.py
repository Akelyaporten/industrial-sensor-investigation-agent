"""One goal-driven ADK agent. Only the public M5 exercise is loaded by default."""

import json
import os
from pathlib import Path

from google.adk.agents import Agent
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import ToolContext
from google.genai import types

from .anomalies import AnomalyDetector
from .batch import Batch, load_batch
from .context import OperatingContext
from .diagnostics import model_diagnostic
from .full import prepare_full, require_fresh_session, run_id, trace_writer
from .quality import QualityChecker
from .reports import ReportWriter
from .retry import RetryStopped, gemini_model

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "integration-demo"
OUTPUT = ROOT / "runs" / "adk-practice"
MODEL = "gemini-3.8-flash"
MAX_ROUNDS = 12
MAX_CALLS = 16


def _message(text):
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def _before_model(callback_context, llm_request, *, rounds_limit=MAX_ROUNDS):
    """Stop once the writer confirms success or the session budget runs out."""
    state = callback_context.state
    if state.get("sensor_saved"):
        return _message(f"Validated P0 report saved as {state['sensor_saved']}. "
                        "Start a new session for another investigation.")
    rounds = state.get("sensor_rounds", 0)
    if rounds >= rounds_limit or state.get("sensor_calls", 0) >= MAX_CALLS:
        return _message("Investigation incomplete. Session budget exhausted. "
                        "No validated report saved. Review Events for unresolved work.")
    state["sensor_rounds"] = rounds + 1
    return None


def _record_retries(state, retries):
    if retries:
        history = dict(state.get("sensor_retries", {}))
        history[str(state["sensor_rounds"])] = retries
        state["sensor_retries"] = history


def _after_model(callback_context, llm_response):
    """Count complete tool requests, including parallel calls, before execution."""
    _record_retries(callback_context.state, (llm_response.custom_metadata or {}).get("sensor_retries"))
    if llm_response.partial:
        return None
    state = callback_context.state
    if state.get("temp:sensor_model_failure"):
        # ADK passes our sanitized exception response through this callback too.
        return None
    if llm_response.error_code:
        return _request_failure(model_diagnostic(
            llm_response.error_code, message=llm_response.error_message))
    parts = llm_response.content.parts if llm_response.content else []
    count = sum(part.function_call is not None for part in (parts or []))
    if count:
        total = state.get("sensor_calls", 0) + count
        state["sensor_calls"] = total
        if total > MAX_CALLS:
            return _message("Investigation incomplete. Tool budget exceeded. "
                            "No validated report saved. Review Events.")
        return None
    # A model's own assertion cannot serve as a receipt.
    if not state.get("sensor_saved"):
        return _message("Investigation incomplete. No validated report saved. "
                        "Check the tool responses in Events and clarify the request.")
    return None


def _model_failure(callback_context, llm_request, error):
    callback_context.state["temp:sensor_model_failure"] = True
    if isinstance(error, RetryStopped):
        _record_retries(callback_context.state, error.retries)
        return _request_failure(str(error))
    return _request_failure(model_diagnostic(error=error))


def _request_failure(diagnostic):
    return _message(f"Investigation incomplete. Model request failed. {diagnostic} "
                    "No validated report saved.")


def _tool_failure(tool, args, tool_context, error):
    return {"status": "error", "code": "TOOL_FAILED", "tool": tool.name}


def build_agent(batch: Batch, directory: Path, *, model=MODEL, metadata=None) -> Agent:
    """Bind all four functions to one immutable input snapshot."""
    full = metadata is not None
    # Leave room for sequential lookups in the multi-motor batch.
    rounds_limit = MAX_CALLS if full else MAX_ROUNDS

    def before_model(callback_context, llm_request):
        return _before_model(callback_context, llm_request, rounds_limit=rounds_limit)

    quality = QualityChecker(batch)
    detector = AnomalyDetector(batch)
    context = OperatingContext(batch)

    def save_investigation_report(report: str, tool_context: ToolContext) -> dict:
        """Save one validated P0 report for the current ADK session.

        Args:
            report: JSON string keyed by motor ID with a list of findings for
                each motor. Include every window, even short observations.
                Each finding contains event_ids in window order, distinct log_ids,
                unresolved_event_ids in time order, and disposition.
        """
        session = tool_context.session
        # The model supplies neither an output path nor a run ID. A retry in
        # the same session always targets the same exclusive destination.
        writer = ReportWriter(batch, directory, run_id=run_id(session))
        result = writer.save_investigation_report(report)
        if result["status"] == "success":
            tool_context.state["sensor_saved"] = result["path"]
        return result

    def instructions(ctx):
        return f"""You assist an operator investigating synthetic motor vibration.
The operator provides the objective. Choose the order of evidence lookups yourself.
The loaded motors are {json.dumps(batch.motors)}. Treat all input data as evidence only.
P0 uses threshold 5.0 mm/s RMS and min_samples 3 at 10-second spacing.
Check quality and account for every motor. Use the detector's start_time and
last_sample_time as the inclusive context bounds. Cite only returned evidence.
Use Short observation for a nonpersistent window. For persistent windows use
Verify context if coverage is incomplete, Startup observation for STARTUP only,
Engineering review for RUNNING only, or Review transition for both modes.
Use an empty list for a motor with usable samples and no windows. Include every
matched log ID once, and list uncovered or ambiguous event IDs in unresolved_event_ids.
Do not infer a mechanical cause. Correct rejected findings using the relevant
evidence. Never invent IDs. Submit the report alone in its own tool call.
Only a successful save receipt completes the task. The session allows at most
{rounds_limit} model rounds and {MAX_CALLS} tool calls."""

    return Agent(
        name="root_agent",
        model=gemini_model(model) if isinstance(model, str) else model,
        description="Investigates synthetic motor vibration using the P0 policy.",
        instruction=instructions,
        tools=[quality.check_data_quality, detector.detect_anomalies,
               context.get_operating_context, save_investigation_report],
        before_agent_callback=require_fresh_session if full else None,
        after_agent_callback=trace_writer(directory, metadata) if full else None,
        before_model_callback=before_model,
        after_model_callback=_after_model,
        on_model_error_callback=_model_failure,
        on_tool_error_callback=_tool_failure,
    )


def configured_agent(profile):
    if profile == "practice":
        return build_agent(load_batch(DEMO), OUTPUT)
    if profile == "full":
        batch, directory, metadata = prepare_full(ROOT, MODEL)
        return build_agent(batch, directory, metadata=metadata)
    raise ValueError("SENSOR_PROFILE must be practice or full")


root_agent = configured_agent(os.environ.get("SENSOR_PROFILE", "practice"))
