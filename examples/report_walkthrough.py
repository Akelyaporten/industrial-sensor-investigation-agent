"""Run python -i -m examples.report_walkthrough from the repository root."""

import json
from pathlib import Path

from examples.context_walkthrough import transition_batch
from sensor_agent.reports import ReportWriter


def transition_draft() -> dict:
    return {"M01": [{
        "event_ids": ["S1", "S2", "S3", "S4", "S5"],
        "log_ids": ["L1", "L2"],
        "unresolved_event_ids": [],
        "disposition": "Review transition",
    }]}


if __name__ == "__main__":
    directory = Path(__file__).resolve().parents[1] / "runs" / "practice"
    writer = ReportWriter(transition_batch(), directory)
    invalid = transition_draft()
    invalid["M01"][0]["event_ids"][2] = "S999"
    rejected = writer.save_investigation_report(json.dumps(invalid))
    print("Invented event", rejected)
    draft = transition_draft()
    saved = writer.save_investigation_report(json.dumps(draft))
    print("Checked finding", saved)
    if saved["status"] == "success":
        path = directory / saved["path"]
        print("Open", path)
        print("Repeat save", writer.save_investigation_report(json.dumps(draft)))
