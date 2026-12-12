---
name: dlt-log-analysis
description: "AXIOM skill: extract DLT message structure, diagnostic events and recurring software behavior with record-level evidence, using only parsers actually available in the environment."
---

# AXIOM | DLT Log Analysis

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Scope

Analyze only DLT files enumerated in `log-source-manifest.json`. This is reusable system-behavior extraction (Option A), not incident triage or root-cause hypothesis generation.

## Parser preflight

1. Inspect the active environment for an installed DLT parser/viewer/exporter and record its exact version and capabilities.
2. Use only documented interfaces actually available. Do not invent Python package names, APIs, command flags, or message layouts. Do not install or download tools without explicit authorization.
3. If no compatible parser is available, retain the file inventory and mark that file `unsupported` with the blocker. Do not hand-decode arbitrary binary bytes as DLT.
4. Avoid loading full captures into memory. Process records in bounded streams/batches and checkpoint progress.

## Extract

Where the parser exposes them, preserve:

- ECU ID, APID, CTID, session ID and log channel.
- Original timestamp, timestamp type/clock domain, tick counter/resolution and synchronization metadata.
- Message counter/index, storage header, byte offset/range, message type, subtype, payload length and parser status.
- Log level, verbose/non-verbose status, argument types, message ID, decoded text and raw argument bytes reference.
- Lifecycle markers, context registration, startup/shutdown, state transition and communication events when explicitly represented.

### Decoding constraints

- Verbose DLT messages may encode typed arguments. Record each value with its original type and decoding rules.
- Non-verbose messages may require the exact matching message catalogue/generated metadata or software build. A message ID without the correct catalogue is not a decoded sentence.
- Vendor-specific payloads, custom argument types, compressed captures and unknown encodings remain opaque unless a compatible parser/definition resolves them.
- Treat numeric APID/CTID/message IDs as identifiers, not meanings. Use specification or code mappings only with a provenance-backed compatibility assessment.
- Preserve original text, escapes, units and byte order. Redact credentials/tokens and sensitive customer data from copied excerpts.

## Analyze reusable behavior

Build evidence-backed catalogues of recurring log events grouped by ECU/APID/CTID, message ID/text signature, log level and lifecycle phase. Capture observed frequency, distinct sessions/files, first/last occurrence within the supplied corpus, surrounding sequence context and co-occurrence counts where available.

Do not infer that a repeated warning is a fault or root cause. Separate raw message occurrence, parser-decoded fields, specification-enriched message meaning and analyst interpretation. A recurring sequence may be described only as an observed sequence in the supplied corpus.

## Output

Write `/.okf-work/dlt-analysis.json`, then copy it to `/provenance/dlt-analysis.json`. Include per-file parser status, tool/version, counts, time/clock metadata, event catalogue, recurring sequences, record-level evidence references, redaction counts, unsupported message classes and analysis limitations. Every event must point to the original source file ID/hash and record index/byte locator.
