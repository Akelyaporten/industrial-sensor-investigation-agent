# System architecture

[Roadmap](../PROJECT_ROADMAP.md) · [Verification matrix](testing.md#verification-matrix)

**Design status.** Input loading, quality checks, sequence detection, operating context lookup and report generation work offline. One ADK agent now registers the four tools for the M5 practice batch. The M3 [sample lookup](../sensor_agent/telemetry.py) is a teaching tool for one fixed demo file. It does not implement the four investigation contracts below.

## Scope and trust boundaries

One operator starts an investigation over a fixed batch. The Python process controls which data can be read, which policy applies and where a report can be saved. Gemini interprets the task and selects tools through Google ADK. Pass only the permitted evidence needed for the current decision to the remote model. Keep the independent review key out of the model's workspace.

```mermaid
flowchart TD
    O["Operator and approved policy"] --> A["ADK session"]
    A <--> M["Gemini"]
    A --> Q["Quality check"]
    A --> D["Sequence detection"]
    A --> C["Operating context"]
    B["Validated local batch"] --> Q
    B --> D
    L["Interval log"] --> C
    Q --> E["Evidence indexed by ID"]
    D --> E
    C --> E
    E --> A
    A --> V{"Report supported?"}
    V -->|Yes| R["New Markdown report"]
    V -->|No| X["Return gaps or stop"]
    R --> H["Human review"]
    X --> H
```

The agent can choose the order of permitted lookups. A report validator checks coverage regardless of tool order. Read-only tools operate on the same batch and approved policy throughout a run.

## M5 session and tool boundaries

[build_agent](../sensor_agent/agent.py) binds one immutable batch to the quality checker, anomaly detector, operating log lookup and report writer. The Web entry point selects only `examples/integration-demo/`. A separate operator message defines the actual task. A policy instruction describes the allowed decisions and report format. No function accepts an input or output path from the model.

- **Goal-driven execution.** The model chooses which lookup to make and in what order. The writer recomputes findings. A valid report proves coverage of its contents. Use Events to verify the sequence of calls that led to it. Quality and detection can share a model round because [the detector](../sensor_agent/anomalies.py) obtains usable samples from its own quality checker. A grouped request does not establish execution order within the group.
- **Session isolation.** ADK injects the tool context. The writer derives an opaque UUID from the app, user and session identifiers. Attempts in the same session target one exclusive filename under `runs/adk-practice/`. Different sessions get independent files. Direct Python walkthroughs still use a random UUID.
- **Bounded work.** Session state tracks up to 12 model rounds and 16 tool calls including retries. A group that would exceed the tool budget is refused as a whole. A successful write records the receipt and stops further model requests. An attempt that ends without a receipt produces an incomplete status. Review the final tool response and the saved file.
- **Model diagnostics.** The round counter increments before the model request. The error callback handles SDK exceptions. The response callback also checks ADK error codes and preserves an already sanitized reply. [Diagnostics](../sensor_agent/diagnostics.py) select known statuses, HTTP codes and numeric retry delays. Only explicit provider wording triggers the high-demand hint. Raw error bodies stay out of the operator reply. Keep local traces private. This change adds no retry loop.
- **Failure handling.** Invalid tool inputs and rejected reports can be corrected within budget. A model failure or budget exhaustion leaves the task incomplete. A missing measurement source stops setup. A missing operating log preserves numerical evidence and forces uncertainty for persistent findings.

The application restricts the registered capabilities. The development server is intended for local use. Keep the evaluation inputs, run traces and credentials outside the public tree.

## Input contract

| Source | Required information | Interpretation |
|---|---|---|
| `measurements.json` | `start`, `end_exclusive`, `interval_seconds`, `motors`, `events` | One batch with an inclusive start and exclusive end |
| Each event | `event_id`, `motor_id`, `event_time`, `received_at`, `vibration_rms_mm_s` | UTC time, finite value in mm/s RMS, one observation per expected slot |
| `operating_log.json` | `intervals` containing `log_id`, `motor_id`, `start`, `end_exclusive`, `mode` | Match by motor and measurement time using half-open intervals |
| Monitoring policy | Version, signal, units, comparator, threshold, minimum samples, delay limit, gap rules and mode policy | Owner-reviewed parameters fixed for the duration of a run |

Reject unknown motors, malformed times and invalid windows with specific error messages. Preserve problematic rows as quality evidence where possible. If a required source is missing, stop or mark the affected finding unresolved under the agreed policy. A failed lookup must never become a clean bill of health.

### M4 loader behavior

[load_batch](../sensor_agent/batch.py) reads the two fixed filenames from an operator-selected directory. It is an internal Python function. The ADK agent cannot choose the directory.

- Invalid measurement files or headers raise `InputError`. P0 requires distinct motor IDs and whole ten-second slots. UTC timestamps use seconds, optional microseconds and an explicit Z or +00:00 suffix.
- The event array defines receipt order. Valid rows retain their zero-based source positions and IDs, including repeats and late readings received after the observation window. Rejected rows retain their positions, available IDs and reasons. Reconcile the raw count as the number of accepted rows plus the number rejected.
- A missing or malformed operating log sets `log_error` and withholds all intervals. Using partial context could hide an overlap. Measurements remain available. A valid empty log has no intervals and no source error. In either case the operating mode remains unresolved.
- Valid overlaps and unfamiliar modes remain visible for the later coverage check. Loading alone makes no determination about persistence or motor condition.

### M4 quality checks

Construct [QualityChecker](../sensor_agent/quality.py) with one validated batch. Its `check_data_quality(motor_id)` method returns a JSON-compatible summary. Success means the check completed. Inspect the issues even when the status is successful.

1. Select the motor first. Find delays and arrival inversions in original file order, including repeated receipts. A rejected row with a known motor contributes to its receipt count and rejection list. Unassigned rows remain in `batch.rejected` for batch review.
2. Group by event ID and by slot separately. `unique_count` counts distinct IDs among accepted rows. For identical payloads keep the earliest receipt, breaking ties by source position. A conflicting ID makes all its slots unresolved, even if another ID competes at one of them.
3. Walk the ten-second grid. A missing slot has no accepted reading. An unresolved slot has conflicting evidence. Each expected slot is usable, missing or unresolved. Only usable readings appear in `samples(motor_id)`, ordered by measurement time. Always compare adjacent timestamps when building runs.

The [Q04 example](../examples/quality_walkthrough.py) shows the original receipts alongside the quality report and usable samples.

### M4 sequence detection

[AnomalyDetector](../sensor_agent/anomalies.py) accepts a validated batch and uses the quality checker’s ordered samples. Its P0 interface rejects mismatched parameters and unknown motors. No usable data produces an explicit error. Valid data with no elevated readings produces an empty list. Always consult the separate quality summary for coverage.

Each window includes supporting IDs, first and last elevated sample times, span, count, peak and persistence. A tie uses the earliest peak. The third elevated sample supplies `confirmed_at` in measurement time, even when a delayed receipt restores continuity. Short observations have a null confirmation time. A gap or low reading ends the current window. The final window closes at the end of the batch. The measured span gives no information about vibration between samples.

### M4 operating context

Pass a detector window’s `start_time` and `last_sample_time` to [OperatingContext](../sensor_agent/context.py). The query includes both endpoints so it can also cover a single observation. Each log interval includes its start and excludes its end. At a shared boundary only the new interval applies. Compare the measurement timestamp to intervals for the requested motor, even if the reading arrived later.

A successful lookup returns one row per usable reading. Check `complete` before using its modes. Missing coverage, an unknown mode, overlapping log entries or an unavailable log leave the affected mode unresolved. The result retains matching log IDs and their original intervals for review. A request spanning a missing or unresolved measurement fails with `INCOMPLETE_SEQUENCE` and lists unusable times. Ask for each detected window separately.

The [transition example](../examples/context_walkthrough.py) shows STARTUP and RUNNING within one window. The lookup supplies evidence. The policy governs the eventual report disposition.

## Tool contracts

| Registered Python function | Responsibilities | Required result |
|---|---|---|
| `check_data_quality(motor_id)` | Compare receipt order with event order. Check identity, expected slots, latency and conflicts. | Received, unique and expected counts, missing slots, duplicate IDs, delays, conflicts and out-of-order IDs |
| `detect_anomalies(motor_id, threshold, min_samples)` | Validate arguments against the frozen policy and calculate contiguous elevated windows on canonical samples. | Policy ID, start and last sample, count, peak and units, event IDs and persistence result for each window |
| `get_operating_context(motor_id, start_time, end_time)` | Look up log intervals covering the requested samples, including the final sample. | Covered sample times, log IDs, observed modes, gaps or contradictions |
| `save_investigation_report(report)` | Check required sections, evidence references, coverage and permitted destination. | Run ID and saved path, or specific validation errors. Never overwrite another run. |

All tools return structured data with a status and actionable errors. Keep the model away from arbitrary file reads, external actions and unrestricted output paths. Tools should return compact evidence summaries with IDs instead of full recordings.

## Calculation rules for the proposed baseline

1. Preserve arrival order for the quality check. Compare each motor's event time to the greatest prior event time received for that motor. A high transmission delay and an out-of-order arrival are separate findings.
2. Count equivalent retransmissions once per motor and event ID, retaining repeat evidence. Quarantine incompatible payloads sharing the same identity. Treat different IDs at the same sample slot as an ambiguity to resolve.
3. Compare actual slots to the declared grid, including its first and last expected samples. Missing slots must remain visible even if a duplicate restores the raw count.
4. Sort valid unique samples by measurement time within each motor. In retrospective mode, include valid delayed samples after sorting. Split a sequence at a gap, invalid slot or below-threshold value.
5. Apply the approved comparator. For a regular sequence of N samples at spacing T, the time from the first to last reading is (N − 1) × T. Preserve both timestamps and the sample count.
6. Match each qualifying sample to the operating log. An interval ending exactly at a sample time excludes that sample. Flag incomplete, overlapping or mixed operating context, then apply the reviewed mode policy.

## Report contract and stop conditions

[ReportWriter](../sensor_agent/reports.py) binds one validated batch, an operator-controlled output directory and a generated run ID. The only argument to `save_investigation_report(report)` is a JSON string containing the proposed findings. This [transition example](../examples/report_walkthrough.py) represents five elevated readings.

```json
{
  "M01": [{
    "event_ids": ["S1", "S2", "S3", "S4", "S5"],
    "log_ids": ["L1", "L2"],
    "unresolved_event_ids": [],
    "disposition": "Review transition"
  }]
}
```

- Include every motor exactly once. List all elevated windows in detector order, including short observations. Use an empty list when usable readings have no elevations. A motor with no usable evidence blocks publication.
- Include all event IDs in measurement order and each matching log ID once. List event IDs with missing, unknown, overlapping or unavailable coverage in order. If S3 has no matching interval, include it in `unresolved_event_ids` and choose `Verify context` for the persistent sequence. A short sequence stays a `Short observation` even with incomplete context.
- Python independently recomputes windows and coverage, checks the [P0 disposition](monitoring-policy.md#choose-a-disposition), and renders the eight sections. Extra fields and free-form diagnoses are rejected. This approach checks a limited vocabulary of findings. It cannot verify the truth of arbitrary prose or the accuracy of the original sensors.
- Validation precedes file creation. The writer stages the complete text in the output directory, then creates a hard link with a unique run filename. Unsupported filesystems and failed writes return an error. A collision or repeat save cannot overwrite an existing report. Use a fresh writer per investigation and keep output paths private.

The Markdown report contains an executive summary, data quality, anomalous sequences, operating context, incident classification, supporting evidence, limitations and recommended follow-up. For every significant finding provide the motor, UTC range, measured values and units, event IDs, applicable policy, log IDs or missing context, and a defensible disposition.

A complete run accounts for every motor and every candidate, even if a candidate remains unresolved. Stop once a single validated report is saved. Bound retries and total calls at session start. Stop with a clear incomplete status on budget exhaustion, unrecoverable input failure or failed save. A human assesses whether the interpretation follows from the facts.

## Proposed repository layout

| Location | Role | State |
|---|---|---|
| `README.md`, `PROJECT_ROADMAP.md`, `AGENTS.md`, `docs/` | Navigation, scope, handoff and review | Planning baseline |
| `sensor_agent/` | ADK entry point, M4 analysis and report generation, M5 registration | All four tools observed in live practice |
| `tests/` | Deterministic unit tests | M3 lookup, M4 analysis and M5 scripted Runner covered |
| `examples/` | [Synthetic P0 policy](../examples/monitoring-policy.json) | Policy, walkthroughs and M5 practice batch available |
| `agent_inputs/`, `runs/`, `reviewer/` | Local batches, traces, reports and private evaluation | Excluded from version control |
