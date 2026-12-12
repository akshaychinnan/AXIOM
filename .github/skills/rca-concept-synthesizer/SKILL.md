---
name: rca-concept-synthesizer
description: "AXIOM skill: synthesize Confluence content, user-supplied document evidence, and statically analyzed source-code evidence into atomic, source-cited OKF v0.2 concepts for software RCA, preserving implementation structure, interfaces, state, configuration, failures, dependencies, and diagnostics."
---

# AXIOM | RCA Concept Synthesizer

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Purpose

Transform normalized Confluence page content, user-supplied standalone documents, asset extractions, and read-only static codebase analysis into a coherent technical knowledge graph. Concepts must preserve the software's documented behavior and support RCA investigation; they must not be generic summaries of source pages.

## Inputs

- `/.okf-work/crawl-manifest.json` when Confluence is in scope.
- `/.okf-work/document-source-manifest.json` when standalone documents are in scope.
- `/.okf-work/codebase-source-manifest.json` and `/.okf-work/codebase-analysis.json` when codebase roots are in scope.
- `/.okf-work/asset-manifest.json` and each `extraction.json` / `extracted-content.md`.
- Original downloaded assets under `/assets/`.
- Existing concepts in the output bundle when performing an incremental update.

Do not synthesize inaccessible or unextracted content as if it were known. Maintain separate records of successfully reviewed sources and known gaps.

## Core principles

1. **Evidence before prose.** Build atomic claims from source facts first; write concept prose only after each claim has traceable evidence.
2. **Concepts are knowledge units, not page mirrors.** A source page may produce multiple concepts; multiple pages may support one concept.
3. **One concept, one coherent subject.** Split when a component, feature, interface, workflow, state machine, error condition, or configuration object has distinct behavior/ownership/lifecycle that an RCA agent may need to retrieve independently.
4. **Preserve original semantics.** Keep exact identifiers, capitalization, units, comparison operators, ranges, version applicability, preconditions, exceptions, and qualifiers.
5. **Separate documented facts from inference.** Inference is optional, explicitly labelled, justified, and cited to all premises. Do not store speculation as fact.
6. **Preserve disagreements and unknowns.** Never silently resolve conflicting values or fill undocumented details from general knowledge.
7. **Do not infer causality from correlation.** A documented symptom/metric co-occurrence does not prove a failure mechanism unless the source states the causal relationship.
8. **Keep OKF permissive.** OKF does not prescribe a fixed concept taxonomy or body schema. Use descriptive `type` strings and the sections below as an RCA profile, not as a claim that every heading is mandated by OKF.

## Step 1 — Build the source and evidence map

1. Read all successfully retrieved Confluence pages, standalone documents, codebase analysis findings, and asset extraction records. Include tables, diagrams, slide notes, spreadsheet formulas, embedded objects, tests, build metadata, schemas, and unresolved-item lists.
2. Create a source registry keyed by stable IDs:
   - Confluence page source ID: `confluence-page-<stable-page-id>`.
   - Confluence attachment source ID: `confluence-attachment-<stable-attachment-id>`.
   - Standalone document source ID: use the deterministic `source_id` from `document-source-manifest.json`, e.g. `document-<safe-slug>-<sha256-prefix>`.
   - Embedded document/image source ID: retain its parent document ID and exact embedded-object locator; use a deterministic child ID.
   - Code source ID: use the `file_id` from `codebase-source-manifest.json`; its resource is `codebase://<root_id>/<percent-encoded-relative-path>`. Preserve the root ID, relative path, SHA-256, symbol, and inclusive line range.
   - For any source without a stable platform ID, use a deterministic slug plus a short content hash; never use a mutable title alone.
3. Each source registry entry must identify its exact URL or bundle-relative asset path, title/filename, source type/origin, stable ID, parent source when relevant, version/hash, and modification time where available. Preserve all aliases for byte-identical local files.
4. Build an evidence ledger of atomic claims. Each row should capture:
   - Claim ID.
   - Candidate concept.
   - Exact claim text or normalized fact.
   - Source ID(s).
   - Locator(s): heading/paragraph/table/figure, PDF page, slide, worksheet/cell range, or diagram node/edge.
   - Evidence class: `direct_text`, `structured_data`, `visual_observation`, `implementation`, `build_metadata`, `configuration`, `schema`, `test_assertion`, `comment_or_docstring`, `static_analysis`, or `inference`. Never collapse these classes into one generic evidence type.
   - Applicability/version/date.
   - Conflict or uncertainty notes.
5. A source may support several claims, but a claim must not lose its locator or source ID when grouped into a table.

## Code-versus-specification reconciliation (when codebase evidence exists)

