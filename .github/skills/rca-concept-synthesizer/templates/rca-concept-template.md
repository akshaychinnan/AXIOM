---
type: Software Component
title: "<exact source-backed concept name>"
description: "<one sentence describing this concept>"
tags:
  - rca
  - <domain-tag>
status: draft
generated:
  by: process:axiom
  at: "<ISO-8601-datetime-with-explicit-UTC-offset>"
sources:
  - id: confluence-page-stableid
    resource: "https://<canonical-page-url>"
    title: "<Confluence page title>"
  - id: confluence-attachment-stableid
    resource: "/assets/attachments/<saved-asset-filename>"
    title: "<original attachment filename>"
  - id: document-interface-spec-sha256prefix
    resource: "/assets/documents/<saved-document-filename>"
    title: "<user-supplied document filename>"
  - id: code-file-stableid
    resource: "codebase://<root-id>/<percent-encoded-workspace-relative-path>"
    title: "<source file path>"
---

# Purpose and scope

<Exact documented purpose, ownership/boundaries, and scope. Cite each material claim.>

# Functional behavior

<Triggers, preconditions, inputs, outputs, expected behavior, exceptions, and version applicability.>

# Architecture and interactions

<Components and directed relationships. Use semantic prose around concept links. Include source diagrams and their text transcriptions when relevant.>

# Interface and data contracts

| Interface / signal / message | Direction | Contract / units | Trigger or timing | Evidence |
|---|---|---|---|---|
| DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE |

# Execution and state model

<States, transitions, guards, actions, ordering, initialization, shutdown, retry/timeout behavior. Keep documented sequences separate from statically traced implementation paths.>

# Implementation evidence (when code was supplied)

| Behavior / symbol | Implementation location | Evidence class | What the code establishes | Limitations | Evidence |
|---|---|---|---|---|---|
| DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE |

<Use exact repository-relative paths, symbol names and inclusive line ranges. State that static inspection does not prove runtime reachability or deployed configuration.>

# Configuration and constraints

| Parameter | Value/default | Allowed range | Unit | Applicability | Evidence |
|---|---|---|---|---|---|
| DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE |

# Failure modes and effects

| Trigger/condition | Affected element/state | Error/symptom | Effect/propagation | Recovery/fallback | Evidence |
|---|---|---|---|---|---|
| DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE |

# Observability and diagnostics

| Evidence type | Exact identifier/text | Meaning | Collection/location | Constraints | Evidence |
|---|---|---|---|---|---|
| DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE | DATA_UNAVAILABLE |

# Dependencies and compatibility

<Upstream/downstream components, hardware/software versions, feature flags, prerequisites, and compatibility boundaries.>

# RCA investigation guidance

<Only source-grounded investigation steps. State what observation supports or refutes each documented condition. Do not present a speculative causal chain as confirmed.>

# Implementation-versus-specification discrepancies

- <Record both implementation and specification claims with separate source references. Use IMPLEMENTATION_SPEC_DISCREPANCY where they differ; do not infer which is authoritative.>

# Limitations, conflicts, and documentation gaps

- <List documented limitations with evidence.>
- <List conflicts using `CONFLICTING_EVIDENCE` and retain both source claims.>
- <Use `DATA_UNAVAILABLE`, `NOT_RETRIEVED`, or `NOT_EXTRACTED` with the correct meaning.>

[^confluence-page-stableid]: <Page title>, section/heading/paragraph/table locator, version/date if available.
[^confluence-attachment-stableid]: <Confluence attachment filename>, page/slide/sheet/cell/figure locator.
[^document-interface-spec-sha256prefix]: <User-supplied document filename>, page/slide/sheet/cell/table/figure/heading locator.
[^code-file-stableid]: <root-relative source path>, symbol `<qualified-symbol>`, lines <start>-<end>, SHA-256 <hash>; evidence class <implementation/test_assertion/build_metadata/etc.>.
