"""Validate a structured P0 report against one batch before publishing Markdown."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

from .anomalies import AnomalyDetector, P0_MIN_SAMPLES, P0_THRESHOLD
from .batch import Batch
from .context import OperatingContext
from .quality import QualityChecker

FOLLOW_UP = {
    "Short observation": "Check adjacent readings for gaps or later recurrence.",
    "Verify context": "Reconcile the flagged sample times with the operating log.",
    "Startup observation": "Compare the sequence with other recorded starts.",
    "Engineering review": "Review the readings with an engineer against comparable running cycles.",
    "Review transition": "Compare the startup and running portions with other transitions.",
}


def _disposition(window: dict, context: dict) -> str:
    if not window["persistent"]:
        return "Short observation"
    if not context["complete"]:
        return "Verify context"
    modes = {row["mode"] for row in context["samples"]}
    if modes == {"STARTUP"}:
        return "Startup observation"
    if modes == {"RUNNING"}:
        return "Engineering review"
    return "Review transition"


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _check_finding(proposal, window, context, location):
    rows = context["samples"]
    logs = {match["log_id"] for row in rows for match in row["matches"]}
    unresolved = [row["event_id"] for row in rows if row["coverage"] != "covered"]
    fields = {"event_ids", "log_ids", "unresolved_event_ids", "disposition"}
    if not isinstance(proposal, dict) or set(proposal) != fields:
        raise ValueError(f"{location} requires exactly {', '.join(sorted(fields))}")
    if proposal["event_ids"] != window["event_ids"]:
        raise ValueError(f"{location}.event_ids must match the ordered detector window")
    ids = proposal["log_ids"]
    if (not isinstance(ids, list) or not all(isinstance(x, str) for x in ids)
            or len(ids) != len(logs) or set(ids) != logs):
        raise ValueError(f"{location}.log_ids must cite each matching interval ID once")
    if proposal["unresolved_event_ids"] != unresolved:
        raise ValueError(f"{location}.unresolved_event_ids must identify all coverage gaps in order")
    if proposal["disposition"] != _disposition(window, context):
        raise ValueError(f"{location}.disposition conflicts with P0 evidence")


def _code(value) -> str:
    """Keep source identifiers and diagnostic payloads inert in Markdown."""
    text = json.dumps(value, ensure_ascii=True) if not isinstance(value, str) else value
    return "`" + text.replace("`", "\\u0060").replace("\n", "\\n").replace("\r", "\\r") + "`"


def _render(batch: Batch, draft: dict, run_id: str) -> str:
    if not isinstance(draft, dict) or set(draft) != set(batch.motors):
        raise ValueError("Include each batch motor exactly once and no other keys")

    quality = QualityChecker(batch)
    detector = AnomalyDetector(batch)
    lookup = OperatingContext(batch)
    checks, sequences, modes, decisions, evidence, actions = [], [], [], [], [], []
    limits = ["The observations cannot establish a mechanical cause or conditions between samples."]
    if batch.log_error:
        limits.append(f"Operating log unavailable. {_code(batch.log_error)}")
    for row in batch.rejected:
        if row.motor_id not in batch.motors:
            checks.append(f"Unassigned input row {row.position} · {_code(row.reason)}")

    persistent = 0
    for motor in batch.motors:
        name = _code(motor)
        q = quality.check_data_quality(motor)
        checks.append(f"{name} · {q['received_count']} receipts, {q['usable_count']} usable "
                      f"of {q['expected_count']} expected slots.")
        for key in ("rejected", "duplicates", "identity_conflicts", "delayed",
                    "out_of_order", "missing_slots", "unresolved_slots"):
            if q[key]:
                checks.append(f"{name} · {key.replace('_', ' ')} · {_code(q[key])}")

        result = detector.detect_anomalies(motor, P0_THRESHOLD, P0_MIN_SAMPLES)
        if result["status"] != "success":
            raise ValueError(f"{motor} cannot be evaluated ({result['code']})")
        windows = result["windows"]
        proposals = draft[motor]
        if not isinstance(proposals, list) or len(proposals) != len(windows):
            raise ValueError(f"{motor} requires one finding per detected window including short runs")
        if not windows:
            sequences.append(f"{name} · No elevated observations among usable samples.")
        values = {e.event_id: e.vibration_rms_mm_s for e in quality.samples(motor)}
        for index, (window, proposal) in enumerate(zip(windows, proposals, strict=True)):
            context = lookup.get_operating_context(motor, window["start_time"], window["last_sample_time"])
            if context["status"] != "success":
                raise ValueError(f"{motor} context lookup failed ({context['code']})")
            _check_finding(proposal, window, context, f"{motor}[{index}]")
            label = f"{name} · Sequence {index + 1}"
            persistent += int(window["persistent"])
            if window["sample_count"] == 1:
                span = f"{window['start_time']} (single reading)"
            else:
                span = (f"{window['start_time']} to {window['last_sample_time']} "
                        f"({window['sample_count']} readings over {window['span_seconds']:g} s)")
            sequences.append(f"{label} · {span}. Peak {window['peak']} mm/s RMS at "
                             f"{window['peak_time']} ({_code(window['peak_event_id'])}).")
            if window["persistent"]:
                sequences[-1] += (f" P0 confirmed at {window['confirmed_at']} in measurement time "
                                  f"({_code(window['event_ids'][P0_MIN_SAMPLES - 1])}).")
            for row in context["samples"]:
                event = row["event_id"]
                evidence.append(f"{label} · {_code(event)} at {row['event_time']} · {values[event]} mm/s RMS")
                matches = ", ".join(f"{_code(m['log_id'])} {_code(m['mode'])}" for m in row["matches"])
                modes.append(f"{label} · {_code(event)} · {row['coverage']} · {matches or 'No matching log'}")
                if row["coverage"] != "covered":
                    limits.append(f"{label} · {_code(event)} at {row['event_time']} · {row['coverage']}")
            decision = proposal["disposition"]
            decisions.append(f"{label} · **{decision}**")
            actions.append(f"{label} · {FOLLOW_UP[decision]}")

    summary = [f"Motors reviewed · {len(batch.motors)}",
               f"Persistent sequences · {persistent}",
               f"Short observations · {len(decisions) - persistent}",
               "P0 requires three consecutive readings ≥5.0 mm/s RMS at ten-second intervals."]
    if decisions:
        summary.append("Sequence numbers identify groups of elevated readings in time order. "
                       "Numbering starts at 1 for each motor and includes short observations. "
                       "The number does not indicate severity.")
    sections = [
        ("Executive summary", summary), ("Data quality", checks),
        ("Elevated sequences", sequences), ("Operating context", modes or ["No elevated sequence to match."]),
        ("Incident classification", decisions or ["No candidate on usable samples."]),
        ("Supporting evidence", evidence or ["See the per-motor coverage counts above."]),
        ("Limitations", limits), ("Recommended follow-up", actions or ["Review data coverage before closing."]),
    ]
    lines = ["# Synthetic vibration investigation", "", f"Run `{run_id}` · P0 · UTC"]
    for title, items in sections:
        lines.extend(["", f"## {title}", ""])
        lines.extend(f"- {item}" for item in items)
    return "\n".join(lines) + "\n"


class ReportWriter:
    """One operator-selected directory and one immutable output per run."""

    def __init__(self, batch: Batch, directory: Path, *, run_id: UUID | None = None):
        self._batch = batch
        self._directory = directory.resolve()
        self._run_id = (run_id or uuid4()).hex
        self._saved = False

    def save_investigation_report(self, report: str) -> dict:
        """Validate all P0 findings and save a private Markdown report once.

        Args:
            report: JSON object keyed by every motor ID. Supply a list in detector
                order per motor, including short observations. Each item requires
                event_ids, log_ids, unresolved_event_ids and disposition.
        """
        if self._saved:
            return {"status": "error", "code": "DESTINATION_EXISTS"}
        try:
            if not isinstance(report, str):
                raise ValueError("Expected a JSON string")
            draft = json.loads(report, object_pairs_hook=_unique_keys)
            body = _render(self._batch, draft, self._run_id)
        except (ValueError, RecursionError) as exc:
            return {"status": "error", "code": "INVALID_REPORT", "detail": str(exc)}

        path = self._directory / f"investigation-{self._run_id}.md"
        temp = None
        result = {"status": "error", "code": "SAVE_FAILED"}
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self._directory,
                                    delete=False) as stream:
                temp = Path(stream.name)
                stream.write(body)
            # Publish the completed file only if this run's destination is unused.
            path.hardlink_to(temp)
            self._saved = True
            result = {"status": "success", "run_id": self._run_id, "path": path.name}
        except FileExistsError:
            result = {"status": "error", "code": "DESTINATION_EXISTS"}
        except OSError as exc:
            result["detail"] = type(exc).__name__
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    result["warning"] = "Temporary file cleanup failed"
        return result