Keep separate evidence tracks for (a) specified/documented behavior and (b) behavior visible in the inspected implementation. A statement such as 'the code contains a 500 ms timeout branch' is not equivalent to 'the deployed system always times out after 500 ms'. Record source version/commit only when it is actually known.

When documents and code differ, create an explicit `IMPLEMENTATION_SPEC_DISCREPANCY` or conflict record with both sources and exact locators. Do not assume the code is correct, the document is current, or the runtime matches the checked-out branch. Possible explanations (version skew, compile flags, feature flags, generated code, platform variants, stale docs) are hypotheses until evidenced.

Use these distinctions: `implementation` for source statements/definitions inspected directly; `test_assertion` for what a test asserts or simulates; `comment_or_docstring` for developer-stated intent; `build_metadata` for declared targets/dependencies/options; `configuration` for declared defaults/overrides; `schema` for a declared contract; `static_analysis` for a tool result and its scope; and `inference` for a reasoned but unproven relationship. Static inspection does not establish runtime reachability, deployed configuration, production occurrence, or causation.

## Automotive log evidence and Option A boundary

When logs are in scope, synthesize reusable system-behavior knowledge only. Suitable knowledge units include diagnostic event catalogues, signal definitions and observed behavior, network/transport behavior, recurring event sequences, ECU/service/interface relationships, and cross-format associations supported by evidence.

Keep four evidence layers distinct:

1. **Raw observation** — exact DLT record, MF4 sample/channel, or PCAP packet/frame as captured.
2. **Parser-decoded field** — value decoded by a named parser/version using documented structural rules.
3. **Specification-derived meaning** — ECU/signal/frame/service/diagnostic meaning mapped from an applicable engineering specification with a precise locator and compatibility status.
4. **Derived association/inference** — a relationship across observations, with its method, supporting evidence, time-alignment uncertainty and confidence rationale.

Engineering specifications are a mandatory input category for semantic interpretation. If no usable specification was supplied, describe only raw/structural observations and explicitly state `SEMANTIC INTERPRETATION NOT PERFORMED`; do not map numeric IDs or signal names into presumed vehicle concepts. If specs were supplied, their presence alone is insufficient: parser coverage, version/variant compatibility and exact mappings must be established. Preserve unknown, partial and mismatched mappings.

For every log-derived fact, cite the original file ID/hash and native locator: DLT message/record index and byte offset where available; MF4 group/channel/sample range and original time interval; PCAP frame/packet number and captured timestamp. Do not cite only an analysis JSON summary when the underlying log locator is available.

Do not assume timestamps from different captures share a clock. Any cross-format temporal relation must cite the explicit clock-domain mapping and uncertainty. If no defensible mapping exists, do not assert temporal ordering or co-occurrence across those captures.

Option A explicitly excludes incident-specific RCA: do not identify a first anomaly, rank suspicious events, generate candidate root-cause hypotheses, or claim causation from temporal precedence/statistical co-movement. Record repeated observations as observed in the supplied corpus and state the capture coverage.

## Step 2 — Resolve concepts and granularity

Group evidence by stable software identity, not by the page where it happened to appear. Candidate concept types may include:

- `System`, `Subsystem`, `Software Component`, `Software Feature`.
- `API Endpoint`, `Interface Contract`, `Message`, `Signal`, `Data Structure`, `Protocol`.
- `Workflow`, `Execution Flow`, `State Machine`, `Operating State`.
- `Configuration Parameter`, `Timing Constraint`, `Performance Constraint`.
- `Dependency`, `External Service`, `Hardware Dependency`.
- `Failure Mode`, `Error Condition`, `Error Code`, `Recovery Mechanism`.
- `Diagnostic Signal`, `Log Event`, `Metric`, `Trace`, `Troubleshooting Procedure`.
- For automotive log corpora: `ECU`, `Network Cluster`, `CAN Frame`, `LIN Frame`, `FlexRay Frame`, `Ethernet Service`, `SOME/IP Service`, `Measurement Signal`, `Measurement Channel`, `Diagnostic Message`, `Recurring Event Sequence`, and `Observed Signal Behavior` when actual evidence supports distinct reusable entities.

These are examples, not a closed list. OKF allows producer-defined, descriptive type names.

Create a distinct concept when at least one condition applies:

- It has a distinct identity or lifecycle and is referenced by several other concepts.
- It owns a separate interface, signal, state, configuration set, or failure domain.
- It has enough behavior/constraints/diagnostics that a downstream RCA query would benefit from targeted retrieval.
- It is a reusable system artifact with its own source, e.g. a message contract or error code catalogue.

Keep tightly coupled details together when splitting would break the causal/operational explanation. Avoid both monolithic system documents and one-file-per-sentence fragmentation.

