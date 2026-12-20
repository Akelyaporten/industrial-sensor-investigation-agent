# Industrial Sensor Investigation Agent

**Which vibration events deserve an engineer’s attention, and which ones need better data first?**

This project aims to answer that question for a recorded batch of motor telemetry. A late reading can restore a sequence that looked broken. A repeated message can make an isolated spike look persistent. A missing operating log can leave several explanations open.

**Status · M4 verified offline.** The [offline loader](sensor_agent/batch.py) validates both synthetic sources and preserves receipt order. The [live demo](docs/testing.md#tool-call-check) still uses the fixed M3 example. The [quality checker](sensor_agent/quality.py), [sequence detector](sensor_agent/anomalies.py) and [operating context lookup](sensor_agent/context.py) run offline. The [report writer](sensor_agent/reports.py) checks structured findings and saves Markdown. ADK integration of the four investigation tools comes next.

**Public portfolio · [Proprietary, all rights reserved](LICENSE.md)**

**Start here → [Project roadmap and current checkpoint](PROJECT_ROADMAP.md)**

| If you want to… | Read |
|---|---|
| Resume work, check scope or decide what comes next | [Project roadmap](PROJECT_ROADMAP.md) |
| Review the simulation rules | [Monitoring policy](docs/monitoring-policy.md) and [P0 settings](examples/monitoring-policy.json) |
| Understand which decisions belong to Python, Gemini and the reviewer | [System architecture and tool contracts](docs/architecture.md) |
| Verify results and compare two investigations | [Test plan and evidence record](docs/testing.md) |
| Continue work with a coding assistant | [Repository instructions](AGENTS.md) |

## Local development check

The package includes the ADK entry point and the demo data. For a fresh Windows checkout, run these commands from the repository root in PowerShell. Skip environment creation if you already have a working virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
git check-ignore -v sensor_agent/.env
```

The tests import the actual agent and call the Python lookup locally. They do not require an API key. For the live demo, set `GOOGLE_API_KEY` in the ignored `sensor_agent/.env` file using a local editor. Keep the key and ADK session data private.

```powershell
.\.venv\Scripts\adk.exe web --port 8000
```

Open [the local UI](http://localhost:8000), select `sensor_agent` and start a fresh session.

## M3 · Verify the read-only tool

The [agent](sensor_agent/agent.py) registers `get_motor_samples` in its tools list. The [lookup](sensor_agent/telemetry.py) accepts a motor ID and reads a fixed [three-row demo](examples/tool-demo.json). Its input cannot select a different file.

Ask for the event IDs and readings for M01, then request M99 in a separate session. In **Events**, compare the function name, motor ID, result and final message against [the test record](docs/testing.md#tool-call-check). An unknown motor must produce an explicit error without any readings.

## M4 · Check the input loader offline

Run the [batch tests](tests/test_batch.py) from the repository root with the virtual environment active.

```powershell
python -m unittest discover -s tests -p test_batch.py -v
```

These tests create two temporary JSON files. No API key or private dataset is required. The [input contract](docs/architecture.md#input-contract) explains which errors stop loading and which leave the readings available.

### Walk through Q04 · A duplicate hides a missing measurement

With the virtual environment active, run this from the repository root. The [example](examples/quality_walkthrough.py) uses a [four-row synthetic file](examples/quality-demo/measurements.json).

```powershell
python -i -m examples.quality_walkthrough
```

The example leaves Python open. Inspect the two receipts, then measure the gap between the last two usable samples.

```python
batch.events[1]
batch.events[2]
report["missing_slots"]
(samples[2].event_time - samples[1].event_time).total_seconds()
exit()
```

Both E002 receipts represent the same reading at 10:00:10 UTC. Their receipt times differ by one second. The next usable reading is at 10:00:30. This 20-second gap leaves 10:00:20 unobserved, even though the number of receipts equals the number of expected slots. See the [regression test](tests/test_quality.py).

### Trace a sustained sequence

Run the [seven-reading exercise](examples/anomaly_walkthrough.py) from the repository root with the virtual environment active.

```powershell
python -i -m examples.anomaly_walkthrough
```

Look at `report["windows"][0]`. The first elevated reading occurs at 10 s. At 30 s, the third consecutive reading confirms persistence. The peak is 6.2 mm/s RMS at 40 s. The last elevated reading occurs at 50 s, giving five readings over four ten-second intervals. The low reading at 60 s closes the run. Type `exit()` to return to PowerShell.

### Trace a change of operating mode

The [context exercise](examples/context_walkthrough.py) adds two synthetic log entries to the previous example. Run it from the repository root.

```powershell
python -i -m examples.context_walkthrough
```

STARTUP ends at 30 s and RUNNING begins at 30 s. Inspect `context["samples"][2]` to see which log covers the reading at that instant. The detector still returns a single five-reading sequence. Its first two readings belong to STARTUP and its last three to RUNNING. Under [P0](docs/monitoring-policy.md#choose-a-disposition), this calls for a transition review. Type `exit()` when finished.

### Validate and save a practice report

Run the [report walkthrough](examples/report_walkthrough.py) in the active environment.

```powershell
python -i -m examples.report_walkthrough
```

The example first submits a fictitious S999 reference, then corrects it to S3. Only the valid draft creates a Markdown file in the ignored `runs/practice/` directory. A second save for the same run returns `DESTINATION_EXISTS`. Inspect `draft` or `print(path.read_text(encoding="utf-8"))` in Python after a successful save. Type `exit()` to return to PowerShell.

The output directory must support hard links. Each new walkthrough invocation creates its own run ID. This is an offline exercise with [structured input](docs/architecture.md#report-contract-and-stop-conditions). No model session is involved.

## Target workflow

```mermaid
flowchart TD
    A["Measurements and operating log"] --> B["Python checks timing and continuity"]
    P["Reviewer's monitoring policy"] --> B
    B --> C["Candidate intervals and quality flags"]
    C --> D["ADK agent investigates with Gemini"]
    D --> E{"Enough operating evidence?"}
    E -->|Yes| F["Explain findings with event IDs"]
    E -->|No| G["Name the gap and request verification"]
    F --> H["Validated Markdown report"]
    G --> H
    H --> I["Engineer reviews report and tool history"]
```

## First release

One engineer investigates one recorded batch. Python computes measurements and time windows. A single agent selects investigation tools, interprets operating context and drafts a report. A human checks the evidence and decides what to investigate next.

The first investigation uses synthetic vibration data to practice reviewing an agent’s findings. The chosen rule requires three consecutive readings of at least 5.0 mm/s RMS at ten-second intervals. The prototype will have no connection to live machinery. It will neither control equipment nor claim to diagnose a mechanical fault. Processing a recorded file still involves a remote model when Gemini is used.

## Example of the problem

If a motor reports high values at 10:00:00 and 10:00:10, misses 10:00:20 and reports another high value at 10:00:30, the three values alone cannot establish three consecutive samples at ten-second intervals. The report must preserve that gap. The reviewer can then determine whether additional data would change the conclusion.

## Working in public

Keep credentials, unapproved source data, private review notes, raw traces and answer keys out of Git. Share only reviewed, sanitized evidence. See [the testing guide](docs/testing.md) for what to record.

## License

Copyright © 2026 Muhammed Ali Çelikkol. All rights reserved.

This repository is public for portfolio review. Commercial and non-commercial reuse requires prior written permission, except where applicable law or GitHub’s Terms of Service permit it. See [LICENSE.md](LICENSE.md) for the full notice.
