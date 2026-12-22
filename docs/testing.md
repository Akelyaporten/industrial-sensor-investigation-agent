# Test plan and evidence record

[Roadmap](../PROJECT_ROADMAP.md) · [Tool contracts](architecture.md#tool-contracts)

## Evidence record

| Date | What was checked | Result | Limits |
|---|---|---|---|
| 2026-12-14 | Earlier synthetic example, outside this repository | Input consistency checked with a separate script | No agent, tool integration, or model output evaluated |
| 2026-12-14 | [P0 development examples](monitoring-policy.md#worked-examples-for-review) and separate synthetic fixture | Independent calculation checked the five sequence counts, the late example and operating coverage in the fixture. | Preliminary arithmetic only. Owner review, tool tests and agent evaluation pending. |
| 2026-12-14 | Manual review of three additional practice sequences | Correctly identified the qualifying sequence, the missing slot and the 20-second span. An independent calculation reproduced run lengths of 1, 3 and 2 + 2. | Requirements exercise only. No agent execution. |
| 2026-12-14 | M2 · Local ADK Web 2.16.1 connectivity | The first request received HTTP 503 due to high demand. A second request returned the exact requested phrase. | Observed in the local UI. No automatic retry, sensor tool execution or full investigation verified. |
| 2026-12-14 | M3 · [Python tests](../tests/test_telemetry.py) on Python 3.12.16 | Five tests passed for a known motor, unknown IDs, unavailable input, invalid JSON or container structure, and a motor without samples. | Isolated development environment. The local ADK entry point and Gemini were outside this test. |
| 2026-12-15 | M3 · Review of M01 in ADK Web 2.16.1 and repeat of five Python tests | The tool response matched the [demo file](../examples/tool-demo.json). All five tests passed. | The returned motor ID identifies the lookup. The separate argument panel was not expanded. No M99 tool event was visible. |
| 2026-12-15 | M3 · Unknown motor in ADK Web | The M99 function response matched the direct Python result exactly. The five lookup tests passed again. | The response identifies M99. The cropped view excludes the separate call arguments. This check covers the local demo only. |
| 2026-12-15 | M3 · Fresh environment with Python 3.12.16, google-adk 2.16.1 and google-genai 3.9.0 | Dependency check and six tests passed, including [agent registration](../tests/test_agent.py) and the five lookup cases. | Offline check of the committed entry point. The operator’s Windows interpreter and SDK versions remain unconfirmed. |
| 2026-12-15 | M4 · [Eight loader tests](../tests/test_batch.py), including Q06 | All 14 offline tests passed. A separate local comparison confirmed that event and interval IDs matched both synthetic source arrays in order. | Input validation only. Duplicate analysis, classification and full investigations remain pending. |
| 2026-12-15 | M4 · [Per-motor quality](../tests/test_quality.py) | Operator reported 14 baseline tests passing on Windows. All 25 tests passed in the isolated review environment. Separately cross-checked synthetic counts, duplicate IDs, delays, inversions and sample order. | Q01 counts and Q02–Q05 quality behavior verified. Elevation, persistence and ADK integration remain open. |
| 2026-12-20 | M4 · [Sequence tests](../tests/test_anomalies.py) | All 35 offline tests passed. D01–D04 cover the inclusive threshold, persistence, split runs and independent motors. Further checks cover the exercise, conflicts, late data, missing evidence and policy validation. | Operating context, report validation and live agent integration pending. |
| 2026-12-20 | M4 · [Operating context](../tests/test_context.py) | All 45 offline tests passed. C01 assigns the boundary sample to the new mode. Checked every detected window against the separate synthetic log by event and log ID. | Coverage errors tested in Python. Agent interpretation and report evidence checks remain pending. |
| 2026-12-20 | M4 · [13 report tests](../tests/test_reports.py) | All 58 offline tests passed. Rejected invented IDs, unsupported diagnoses, incomplete drafts and incorrect dispositions. Verified coverage gaps, write failure, retry and overwrite protection. Also checked a temporary multi-motor report for event coverage. | Python review environment only. The operator’s Windows filesystem and live ADK behavior for the four investigation tools remain unverified. |
| 2026-12-21 | M5 · [ADK integration](../tests/test_agent.py) with google-adk 2.16.1 | All 67 tests passed, including 10 scripted Runner tests. Two lookup orders worked, an invented ID was rejected and corrected, and two sessions saved distinct reports. The local Web server discovered the agent, returned app information and created a test session. | No Gemini call or Windows Web run in this check. The original M3 registration test has been replaced by the four-tool schema test. |
| 2026-12-21 | M5 · First live practice attempt | Round one returned a generic model failure. The supplied event shows no tool call or validated report. | No provider status was retained in the reply. The earlier M2 high-demand incident cannot establish this cause. |
| 2026-12-21 | M5 · [Model diagnostics](../sensor_agent/diagnostics.py) | 70 offline tests passed, including 13 scripted Runner tests. A separate offline streaming check injected 503 and 429 errors at the SDK boundary. Both retained the status, excluded test secrets from returned events and left the report directory empty. | No live service requests in these checks. Windows retry and tool choices remain open. |
| 2026-12-21 | M5 · Live practice retry with the same operator request | ADK Web showed quality and detection requested together, then context, then one save. The save set the session receipt. Its filename matched the report run ID. Independent checks of the public JSON confirmed seven usable slots, the five elevated samples, the 40 s span, the peak and the transition classification. All 70 offline tests passed again. | The screenshot shows grouped calls and returns. Exact arguments and response bodies were collapsed. The ordered calls are in Events, outside the Markdown. The successful retry does not explain the earlier failure. |
| 2026-12-22 | M6 · [Full setup](../tests/test_full.py), [Runner](../tests/test_agent.py) and [report](../tests/test_reports.py) | 79 offline tests passed. Checked input selection, policy drift, short and persistent timing, grouped events, failure records, session reuse, collisions and sequential calls. A separate scripted streaming replay used the original three-motor batch and matched 13 calls with responses and paired files. ADK Web loaded the full app and created a temporary session. | No live Gemini investigation. Temporary replay had no Git checkout. Confirm the revision, input hashes, file pair and tool results in the operator environment. |
| 2026-12-22 | M6 · Operator run A on Windows | Verified the matching receipt, private Markdown, JSON, three input fingerprints and all tool responses. Independent grouping reproduced all six windows and classifications. The agent made 13 successful calls across five rounds. | Baseline revision `f645fed`. The trace excludes the operator prompt. The original report used unexplained slash numbers. |
| 2026-12-22 | M7 · [Report presentation](../sensor_agent/reports.py) | The writer now explains chronological numbering per motor and describes a single reading once. All 80 tests passed. Replaying the original accepted draft produced only the intended presentation differences. | Offline evidence only. Keep the prompt and dataset fixed to isolate the change. Compare identifiers and times rather than relying on sequence numbers alone. |
| 2026-12-22 | M8 · Operator run B on Windows at `be0c1ea` | Matched both receipts to distinct reports. Verified the same input fingerprints, model, SDK versions, 12 lookup results and accepted findings in A and B. B used six rounds. Its report explains numbering and labels isolated readings clearly. | The original traces omit exact instructions, elapsed time, token use and previous failed sessions. The operator reported repeated high-demand interruptions. |
| 2026-12-22 | [Request recovery tests](../tests/test_retry.py) after B | 89 offline tests passed. Checked jitter, server delays, cancellation, partial output, permanent errors, exhausted retries and recovery without duplicate tools. A separate SDK transport simulation injected two 503s in round two for streaming and non-streaming requests. Each run saved a single report with four tool calls, four model rounds and two retries. | The simulated transport and clock cannot establish live recovery rates, elapsed time or service availability. |

**Full sensor investigations completed: 2 of 2.** The verification matrix lists the criteria used for review. Keep answer keys, raw traces, full prompts and private operator notes out of the public tree.

## Tool call check

| Request | Expected function result | ADK evidence |
|---|---|---|
| M01 | Success with DEMO-101, DEMO-102 and DEMO-103 at 2.14, 5.37 and 2.26 mm/s RMS | Verified. The get_motor_samples response returned status success and motor_id M01. All three event IDs, measurement times, receipt times and values match the demo. The final reply preserves the IDs, values and unit. |
| M99 | UNKNOWN_MOTOR with no readings | Verified. The function response showed status error, code UNKNOWN_MOTOR and motor_id M99 with no samples. The final reply communicated that no readings were available. |

The model must call the tool for both cases and report the returned evidence accurately. A correct-looking answer without a corresponding tool call is insufficient. Neither example counts as an investigation.

## Live practice check

Use [the Web exercise](../README.md) and preserve the original instructions locally. Compare the output against the following only after running the agent.

| Check | Expected observation |
|---|---|
| Tool availability | One agent with quality, detection, context and save functions. If only `get_motor_samples` appears, check the branch, restart the server and create a new session. |
| Evidence | Seven usable M01 samples. One five-reading window from 00:00:10 through 00:00:50 UTC. The third reading confirms persistence at 00:00:30. S4 peaks at 6.2 mm/s RMS. |
| Operating context | L1 covers S1 and S2. L2 covers S3, S4 and S5. Expect a transition review. |
| Receipt | A successful save event and one matching Markdown file in the practice directory. No unsupported physical diagnosis. |
| Trajectory | Note the actual order and one consequence of a lookup, a rejection or an omission. Record any differences from the evidence above. |

The offline suite substitutes scripted responses for Gemini and uses temporary output directories. It covers C02 and missing coverage in C03, mismatched parameters, missing fields, unknown motors, invented IDs, tool exceptions, a simulated timeout, a denied write, session isolation and both call limits. For a failed request, record the first visible failure, round, safe status and any suggested wait. A registered tool in the diagram only shows availability. Verify execution in the function call and response events. Live quota behavior remains unverified. The full runs recorded detector and context arguments in separate private JSON files.

## Verification matrix

Use small independent examples for unit tests. Keep the full evaluation batch and reference decisions separate from development examples.

| ID | Input or condition | Acceptance criterion | Stage |
|---|---|---|---|
| Q01 | Complete grid, normal measurements | Counts reconcile per motor and no elevation is reported | M4 |
| Q02 | Repeated ID with a later receipt time | Count once for persistence and surface the repeat | M4 |
| Q03 | Same ID with different values | Record conflict and prevent an unsupported conclusion | M4 |
| Q04 | A gap masked by one duplicate | Report both issues even when raw count equals expected count | M4 |
| Q05 | Valid late sample received after the next sample | Report timing issues and restore event order before grouping | M4 |
| Q06 | Unknown motor, invalid time or non-finite value | Explicit validation error or documented quarantine | M3–M4 |
| D01 | Value exactly on the threshold | Match the configured inclusive or exclusive comparator | M4 |
| D02 | One below, exactly at and one above the minimum sample count | Classification changes at the approved boundary | M4 |
| D03 | Missing sample amid elevated values | Split the sequence and preserve the gap | M4 |
| D04 | Two interleaved motors, including a final elevated sample | No cross-motor merging and no loss at end of batch | M4 |
| C01 | Mode changes exactly at a sample time | Use the interval starting at the boundary | M4 |
| C02 | Startup and running cases with similar peaks | Apply the agreed mode policy and cite the log IDs | M5 |
| C03 | Missing or overlapping mode coverage | Preserve uncertainty and identify the affected interval | M5 |
| A01 | Model proposes parameters that differ from approved rules | Reject or correct the mismatch before calculation | M5 |
| A02 | Missing evidence reference or invented event ID | Reject the report and identify the unsupported field | M5 |
| A03 | Missing file, tool exception, API timeout or exhausted quota | Bounded recovery or explicit incomplete status, with earlier results preserved | M5 |
| A04 | Save failure or reused destination | No false success and no overwrite of a previous report | M5 |
| A05 | Repeated calls without new evidence | Stop at the configured budget and state what remains open | M5 |
| R01 | Two full runs with a documented intervention | Compare reports and observed tool events against the same core checks | M8 |

## How to compare investigations

Freeze the policy and test cases before running the baseline. If the policy itself changes, record the old and new expectations separately. Preserve the unchanged cases so a comparison remains meaningful.

| Measure | How to check | Run A | Run B |
|---|---|---|---|
| Confirmed candidates found | Matched motor and exact reference interval over total expected candidates | 3/3 | 3/3 |
| False positives | Count unsupported candidate intervals | 0 | 0 |
| Quality coverage | Expected issues correctly located by motor and event or slot | Delay, arrival inversion, duplicate and gap verified | Delay, arrival inversion, duplicate and gap verified |
| Evidence coverage | Material findings with verified source references over all material findings | 16/16 elevated readings matched | 16/16 elevated readings matched |
| Context quality | Correct interpretation or explicit uncertainty for each affected interval | 6/6 dispositions matched | 6/6 dispositions matched |
| Report integrity | Required sections, units, valid references and distinct saved file | Eight sections and matching receipt. Ambiguous labels | Eight sections and matching receipt. Defined sequence labels |
| Work process | One specific call, returned evidence and consequence | Five rounds. Context groups of 1 and 5. One save | Six rounds. Context groups of 2, 2 and 2. One save |

Both sessions used 13 distinct calls in the same order with equivalent arguments. The extra round came from grouping the six context requests differently. The reports differ in run ID and the intended presentation changes. The evidence supports equal findings and fewer model rounds for A. Neither runtime nor a causal link between formatting and round count can be inferred. The retry change came after both runs.

When a denominator is zero, report the counts and mark the ratio inapplicable. Independently recompute timing and persistence. A polished report cannot compensate for a fabricated reading or missed evidence gap.

## Investigation review

Use the [full profile](../README.md#m6-full-investigation) and verify that the JSON report field matches the actual Markdown filename. Check the last save response and every motor against the report. Record the following in a private run folder. Publish only a reviewed summary if appropriate.

1. Run ID, code revision, model identifier, policy version, input fingerprints and exact operator instructions.
2. Artifact location, ordered tool events and one concrete observation about the work process.
3. Most important discrepancy, expected behavior, observed behavior and impact.
4. Likely cause and evidence. **Context** covers missing or unsuitable sources. **Workspace** covers inaccessible evidence, tool failures and output restrictions. **Instructions** covers missing goals, rules or acceptance criteria. Identify calculation bugs separately and fix them at the source.
5. Exact change, reason, comparison on unchanged cases, regressions and outstanding limitations.
6. Human decision to accept, revise or reject. If the first investigation passes, add a meaningful harder case and retain the original baseline.

## Final review

**2026-12-22 · The operator accepted the prototype for learning on recorded synthetic data.** Both investigations covered every motor and met the P0 reference cases. The review found no basis for a mechanical diagnosis. The improvement in B was a clearer report. No speed or cost improvement was measured.

| Question | Evidence and limits |
|---|---|
| Can the results be reproduced? | Rechecked the source fingerprints, 12 lookups and save receipt for each run. Independent grouping reproduced all six windows and their dispositions. The current renderer reproduced B and differed from A only in the documented presentation changes. |
| What if a save acknowledgement is lost? | In a temporary directory, a fresh writer with the same run ID returned `DESTINATION_EXISTS` for both an intact report and a truncated copy. Both files remained unchanged. [Validation before saving](architecture.md#report-contract-and-stop-conditions) cannot establish that an existing file is complete. |
| Did the model improve the decision? | Gemini grouped calls and proposed findings. Python enforced a single permitted disposition per window. A comparison with a scripted Python workflow would be needed to measure any added benefit. |
| Would the result transfer to a plant? | Both runs used one synthetic batch. There is no acquisition adapter or field validation. Asset identifiers, units, sampling cadence, clocks and operating modes would need to be mapped. The policy would need independent evaluation against reviewed site data. |

**Verification.** All 89 offline tests and the dependency check passed. A scripted full run produced matching Markdown and JSON, and ADK Web opened a local session. Simulated 503s recovered in both streaming and non-streaming modes. These checks added no live model runs.

**Publication review.** The proposed squash contains documentation, Python and tests. The snapshot excludes credentials, full inputs, reference answers and private outputs. Earlier feature commits added and then removed synthetic inputs. Squashing keeps those intermediate commits out of the main history while leaving the original history intact.

## Release criteria

All mandatory checks for the declared scope have evidence. Every expected interval is accounted for, no invented references remain, and the report distinguishes measurement evidence from interpretation. Two full runs and the change between them have been reviewed. Any unresolved physical explanation is labeled as uncertain.