Use deterministic, stable slugs (lowercase, hyphenated). Prefer stable IDs over title-derived paths where practical. Preserve prior paths on incremental updates unless a rename is necessary; when renaming, update all links and record the move in `log.md`.

## Step 3 — Build component and interaction relationships

Construct a source-grounded model of:

- Ownership/boundaries: which component is responsible for a function.
- Interfaces: producer/consumer, initiation direction, interface name, protocol, schema, message/signal, and data contract.
- Execution: trigger, preconditions, sequence, timeouts, retries, ordering, synchronization, and expected response.
- State: states, transitions, transition triggers/guards, actions, terminal/degraded states, and reset/recovery paths.
- Dependencies: upstream/downstream components, hardware, services, configuration, and environmental dependencies.
- Fault propagation: documented initiating condition -> affected component/state -> observable symptom/effect -> recovery/fallback.

For every relationship, state its type in surrounding prose (for example, “publishes to”, “calls”, “depends on”, “is configured by”, “transitions to”, “reports via”). A Markdown link represents an edge; it does not encode an edge type by itself.

Do not infer network protocols, port numbers, function names, signal directions, threading models, or ownership from nearby labels or generic architecture conventions.

## Step 4 — Create the concepts

Use [the RCA concept template](./templates/rca-concept-template.md) as a starting point, adapting sections to the concept type. Do not force irrelevant sections into every concept. For important expected diagnostic categories that are absent from the reviewed source set, state `DATA_UNAVAILABLE` with a short reason.

### Required frontmatter profile

OKF v0.2 requires only a non-empty string `type` for concept conformance. For this generated RCA bundle, also emit the following fields whenever applicable:

```yaml
---
type: Software Component
title: "<exact display name>"
description: "<one sentence describing this concept>"
tags:
  - rca
  - <domain-tag>
status: draft
generated:
  by: process:axiom
  at: "<ISO 8601 datetime with explicit UTC offset>"
sources:
  - id: confluence-page-<stable-id>
    resource: "https://<canonical-confluence-page-url>"
    title: "<page title>"
  - id: confluence-attachment-<stable-id>
    resource: "/assets/<stored-file-name>"
    title: "<attachment filename>"
  - id: document-<safe-slug>-<hash-prefix>
    resource: "/assets/documents/<stored-file-name>"
    title: "<user-supplied document filename>"
---
```

Rules:

- `type` must be one descriptive YAML string, never a YAML list or a pipe-delimited pseudo-enum.
- `generated.by` must follow the OKF actor convention. `process:axiom` is the AXIOM pipeline actor; an agent may use `<producer>/<version>` if the actual agent identity/version is known.
- `generated.at` must be an ISO 8601 datetime with an explicit UTC offset (prefer UTC `Z`). Do not invent a timestamp or put a date-only value there.
- `sources` entries must have `resource`; add stable `id` values for every source used in body footnotes. Use a page URL, bundle-relative path to a saved document snapshot, or `codebase://<root_id>/<percent-encoded-relative-path>` for code. Code resources must map to file IDs/hashes in `/provenance/codebase-source-manifest.json`; cite exact inclusive line ranges and symbol names in the footnote definitions. `sources[].last_modified` may be added only when the source modification instant is known.
- `status: draft` is the correct initial state for machine-generated, not-human-reviewed concepts. Change it to `stable` only after the defined review process has actually been completed. Use `deprecated` for superseded concepts retained for references.
- Do not add `verified` unless the verification event actually occurred. Do not mistake structural validation for factual verification.
- `resource` at concept level is optional and should identify the underlying asset only when the concept describes a specific resource. Most synthesized feature/component concepts should use `sources` and omit a misleading single `resource`.
- Do not add unsupported credibility fields, source-author identities, usage counts, or modification times.

### Claim-level citations

Use OKF v0.2 keyed Markdown footnotes. Every important technical fact must cite the source(s) that support it:

```markdown
The service retries the request twice after a connection timeout.[^confluence-page-12345]

The timeout applies only during initialization.[^confluence-attachment-67890]

[^confluence-page-12345]: Confluence page “Service Retry Behavior”, section “Connection Failure”.
[^confluence-attachment-67890]: Interface Specification.pdf, page 14, table “Startup Parameters”.

A source-code claim may be cited like this:

```markdown
The `initializeSensor()` implementation checks the readiness flag before enabling the processing path.[^code-file-a1b2c3]

[^code-file-a1b2c3]: `src/sensors/manager.cpp`, symbol `SensorManager::initializeSensor`, lines 118-146, SHA-256 `<manifest hash>`; evidence class `implementation`.
```

The claim must be scoped to what those lines establish. Do not rewrite it as a guarantee that the path is reached in a deployed runtime unless reachability/deployment evidence independently supports that statement.
```

