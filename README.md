# Industrial Sensor Investigation Agent

**Which vibration events deserve an engineer’s attention, and which ones need better data first?**

This project aims to answer that question for a recorded batch of motor telemetry. A late reading can restore a sequence that looked broken. A repeated message can make an isolated spike look persistent. A missing operating log can leave several explanations open.

**M9 · Accepted for learning with synthetic data.** [Two investigations](docs/testing.md#how-to-compare-investigations) of the same three-motor batch found all three expected persistent sequences with no extra candidates. Run B made the sequence numbers easier to follow. The later [retry logic](README.md#temporary-gemini-failures) has been tested offline.

## What the agent decides

Gemini chooses which tools to call, groups lookups and submits structured findings. Python computes the intervals, checks evidence and enforces the P0 decision for each sequence. It then writes the report. The human reviewer decides which observations warrant follow-up.

This exercise demonstrates tool use and evidence checking. It leaves open whether Gemini improves on a Python-only workflow for this fixed policy. The project reads recorded JSON and has no live sensor connection. The threshold is a simulation setting. See the [final review](docs/testing.md#final-review) for limits on interpreting or recovering a saved report.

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

The 89 offline tests need no API key. To run only the ADK integration checks, use `python -m unittest discover -s tests -p test_agent.py -v` in the active environment.

## M6 full investigation

Use the activated Python environment from the repository root. Stop the old ADK server. From the separate synthetic kit, copy only the two files inside `sensor-kit/agent_inputs/` into the repository's ignored `agent_inputs/` folder. Keep the reviewer folder, generator, answer key and earlier runs outside the agent inputs.

Check the checkout and data locally before sending anything to Gemini.

```powershell
git status --short --branch
git check-ignore agent_inputs/measurements.json agent_inputs/operating_log.json runs/full/probe.json
python -m sensor_agent.preflight
```

All three paths should be ignored. The original kit has three motors and 180 receipts. Record the displayed versions and fingerprints privately. Check for local edits because the revision identifies committed code only. Preflight makes no model request. The synthetic marker is a label, so inspect the approved files yourself before starting a live session.

For the live run, configure the local key as in M5 and start the server in the same shell.

```powershell
$env:SENSOR_PROFILE = "full"
adk web --host 127.0.0.1 --port 8000 sensor_agent
```

Open [ADK Web](http://127.0.0.1:8000) and create a **new session**. Use your own instructions for every motor, including allowed sources, exclusions, P0, output location, required evidence and acceptance criteria. Save the exact wording separately. Leave the lookup order open. A live run sends the request and tool results to the remote model.

Check for a matching `investigation-<run_id>.md` and `investigation-<run_id>.json` in `runs/full/`. Compare the JSON fingerprints with preflight. Inspect the grouped calls, returned results, context bounds and receipt before starting [your review](docs/testing.md#investigation-review). A JSON file alone can record an incomplete attempt. Preserve the Events view if trace export fails. Keep the entire folder private.

After stopping the server, use `Remove-Item Env:SENSOR_PROFILE -ErrorAction SilentlyContinue` to return to the default practice profile. Restart ADK and use a fresh session whenever the profile or inputs change.

## Temporary Gemini failures

The [model adapter](sensor_agent/retry.py) retries HTTP 500, 502, 503 and 504 in the same session if no model output has been emitted for that round. Leave ADK running. The terminal prints the status, retry number and wait time. Completed tools stay in the session.

Each model round allows the initial request and up to four retries. Delays start at 2, 4, 8 and 16 seconds with up to one additional random second each. A longer valid Retry-After value takes precedence. If the next delay would exceed 60 seconds of total planned waiting for this round, the agent stops. Network time is additional. Extra attempts may consume quota.

In full mode, check `model_retries` in the private JSON for retry status and scheduled wait by model round. `elapsed_seconds` measures the agent turn including waits. An empty retry map means the adapter recorded no retries. A terminal failure still requires a new full session after resolving the cause. Check quota and rate limits for HTTP 429 before trying again.

## M5 · Goal-driven practice in ADK Web

The practice agent reads the public [measurements](examples/integration-demo/measurements.json) and [operating log](examples/integration-demo/operating_log.json) once at startup. It uses [P0](examples/monitoring-policy.json) and offers four tools. Gemini chooses the lookup order. Live requests send the operator message and tool results to the configured model. Keep the exercise synthetic.

Stop an earlier ADK server before restarting. For the live demo, set `GOOGLE_API_KEY` in the ignored `sensor_agent/.env` file using a local editor. Keep the key and ADK session data private.

```powershell
.\.venv\Scripts\adk.exe web --host 127.0.0.1 --port 8000 sensor_agent
```

Open [the local UI](http://127.0.0.1:8000), select `sensor_agent`, and start a **new session**. The app expects an investigation task. A plain chat answer without a save receipt leaves the investigation incomplete.

1. Write your own request. State what decision M01 needs, which demo files and policy to use, which sources to exclude, and which report sections and evidence you will accept. Specify the [report contract](docs/architecture.md#report-contract-and-stop-conditions) and the configured destination `runs/adk-practice/`. Ask for an observable record of calls, results and uncertainties. Leave the lookup order open.
2. Inspect **Events**. Record the actual call order, the evidence returned and any correction. Check the arguments of `get_operating_context` against the detector’s first and last sample times.
3. Confirm `save_investigation_report` returned success. Match its filename to the Markdown file in `runs/adk-practice/` and inspect the report. Keep your prompt, traces and report private. This practice run is separate from the two full investigations.
4. If incomplete, inspect the first failed call. A rejected draft can be corrected within the session budget of 12 model rounds and 16 total tool calls. A successful save closes that session for new work. Start a fresh session to repeat the exercise.

**If the model request fails**, keep the status code and round number. A model round starts before the service replies. For HTTP 429 check quota and request limits. If HTTP 503 persists after automatic retries, give the service time to recover. Follow any reported wait time. For an unknown status, check the local terminal for additional clues. Keep raw logs private. See the [Gemini API error reference](https://ai.google.dev/gemini-api/docs/api-errors).

**Review after the run.** Check [the expected evidence and troubleshooting notes](docs/testing.md#live-practice-check). The output filesystem must support hard links.

## M3 · Historical lookup demo

The [read-only lookup](sensor_agent/telemetry.py) and [three-row demo](examples/tool-demo.json) remain available for the original [M01 and M99 tests](docs/testing.md#tool-call-check). M5 replaces the demo registration with the four investigation tools.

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

## Example of the problem

If a motor reports high values at 10:00:00 and 10:00:10, misses 10:00:20 and reports another high value at 10:00:30, the three values alone cannot establish three consecutive samples at ten-second intervals. The report must preserve that gap. The reviewer can then determine whether additional data would change the conclusion.

## Working in public

Keep credentials, unapproved source data, private review notes, raw traces and answer keys out of Git. Share only reviewed, sanitized evidence. See [the testing guide](docs/testing.md) for what to record.

## License

Copyright © 2026 Muhammed Ali Çelikkol. All rights reserved.

This repository is public for portfolio review. Commercial and non-commercial reuse requires prior written permission, except where applicable law or GitHub’s Terms of Service permit it. See [LICENSE.md](LICENSE.md) for the full notice.
