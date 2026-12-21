# Project roadmap

This is the project's source of truth for scope, progress and the next engineering decision. Start here after any break. Update the checkpoint in the same change that advances a milestone.

## Current checkpoint

| Field | Current value |
|---|---|
| Last reviewed | 2026-12-21 |
| Current stage | **M6 — Prepare the first full investigation** |
| Last completed work | M5 · Live practice passed. The save receipt matched the reviewed report. [70 offline tests passed](docs/testing.md#evidence-record). |
| Verified outside the repository | Synthetic input checks, local connectivity and the operator’s ADK Web practice run. See [evidence limits](docs/testing.md#evidence-record). |
| Implementation | [Goal-driven ADK agent](sensor_agent/agent.py) on `feature/agent-integration` using [public practice data](examples/integration-demo/measurements.json). M4 is merged into main. |
| Investigation history | One incomplete practice attempt and one successful practice run. 0 of 2 full investigations completed. |
| Working budget | 160 minutes planned for M4–M9, plus reserve. Actual time spent has not been measured. |
| Selected scope | Learning exercise on synthetic vibration data. Three consecutive readings ≥5.0 mm/s RMS, 10 seconds apart. |
| Open decisions | The separate Windows development environment still needs its exact Python and Google Gen AI SDK versions recorded. |
| Next action | Prepare an explicit full-batch configuration for the two approved input files and a separate private output directory. The Web entry point still loads the practice batch. |
| Next deliverable | M6 · Freeze the inputs, policy, model and code version. Preserve report A and its ordered ADK events privately. |

## Objective and finish line

Given time-stamped motor measurements, an operating log and explicit monitoring rules, identify sustained excursions that deserve review. Explain where operating context changes the interpretation and where the evidence is incomplete.

The first release is complete when a reviewer can reproduce the numerical findings, trace every material conclusion to evidence, and compare two full investigations after one documented change. The reviewer must be able to explain why an interval was flagged, treated as a short observation or left unresolved.

### Working scope

| Included in the first version | Deferred |
|---|---|
| Recorded JSON, event and arrival times, one batch | Streaming brokers, live acquisition, actuator access |
| One RMS vibration signal per motor as a starting point | Extra signals, adaptive baselines and trained models |
| Configurable threshold and persistence rules | Predictive maintenance and failure forecasting |
| Python calculations, one ADK agent, Gemini, local development UI | Distributed agents, vector search, custom dashboard |
| One Markdown report per run and a private review record | Production hosting, notifications and database services |

The first investigation uses vibration alone and a fixed threshold. This learning exercise makes no claim of industrial validation. If a change would require new data or overrun the budget, record the trade-off before extending the target.

## Critical path

| Stage | Planned time | Depends on | Exit evidence | Status |
|---|---:|---|---|---|
| M0 · Planning | Preparatory | — | Roadmap, architecture and test plan | Documented |
| M1 · Scope and policy | 25 min | M0 | Approved rules and reference examples | Complete for simulation |
| M2 · Development environment | 35 min | M1 | Successful local start and model response | Connectivity passed |
| M3 · One tool call | 20 min | M2 | Observable function call with checked response | Complete for the local demo |
| M4 · Python analysis | 60 min | M1 | Deterministic tests and error cases | Complete offline |
| M5 · Agent integration | 30 min | M3, M4 | Small end-to-end smoke test | Passed on the public practice batch |
| M6 · Investigation 1 | 15 min | M5 | Report A and observable events | Planned |
| M7 · Diagnosis | 20 min | M6 | Evidence-backed change decision | Planned |
| M8 · Investigation 2 | 20 min | M7 | Report B and comparison | Planned |
| M9 · Final review | 15 min | M8 | Acceptance decision and residual gaps | Planned |

M4 can proceed while model access is blocked. No model smoke test counts as a full investigation.

## M1 · Define the decision and the policy

The [P0 policy](docs/monitoring-policy.md) includes five worked examples. Three additional hand calculations passed. The [JSON parameters](examples/monitoring-policy.json) apply to the simulation only.

- [x] Define the exercise as simulated triage. Practice determining which intervals merit review and which require more evidence.
- [x] Select RMS vibration, the sample grid and the inclusive persistence rule for the synthetic batch.
- [x] Decide whether late arrivals count in a retrospective analysis. Define duplicate identity, conflict handling and the delay threshold separately.
- [x] Define how startup, running, mixed modes, gaps and missing log coverage affect a finding.
- [x] Declare the approved sources. Exclude unrelated data and keep the independent answer key and generator outside the tool workspace.
- [x] Hand-check a short sequence, a qualifying sequence and a sequence interrupted by a gap.

**Exit.** The policy determines the expected result for each reference case without relying on model judgment. Keep the approved policy with the run inputs. Publish a sanitized example only if appropriate.

## M2 · Establish a reproducible environment

- [x] Create an isolated Python environment and confirm the ADK version in the UI.
- [ ] Record the exact Python and Google Gen AI SDK versions for reproducibility.
- [x] Verify model connectivity with one successful non-sensitive request. Remaining quota was not measured.
- [x] Launch the ADK development UI locally and confirm a fresh session can be created.
- [x] Record the working launch procedure in the README once verified.

**If blocked.** Continue M4 offline. If the time reserve is at risk, use a file-capable assistant for both investigations and disclose the change. Keep ADK integration open until it has actually passed.

## M3 · Verify a single tool interaction

- [x] Check the read-only Python lookup on the synthetic development example. [Five tests](tests/test_telemetry.py) passed locally.
- [x] Expose a read-only function for one known motor using [the input contract](docs/architecture.md#input-contract).
- [x] Verify the M01 tool name, returned motor ID, sample evidence and final answer. The response echoes the requested ID.
- [x] Verify the M99 function response and rejection payload against the displayed answer.
- [x] Try an unknown motor. Confirm a clear error reaches the user without fabricated measurements.

**Exit.** A reviewer can locate one successful call and one rejected request. The model cannot select arbitrary filesystem paths.

## M4 · Implement and test deterministic analysis

- [x] Load and validate the two JSON sources. Preserve record IDs and original receipt order.
- [x] Check duplicates, delays, arrival inversions and missing slots independently for each motor.
- [x] Build event-time sequences, split gaps, identify threshold crossings and return peak values with supporting IDs.
- [x] Match operating intervals and return missing or ambiguous coverage explicitly.
- [x] Implement report validation and safe, versioned output. Exercise calculations independently of the LLM.

**Exit.** The relevant [test cases](docs/testing.md#verification-matrix) pass with recorded evidence. Any mismatch has a documented cause and correction.

## M5 · Integrate one investigation agent

- [x] Register the four [tool contracts](docs/architecture.md#tool-contracts) with one agent.
- [x] Define the goal, permitted sources, output location, review standard and observable work log in the operator's own words. The practice request used the configured destination.
- [x] Enforce the approved policy in Python. Require explicit evidence or an unresolved finding for every candidate.
- [x] Verify that a missing field, a failed lookup and a rejected report cannot produce silent success in the scripted ADK Runner.
- [x] Run the small example with Gemini in ADK Web. Review the [visible tool events and saved Markdown](docs/testing.md#evidence-record). Individual argument and response panels remained collapsed.

**Exit.** The agent can produce one validated report from a small example and can stop cleanly when required evidence is unavailable.

## M6–M8 · Investigate, diagnose and repeat

1. **M6.** Freeze input versions, policy, tool version and model ID. Run the full batch in a fresh session. Save report A and an ordered record of tool calls, results and uncertainties privately.
2. **M7.** Review findings against the reference cases, then inspect the observable steps. Identify the first action or missing evidence that explains a discrepancy. Classify the issue as context, workspace or instructions. If code failed, identify the exact tool defect too.
3. **M7.** Write down the smallest justified change and the result it should affect. If the first report passes, introduce a meaningful additional constraint and preserve the original checks.
4. **M8.** Run the entire investigation again in a separate session. Keep report A unchanged. Compare report B with A on the same core cases. Explain gains, remaining failures and regressions.

**Exit.** Two full investigations, a specific change with a reason, at least one observation about the work process and a comparison supported by evidence. A third run is optional if it resolves an open question.

## M9 · Release review

- [ ] Confirm each requested report section is present and each major finding has event and context references or an explicit evidence gap.
- [ ] Recompute the important intervals and verify no unsubstantiated mechanical diagnosis appears.
- [ ] Record the final decision as accept, revise or reject. List the limitations that still matter.
- [ ] Review the publication diff for secrets, private data and unverified claims. Update README, architecture, testing and this checkpoint together.
- [ ] Tag a release only when the documented scope and its evidence agree.

## Change control and Git workflow

Start significant changes on a focused branch such as `feature/telemetry-quality`. Link a tracking issue if one exists. Keep calculations and model output independently testable. Before merging, review success and failure cases, inspect the staged diff and record evidence. Close a milestone only after its exit criteria are met.

**Priority when time runs short.** Drop extra sensors, plots, UI work and optional comparisons first. Preserve input validation, evidence traceability, two complete investigations and the review between them. Report an incomplete milestone honestly if those steps cannot be finished.

| Decision | State | Reason | Revisit when |
|---|---|---|---|
| D01 · One agent, four tools | Verified in live practice | A single operator needs an auditable investigation | Independent roles would improve a measured failure |
| D02 · Python owns measurements and policy checks | Design direction | Identical data and rules must reproduce the same intervals | Calculation requirements change |
| D03 · Vibration with threshold persistence | Selected for practice | Matches the initial example and fits the time budget | Evaluate after two full runs |
| D04 · Keep reference answers private | Design direction | Independent evaluation requires separation | Review process changes |
| D05 · Goal-driven execution | Selected 2026-12-21 | Observe how Gemini chooses evidence and recovers from rejected attempts. Python validates the proposed findings and bounds calls. | Reassess after the full batch for missed evidence or unnecessary calls |

## Handoff after each session

Edit the checkpoint above, then append one row here. Keep the rationale for earlier decisions intact. Link a commit, test result or reviewed artifact when available.

| Date | Stage | Evidence and new information | Remaining issue | First step next time |
|---|---|---|---|---|
| 2026-12-14 | M0 | [Design](docs/architecture.md) and [test plan](docs/testing.md) drafted | Monitoring policy open | Agree on M1 cases |
| 2026-12-14 | M0 · Public repository | Checked all six uploaded files against the planning package, restored the architecture file extension and added [reuse terms](LICENSE.md). | No monitoring rules approved yet | Define how gaps and delayed arrivals affect continuity. |
| 2026-12-14 | M1 · Draft | Selected vibration-only scope for practice. Proposed timing and mode rules with [worked examples](docs/monitoring-policy.md#worked-examples-for-review). | Owner review pending. No agent runs. | Hand-check the sequences and review timing and mode choices. |
| 2026-12-14 | M1 · Complete | P0 adopted for simulation. Three practice cases checked. [Engineering basis](docs/monitoring-policy.md#engineering-basis-and-limits) distinguishes industrial practices from synthetic settings. | No tool or agent testing yet. | Verify the local Python installation. |
| 2026-12-14 | M2 · Connectivity | [Local ADK check](docs/testing.md#evidence-record) passed on the second request. | Python and SDK version numbers still to record. | Verify a read-only tool call in M3. |
| 2026-12-14 | M3 · In progress | [Read-only lookup](sensor_agent/telemetry.py) passed five isolated Python tests. | Live ADK tool calls pending. | Register the function and inspect both tool responses. |
| 2026-12-14 | M3 · Output review | [Both displayed replies](docs/testing.md#tool-call-check) matched the demo. | Function events still unverified. | Check the tool name, motor IDs and returned payloads in Events. |
| 2026-12-15 | M3 · Successful lookup | [M01 evidence](docs/testing.md#tool-call-check) matched the demo and final answer. All five Python tests passed again. | M99 final text matches, but the tool event remains unverified. | Inspect the M99 response and confirm that no readings were returned. |
| 2026-12-15 | M3 · Complete | [M99 rejection](docs/testing.md#tool-call-check) matched the direct Python result and the final reply. All five tests passed again. | Local ADK package files still need review before publication. | Sync the entry point, then begin M4 with input validation. |
| 2026-12-15 | M3 · Entry point | Reviewed the published ADK configuration and verified [tool registration](tests/test_agent.py). Six offline tests passed in a fresh environment. | No full investigation yet. | Validate both input files on the M4 branch. |
| 2026-12-15 | M4 · Input validation | [Batch loading](docs/architecture.md#input-contract) passed eight new tests. The complete suite passed 14 tests. | Duplicate and timing analysis still pending. No time measurement or scope change. | Start with Q04, a duplicate masking a gap. |
| 2026-12-15 | M4 · Quality | Operator confirmed the original 14 tests on Windows. The expanded offline suite passed 25 tests. [Q04 walkthrough](examples/quality_walkthrough.py) shows four receipts and three usable slots. | Persistence and context pending. No timing recorded. | Check D03 against the same example. |
| 2026-12-20 | M4 · Sequence detection | All 35 offline tests passed. [Five-reading exercise](examples/anomaly_walkthrough.py) starts at 10 s and meets persistence at 30 s. Q04 splits into two readings and one. | No model run or time measurement. Operating context and report validation pending. | Test the C01 operating mode boundary. |
| 2026-12-20 | M4 · Operating context | All 45 offline tests passed. [Transition walkthrough](examples/context_walkthrough.py) assigns the sample at 30 s to RUNNING. | No full run or time measurement. Report validation and storage pending. | Reject a fabricated measurement ID before writing a report. |
| 2026-12-20 | M4 · Complete offline | [Report walkthrough](examples/report_walkthrough.py) rejected S999, saved a validated draft and refused a repeat save. 58 tests passed. | Structured JSON findings only. No full investigation or time measurement. | Bind all four tools in M5 and verify isolation between runs. |
| 2026-12-21 | M5 · Integration | [Four tools](docs/architecture.md#tool-contracts) registered and tested with scripted model responses. Verified ADK Web app loading and session creation. | No live M5 call or time measurement. Check Windows output support. | Write the practice request and inspect the first live tool trajectory. |
| 2026-12-21 | M5 · Diagnostics | First practice attempt stopped in model round one with no validated report. Added [safe diagnostics](sensor_agent/diagnostics.py) and verified simulated failures through ADK. | Original cause unknown. No time measurement or successful live investigation. | Repeat the same request in a new session and check the status or receipt. |
| 2026-12-21 | M5 · Practice passed | All four tools appeared in [the successful run](docs/testing.md#evidence-record). Independent calculations matched the report and the receipt identified the same run. | The original failure remains unexplained. No full investigation or time measurement. | Prepare the private batch configuration and record versions before M6. |

For future entries record time used, time left, scope changes, tests actually run and any blocker. If the code and this page disagree, inspect the implementation and test evidence before moving the checkpoint.
