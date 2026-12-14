"""Read-only ADK tool for the small M3 teaching example."""

import json
from pathlib import Path

DEMO_FILE = Path(__file__).resolve().parents[1] / "examples" / "tool-demo.json"


def get_motor_samples(motor_id: str) -> dict:
    """Look up recorded vibration samples for one motor in the synthetic demo.

    Args:
        motor_id: Exact motor identifier supplied by the user.

    Returns:
        A status and the matching readings in mm/s RMS, or an explicit error.
        Never substitute another motor or estimate missing values.
    """
    try:
        batch = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
    except OSError:
        return {"status": "error", "code": "SOURCE_UNAVAILABLE"}
    except (UnicodeError, json.JSONDecodeError):
        return {"status": "error", "code": "INVALID_SOURCE"}

    if not isinstance(batch, dict) or not isinstance(batch.get("motors"), list):
        return {"status": "error", "code": "INVALID_SOURCE"}
    if motor_id not in batch["motors"]:
        return {"status": "error", "code": "UNKNOWN_MOTOR", "motor_id": motor_id}

    events = batch.get("events")
    if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
        return {"status": "error", "code": "INVALID_SOURCE"}
    readings = [e for e in events if e.get("motor_id") == motor_id]
    if not readings:
        return {"status": "error", "code": "NO_SAMPLES", "motor_id": motor_id}

    return {
        "status": "success",
        "motor_id": motor_id,
        "unit": "mm/s RMS",
        "samples": readings,
    }
