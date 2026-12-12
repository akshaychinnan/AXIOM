---
name: mf4-measurement-analysis
description: "AXIOM skill: analyze MF4/MDF measurement metadata and signal behavior in bounded chunks, preserving units, conversions, channel groups, sample ranges and original time domains."
---

# AXIOM | MF4 / MDF Measurement Analysis

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Scope and tooling

Analyze only MF4/MDF files enumerated in `log-source-manifest.json`. Prefer an already installed compatible ASAM MDF parser (for example, `asammdf`) and record its exact version. Inspect that installed version's API before use. Do not install dependencies, assume a particular API version, or load the whole recording into memory.

If no compatible parser is available, mark the file unsupported/partially analyzed and retain the reason. Do not reinterpret binary contents as CSV or raw samples.

## Preserve measurement identity

For every measurement file and channel/group, capture when present:

- File ID/hash, MDF version, start time, time source, author/producer metadata and comments.
- Channel group index/name, acquisition source, source ECU/device, channel name and unique channel identity.
- Data type, raw/physical status, unit, conversion formula/metadata, sample rate or time base, master channel/time channel and synchronization details.
- Sample count, invalidation bits, attachment/axis metadata, channel dependencies and group relationships.
- Exact source locator: group index, channel index/name, sample index range and original timestamp interval.

A channel name is not proof of a semantic definition. Apply A2L/ARXML/DBC/FIBEX mappings only after engineering-specification discovery has established the source mapping and compatibility state.

## Bounded analysis

- Iterate channels and samples in fragments/chunks using the parser's documented streaming or partial-read facilities.
- Do not materialize every signal into a single dataframe or NumPy array for large files. Bound chunks by sample count or time interval; record chunk size and parser configuration.
- Preserve raw values and physical values as separate fields when both are available. Never apply a conversion twice.
- Preserve exact units and conversion references. Do not infer units from channel names.
- Record NaN/invalid samples, discontinuities, missing intervals and time-base resets separately from genuine measured zeroes.

## Reusable signal behavior

For each relevant signal compute, where valid and useful: sample count, duration, min/max/mean/median, standard deviation, quantiles, distinct-value count, observed step size, update interval distribution, missing/invalid fraction, and value range. Record the statistic method and any down-sampling/filtering.

Identify repeated states/transitions, threshold crossings only when a threshold is specified by an applicable engineering source, plateaus, saturation, rate-of-change patterns and recurring co-movement with other signals. Without a specified threshold, label statistical outliers as exploratory observations, not specification violations.

Keep correlation descriptive: state which signals co-vary and over which verified time interval. Do not claim physical causality or a failure mechanism from correlation alone.

## Output

Write `/.okf-work/mf4-analysis.json`, then copy it to `/provenance/mf4-analysis.json`. Include parser/version, per-file and per-channel status, group/channel catalogue, units/conversions, clock domains, chunking metadata, summary statistics, state/transition observations, missing-data analysis, specification mapping evidence, exact sample/time locators, and coverage gaps. Keep large arrays and raw samples external; link to bounded sample windows or derived compact tables only when necessary.