The footnote label must exactly match a `sources[].id` in the concept frontmatter. Do not use a positional citation such as `sources[0]`. When several sources support a claim, cite all of them. Do not cite a source for a claim it does not actually support.

For a table, cite each row or group only when the same cited source covers the facts in that row/group. If not, put a source-footnote column in the table.

### Recommended concept body sections

Adapt to the subject; include only relevant headings, but cover the following diagnostic dimensions across the knowledge base:

1. **Purpose and scope** — exact function, owner/boundary, what is in/out of scope.
2. **Functional behavior** — triggers, preconditions, inputs, outputs, normal behavior, exceptions.
3. **Architecture and interactions** — components, interfaces, directed data/control flow, dependencies, sequence diagrams.
4. **Interface and data contracts** — APIs, signals, events, messages, data structures, schemas, protocol details, units, compatibility/version constraints.
5. **Execution and state model** — state names, transitions, guards, actions, time ordering, initialization/shutdown behavior.
6. **Configuration and constraints** — parameter, value/default, allowed range, unit, applicability, dynamic/static nature, source.
7. **Failure modes and effects** — trigger/condition, affected component/state, error code, expected vs observed symptom, propagation, recovery/fallback.
8. **Observability and diagnostics** — exact log text/ID, metric, trace, signal, event, counter, sampling/collection constraints, where/how to inspect.
9. **Dependencies and compatibility** — upstream/downstream dependencies, hardware/OS/software versions, feature flags, prerequisites.
10. **RCA investigation guidance** — source-grounded diagnostic sequence, discriminating observations, known false positives, and what evidence would confirm/refute a documented failure hypothesis.
11. **Limitations and unresolved questions** — explicit limitations, conflicting claims, and documentation gaps.

The exact heading names are a producer convention, not an OKF conformance requirement.

## Step 5 — Model limitations, unknowns, and conflicts

Use explicit labels:

- `DATA_UNAVAILABLE` — the available and successfully reviewed source set does not state the detail.
- `NOT_RETRIEVED` — a potentially relevant page/attachment could not be accessed.
- `NOT_EXTRACTED` — a retrieved asset contains potentially relevant content that the available parser/vision tooling could not extract or inspect.
- `CONFLICTING_EVIDENCE` — two or more accessible sources state incompatible values or behavior.

For conflict records, capture:

| Field | Required detail |
|---|---|
| Subject | Exact parameter/behavior/contract in dispute |
| Claim A | Exact value/statement and source ID/locator/version |
| Claim B | Exact value/statement and source ID/locator/version |
| Context | Product/version/configuration/time applicability |
| Resolution | Resolved only if a source explicitly supersedes or narrows the other; otherwise unresolved |

Do not automatically prefer a source solely because its `last_modified` date is newer, because it is a PDF/official-looking document, or because it was found in Confluence rather than a supplied folder. Do not blend inconsistent values into a range unless the source explicitly describes a range.

## Step 6 — Preserve diagrams and document evidence

- Embed the original saved image/diagram in the most relevant concept with a bundle-root-relative path, e.g. `![Initialization sequence](/assets/diagram-123.png)`.
- Include a structured transcription with nodes, directed edges, exact labels, boundaries, and ambiguity notes.
- For PDF/PPT/Word/Excel-derived facts, mention the exact page, slide, sheet and cell/table/figure locator next to the claim.
- Do not paste large unfiltered document dumps into a concept. Extract the relevant evidence and retain the original source asset and extraction output.

## Step 7 — Avoid duplicate and low-value concepts

- Merge identical concepts discovered via duplicate URLs/attachments while retaining every relevant source reference.
- Separate product variants, software versions, hardware variants, and configurations when their behavior differs.
- Do not create a concept from a mere mention without enough evidence to describe it.
- Do not create a generic “known issues” concept that repeats limitations already documented in component concepts; create a dedicated error/failure concept when it is an independently retrievable RCA entity.
- Do not remove a concept because its current source is unavailable; preserve it with lifecycle/provenance context if it remains relevant, and mark the source gap.

## Step 8 — Handoff to graph assembly

Before Skill 4 begins:

- Every concept has a stable path, descriptive type, title, short description, status, generated metadata, and source records where applicable.
- Every material behavior/configuration/interface/failure/diagnostic claim has valid source-ID footnotes.
- No citation ID is positional or detached from the corresponding `sources` entry.
- Direct facts and inferences are distinguishable.
- Conflicts and missing data are explicit.
- Relevant diagram/document evidence is embedded or linked and retains source locators.
- Cross-component relationships are expressed with semantic prose and links where resolution is unambiguous.
- No unsupported numeric or technical values have been added.

Do not create root or directory indexes in this skill; Skill 4 owns graph assembly and validation.
