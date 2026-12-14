# Industrial Sensor Investigation Agent

**Which vibration events deserve an engineer’s attention, and which ones need better data first?**

This project aims to answer that question for a recorded batch of motor telemetry. A late reading can restore a sequence that looked broken. A repeated message can make an isolated spike look persistent. A missing operating log can leave several explanations open.

**Status · Local connectivity verified.** ADK Web 2.16.1 loaded the local agent and displayed the requested model response on a second attempt. The [test record](docs/testing.md#evidence-record) distinguishes this connectivity check from a full sensor investigation. The generated agent package is still local.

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

The observed setup uses Windows PowerShell, an activated Python virtual environment and ADK 2.16.1. From the repository root, an existing local `sensor_agent/agent.py` and `sensor_agent/__init__.py` are required for ADK Web. For a fresh setup, follow the [ADK Python quickstart](https://adk.dev/get-started/python/) to create a `sensor_agent` package if it does not already exist. Keep credentials in the ignored `sensor_agent/.env`.

```powershell
python --version
python -m pip show google-adk google-genai
git check-ignore -v sensor_agent/.env
adk web --port 8000
```

Open [the local UI](http://localhost:8000), select `sensor_agent` and start a fresh session. Ask for the exact text `Agent connection successful.` Inspect the Events panel for the returned message. A successful response establishes connectivity only. Record the actual local Python and package versions before sharing reproduction instructions.

## M3 · Give the agent a read-only tool

The [Python lookup](sensor_agent/telemetry.py) reads only the [three-row demo](examples/tool-demo.json). Its sole argument is a motor ID. It cannot select another data file. This exercise checks tool invocation before adding full validation and anomaly detection.

From the project root, run `python -m unittest discover -s tests -v`. Keep your working model and credentials unchanged. In the locally generated `sensor_agent/agent.py`, add this import near the top.

```python
from .telemetry import get_motor_samples
```

Inside the existing `root_agent = Agent(...)` constructor, add the following argument. If a `tools` list already exists, append the function to that list once.

```python
tools=[get_motor_samples],
```

Pass the function itself. ADK uses its signature and docstring to describe the tool to the model. The Python function runs when the agent requests the tool with an argument.

Restart ADK Web. In a fresh session ask the agent to call `get_motor_samples` for `M01` and show event IDs and readings. In a second session request `M99`. Inspect the **Events** panel for the function name, exact argument, return value and final text. Compare them against [the test record](docs/testing.md#tool-call-check). Keep the generated package entry point local until it has been checked for credentials.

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
