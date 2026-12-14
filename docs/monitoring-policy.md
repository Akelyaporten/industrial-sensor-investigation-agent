# Monitoring policy for the synthetic vibration study

[Project checkpoint](../PROJECT_ROADMAP.md#current-checkpoint) · [Data contract](architecture.md#input-contract) · [Test plan](testing.md#verification-matrix)

**P0 · Learning exercise.** The selected scope is vibration only, with a threshold of ≥5.0 mm/s RMS and three consecutive samples spaced 10 seconds apart. The rules below were adopted on 2026-12-14 for the first simulation. Keep the [P0 JSON settings](../examples/monitoring-policy.json) with the two batch inputs.

## Engineering basis and limits

The exercise uses practices from industrial monitoring and message processing. The numerical settings and dispositions are local design choices. No equipment rating, alarm certification or conformity assessment follows from these examples.

| Practice | Reference | What the exercise chooses |
|---|---|---|
| Evaluate vibration in its operating context | [ISO 20816-1](https://www.iso.org/standard/89921.html) and [ISO 20816-3](https://www.iso.org/standard/89922.html) discuss machine-specific criteria and steady operation. | Separate startup from running. Keep startup excursions visible and withhold a diagnosis. |
| Separate source and receipt times | OPC UA distinguishes [source timestamps](https://reference.opcfoundation.org/specs/OPC-10000-4/7.11.3) and [server timestamps](https://reference.opcfoundation.org/specs/OPC-10000-4/7.11.4). | The exercise uses measurement and receipt time with a delay flag above one sampling period, assuming comparable clocks. |
| Track data quality | [OPC UA aggregate quality](https://reference.opcfoundation.org/specs/OPC-10000-13/5.4.3.34) accounts for bad or absent data. | On this strictly periodic feed, a missing slot interrupts the evidence for persistence. The actual vibration during that gap is unknown. |
| Recognize repeated messages | [Message ID deduplication](https://learn.microsoft.com/en-us/azure/service-bus-messaging/duplicate-detection) is one implementation example. | Count equivalent copies once and flag conflicting values instead of silently choosing one. |

Three readings at 0, 10 and 20 seconds cover two sample intervals. They establish three elevated observations over a 20-second span. They cannot establish an uninterrupted 20-second exceedance between samples. A ten-second reporting interval is distinct from the rate at which a sensor samples a raw vibration waveform.

## Practice decision

In this simulation, the reviewer decides which intervals to examine first, which to keep as observations and which need better evidence. A finding describes measured vibration and log coverage. It cannot establish the cause of an excursion or certify equipment condition.

## Evidence allowed in an investigation

Use the approved versions of `measurements.json`, `operating_log.json` and the monitoring policy. Each investigation uses one fixed batch and one policy version. Keep the data generator, private answer key, earlier reports and review notes outside the agent's inputs. The generator reveals how examples were constructed and would bias the investigation.

## Decide whether a sequence qualifies

| Parameter | Practice rule |
|---|---|
| Signal | RMS vibration velocity in mm/s, evaluated separately for each motor |
| Observation window | Use the batch's UTC start time and exclusive end. The example spans ten minutes. |
| Sampling grid | One expected reading every 10 seconds, anchored to the batch start |
| Elevated sample | A valid reading at or above 5.0 mm/s RMS |
| Persistence | At least three consecutive, unique elevated samples on the same motor's grid |
| Window boundaries | Report the first and last elevated sample times. Three adjacent samples span 20 seconds between observations. |
| Breaks | A below-threshold value, missing slot or unresolved slot conflict ends a sequence. Do not interpolate. |
| Grouping | Count a continuous run once, even if it contains several qualifying triples. Close an open run at the batch boundary. |

### Timing and identity

1. Preserve arrival order to check transport quality. A delay is excessive when receipt time minus measurement time **exceeds** 10 seconds. An event is out of order if its measurement time precedes the latest measurement time already received for that motor. Track both flags separately.
2. Identify an event by motor and event ID. Count repeated copies of the same timestamp and value once, keeping the earliest receipt for the canonical sample. Report the repeat. Quarantine differing payloads under the same identity and flag competing identities at one slot.
3. Reject invalid timestamps, non-finite or negative RMS values, unknown motors and off-grid readings as quality issues. Do not round them into slots. If the grid itself is invalid, stop with an input error.
4. Sort valid unique samples by measurement time before grouping. Include a late reading present in the frozen batch. A packet that arrived late can fill a slot. A missing packet cannot.
5. Reconcile expected slots, occupied valid slots and missing or unresolved slots for each motor. Report raw receipt counts separately.

## Choose a disposition

Look up the operating mode for each qualifying sample at its measurement time. An operating interval includes its start and excludes its end. Check coverage before interpreting modes.

| Evidence | Disposition | What the reviewer needs |
|---|---|---|
| Fewer than three consecutive elevated readings | Short observation | Peak, times and why persistence was not reached |
| Qualifying sequence with missing, unknown or overlapping mode coverage | Verify context | Exact affected samples and any conflicting log entries |
| Qualifying sequence entirely in RUNNING | Engineering review | Peak, sample count and supporting operating intervals |
| Qualifying sequence entirely in STARTUP | Startup observation | Retain the event and identify the startup interval. Do not infer that it is harmless. |
| Qualifying sequence spanning STARTUP and RUNNING with complete coverage | Review transition | Identify the mode change and show samples on each side. Do not discard the running portion. |

Quality issues remain visible regardless of disposition. A missing operating log leaves the numerical result intact and the interpretation unresolved. A missing measurements file prevents a complete investigation.

## Worked examples for review

These small development examples are independent of the private evaluation batch. Each row describes a different motor over the same four scheduled slots. Assume RUNNING throughout unless indicated. Values are in mm/s RMS. A dash marks a missing reading.

| Case | 0 s | 10 s | 20 s | 30 s | Expected under P0 |
|---|---:|---:|---:|---:|---|
| Brief peak | 4.7 | 6.4 | 4.8 | 4.6 | One elevated sample, short observation |
| At the boundary | 5.0 | 5.2 | 5.1 | 4.8 | Three elevated samples, engineering review from 0 to 20 s |
| Genuine gap | 5.1 | 5.2 | — | 5.3 | Two samples then one, report the gap |
| Delayed receipt | 5.1 | 5.2 | 5.3 | 4.8 | The 10 s reading arrives at 31 s after the 20 s reading. Flag both timing issues and retain the three-sample sequence. |
| Incomplete log | 5.1 | 5.2 | 5.3 | 4.8 | Mode unknown at 10 s. Retain the candidate and verify context. |

## Owner review

The reviewer correctly classified a single peak, a qualifying three-sample sequence and two short sequences separated by a missing sample. The elapsed time calculation also passed. The P0 rules are frozen for the simulation. Record changes under a new policy ID in the [roadmap](../PROJECT_ROADMAP.md). Keep private evaluation notes separate from this document.
