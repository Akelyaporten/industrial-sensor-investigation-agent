# Industrial Sensor Investigation Agent

**Which vibration events deserve an engineer’s attention, and which ones need better data first?**

This project aims to answer that question for a recorded batch of motor telemetry. A late reading can restore a sequence that looked broken. A repeated message can make an isolated spike look persistent. A missing operating log can leave several explanations open.

**Status • Monitoring policy selected for the learning prototype.** The investigation workflow, Python tools and agent are planned. An external synthetic example has been checked for data consistency. No end-to-end agent run has been verified. This repository currently contains the design and evaluation plan.

**Public portfolio · [Proprietary, all rights reserved](LICENSE.md)**

**Start here → [Project roadmap and current checkpoint](PROJECT_ROADMAP.md)**

| If you want to… | Read |
|---|---|
| Resume work, check scope or decide what comes next | [Project roadmap](PROJECT_ROADMAP.md) |
| Review the simulation rules | [Monitoring policy](docs/monitoring-policy.md) and [P0 settings](examples/monitoring-policy.json) |
| Understand which decisions belong to Python, Gemini and the reviewer | [System architecture and tool contracts](docs/architecture.md) |
| Verify results and compare two investigations | [Test plan and evidence record](docs/testing.md) |
| Continue work with a coding assistant | [Repository instructions](AGENTS.md) |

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
