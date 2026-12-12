---
name: log-correlation-analysis
description: "AXIOM skill: correlate reusable DLT, MF4 and PCAP behavior with engineering specifications and software evidence using explicit clock mappings, provenance and uncertainty."
---

# AXIOM | Cross-Format Log Correlation

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Purpose and boundary

Build a reusable, evidence-backed model of system behavior from DLT, MF4/MDF and PCAP/PCAPNG. This is Option A: describe system behavior, observed event patterns, signal behavior, network behavior and supported cross-format associations. Do not perform incident-specific fault isolation, rank suspicious events, infer a first anomaly, or generate candidate root causes.

## Clock-domain gate — mandatory

Before any time-based cross-format join, create `timestamp-alignment.json` with one record per capture clock domain:

- Source file IDs and originating format.
- Timestamp representation (UTC/wall clock, local time, epoch, relative time, monotonic ticks, MDF master time, packet capture clock, DLT ECU ticks, etc.).
- Time zone, epoch, tick frequency/resolution, wrap/reset behavior and timestamp precision when known.
- Mapping method and evidence (shared synchronization message, trigger edge, PTP/GPTP/NTP metadata, common externally timestamped event, recording-tool synchronization metadata).
- Estimated offset/drift and uncertainty bounds over the interval, including valid-from/valid-to.
- Validation method, residuals, rejected anchors and known discontinuities.

Never assume timestamps from different files are directly comparable. Never silently convert a monotonic/tick clock to UTC. If a defensible mapping is unavailable, preserve each clock domain independently and do not assert temporal order/correlation across them. A filename date or close-looking timestamps are not synchronization evidence.

## Correlation methods

Use only validated, explicit mappings. For each relationship record:

- Stable correlation ID and relationship type (`same_event`, `precedes`, `co_occurs`, `associated_with`, `repeats_with`, `maps_to_specification`, etc.).
- Source IDs and exact DLT record, MF4 group/channel/sample/time window, and PCAP packet/frame locators.
- Time interval, matching keys, clock-domain mapping, alignment uncertainty and parser/decoding coverage.
- Method, parameters, supporting observations, counter-evidence and confidence rationale.
- Whether the relation is direct protocol identity, exact identifier mapping, validated time association, statistical co-movement, or analyst inference.

Use ECU IDs/APID/CTID, channel or signal identifiers, CAN IDs, frame/service/method IDs, addresses, and message identifiers only when source definitions establish that they refer to the same entity. Avoid fuzzy name joins unless explicitly labelled as candidates and never use them as confirmed mappings.

## Confidence and evidence

- `high`: exact stable identifier or explicit specification relationship, valid clock alignment where time is involved, and direct supporting records.
- `medium`: multiple consistent observations with a documented but indirect mapping and quantified uncertainty.
- `low`: exploratory pattern or incomplete mapping; retain as a candidate observation, not an established system relationship.

Confidence is about the strength of the association, not the probability of a root cause. Temporal precedence is not causation. Statistical correlation is not causation. A clock alignment with uncertainty must never imply finer timing precision than its uncertainty bound.

## Option A outputs

Produce reusable concepts for recurring event sequences, signal behavior, network behavior, interface/message mappings, and cross-format associations. Maintain separate collections for raw observations, specification-derived definitions, and derived associations. Do not make one log session's transient anomaly a general system fact without recurrence/coverage context.

Write `/.okf-work/log-correlation-manifest.json` and `/.okf-work/timestamp-alignment.json`, then copy both to `/provenance/`. Every relationship must retain all source locators, match method, clock mapping and limitation. Record when a relationship was not evaluated because the clock domain or semantic identity could not be aligned.
