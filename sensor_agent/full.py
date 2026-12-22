"""Private M6 setup and operator evidence. None of these functions are ADK tools."""

import json
import platform
import subprocess
from time import monotonic
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from google.genai import types

from .batch import InputError, parse_batch

# Fingerprint of the reviewed P0 document, insensitive to indentation and key order.
# An edited JSON file alone cannot change the implemented rules.
P0_DIGEST = "0d47e3172578c9c66907b87dcc88d37e999d58b72ba8ff4f8a0ad9c621cd9b8e"


def run_id(session):
    identity = json.dumps([session.app_name, session.user_id, session.id])
    return uuid5(NAMESPACE_URL, identity)


def _revision(root):
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True,
            stderr=subprocess.DEVNULL, timeout=5).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def prepare_full(root: Path, model: str):
    """Use only the two approved local filenames and the reviewed policy."""
    root = root.resolve()
    sources = {}
    for name in ("measurements.json", "operating_log.json", "monitoring-policy.json"):
        folder = "examples" if name == "monitoring-policy.json" else "agent_inputs"
        path = root / folder / name
        if path.resolve() != path:
            raise InputError(f"Redirected input refused for {name}")
        try:
            raw = path.read_bytes()
            data = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError) as exc:
            raise InputError(f"Full investigation requires valid {folder}/{name}") from exc
        if folder == "examples":
            digest = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
            if digest != P0_DIGEST:
                raise InputError("Policy differs from reviewed P0")
        elif not isinstance(data, dict) or data.get("synthetic") is not True:
            raise InputError(f"{name} must be explicitly marked synthetic")
        sources[name] = raw

    batch = parse_batch(sources["measurements.json"], sources["operating_log.json"])
    if len(batch.motors) < 2:
        raise InputError("Full investigation requires multiple motors")
    if batch.log_error:
        raise InputError(batch.log_error)
    directory = root / "runs" / "full"
    if directory.resolve() != directory:
        raise InputError("Redirected output directory refused")
    metadata = {
        "profile": "full", "policy": "P0", "model": model,
        "revision": _revision(root), "python": platform.python_version(),
        "google-adk": version("google-adk"), "google-genai": version("google-genai"),
        "sha256": {name: sha256(raw).hexdigest() for name, raw in sources.items()},
        "motors": list(batch.motors), "receipts": len(batch.events) + len(batch.rejected),
    }
    return batch, directory, metadata


def _tool_events(session):
    """Preserve ADK event groups. A group is not an execution timing claim."""
    groups = []
    for event in session.events:
        if event.partial:
            continue
        calls = [{"id": c.id, "tool": c.name, "args": c.args} for c in event.get_function_calls()]
        results = [{"id": r.id, "tool": r.name, "result": r.response}
                   for r in event.get_function_responses()]
        if calls or results:
            groups.append({"event": len(groups) + 1, "calls": calls, "responses": results})
    return groups


def _notice(text):
    return types.Content(role="model", parts=[types.Part(text=text)])


def require_fresh_session(callback_context):
    """One full request per session keeps earlier prompts and batches out."""
    if any(e.invocation_id != callback_context.invocation_id
           for e in callback_context.session.events):
        return _notice("Start a new session for a full investigation.")
    callback_context.state["temp:full_started"] = monotonic()


def trace_writer(directory: Path, metadata: dict):
    """Write observable calls and results privately, even for an incomplete attempt."""
    def record(callback_context):
        started = callback_context.state.get("temp:full_started")
        if started is None:
            return None
        session = callback_context.session
        key = run_id(session).hex
        report = callback_context.state.get("sensor_saved")
        trace = {
            **metadata, "run_id": key, "report": report,
            "model_rounds": callback_context.state.get("sensor_rounds", 0),
            "model_retries": callback_context.state.get("sensor_retries", {}),
            "elapsed_seconds": round(monotonic() - started, 3),
            "events": _tool_events(session),
        }
        try:
            body = json.dumps(trace, indent=2, allow_nan=False)
            directory.mkdir(parents=True, exist_ok=True)
            with (directory / f"investigation-{key}.json").open("x", encoding="utf-8") as stream:
                stream.write(body + "\n")
        except (OSError, ValueError, TypeError):
            return _notice("Trace export failed. Preserve ADK Events privately. "
                           "Check the separate report receipt before repeating the run.")
        return None
    return record
