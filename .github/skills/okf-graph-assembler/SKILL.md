---
name: okf-graph-assembler
description: "AXIOM skill: assemble and validate an evidence-backed OKF v0.2 knowledge bundle. Generate progressive-disclosure indexes, semantic concept links, provenance manifests, update history, and separate conformance from strict RCA quality checks."
---

# AXIOM | OKF Graph Assembler and Validator

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Purpose

As an AXIOM subskill, turn the synthesized concepts and source assets into a coherent, navigable Open Knowledge Format (OKF) v0.2 bundle. Validate the actual OKF requirements separately from the additional quality profile used by this RCA pipeline.

## Inputs

- Synthesized concept Markdown files and saved assets.
- `/.okf-work/crawl-manifest.json` when Confluence is in scope.
- `/.okf-work/document-source-manifest.json` when local documents are in scope.
- `/.okf-work/codebase-source-manifest.json` and `/.okf-work/codebase-analysis.json` when codebase roots are in scope.
- `/.okf-work/log-source-manifest.json` and `/.okf-work/engineering-specification-manifest.json` when logs are in scope; the specification manifest is required even when it records `not_provided`.
- `/.okf-work/dlt-analysis.json`, `/.okf-work/mf4-analysis.json`, and/or `/.okf-work/pcap-analysis.json` for the formats actually present.
- `/.okf-work/asset-manifest.json`.
- Concept source metadata, evidence footnotes, and graph relationships.
- Any existing bundle indexes/logs from a previous run.

## Step 1 — Inspect and normalize the bundle tree

Use a domain-driven structure that supports progressive disclosure. A recommended shape is:

```text
<bundle-root>/
  index.md
  log.md
  concepts/
    system/
      index.md
      <system-concept>.md
    components/
      index.md
      <component>.md
    features/
      index.md
      <feature>.md
    interfaces/
      index.md
      <interface>.md
    workflows/
      index.md
      <workflow>.md
    state-machines/
      index.md
      <state-machine>.md
    configurations/
      index.md
      <parameter-set>.md
    failures/
      index.md
      <failure-mode>.md
    diagnostics/
      index.md
      <diagnostic>.md
    dependencies/
      index.md
      <dependency>.md
    limitations/
      index.md
      <constraint>.md
  assets/
    diagrams/
    images/
    documents/
  provenance/
    axiom-manifest.json            # AXIOM generator identity and output-format metadata
    crawl-manifest.json              # only when Confluence is in scope
    document-source-manifest.json    # only when local documents are in scope
    codebase-source-manifest.json    # only when codebase roots are in scope
    codebase-analysis.json           # only when codebase roots are in scope
    log-source-manifest.json         # only when log roots are in scope
    engineering-specification-manifest.json # mandatory for log mode; may record not_provided
    dlt-analysis.json                # when DLT files are present
    mf4-analysis.json                # when MF4/MDF files are present
    pcap-analysis.json               # when PCAP/PCAPNG files are present
    timestamp-alignment.json         # when clock domains are assessed
    log-correlation-manifest.json    # when log correlations are attempted
    log-analysis-summary.json        # when log roots are in scope
    extraction-manifest.json
    source-inventory.json
    ingestion-report.json
```

This is a suggested organization, not an OKF-mandated taxonomy. Avoid creating empty directories. Use a flat `/concepts/` layout when that is materially easier for the corpus.

## AXIOM identity and provenance metadata

Every newly generated AXIOM bundle must include `provenance/axiom-manifest.json`, conforming to `references/axiom-manifest.schema.json`. Populate the actual generation timestamp, selected source modes, output directory name, AXIOM product identity and OKF v0.2 format identity. Do not invent a product release/version; the manifest schema does not require one.

The bundle-root `index.md` body must identify AXIOM as the generator and Open Knowledge Format (OKF) v0.2 as the output format. The top level of `provenance/ingestion-report.json` must include `generated_by: "AXIOM"` and `knowledge_format: {"name": "Open Knowledge Format", "abbreviation": "OKF", "version": "0.2"}`; the AXIOM manifest remains the canonical product/generator record. Keep root index frontmatter limited to `okf_version: "0.2"`. New concept frontmatter uses `generated.by: process:axiom`. Preserve existing internal identifiers and paths (`okf-graph-assembler`, `.okf-work`) for compatibility.

Important OKF rules:

- `index.md` and `log.md` are reserved filenames at any directory level; never use them as concept filenames.
- Every other `.md` file in the bundle is a concept and must have parseable YAML frontmatter with a non-empty string `type` to meet OKF v0.2 conformance.
- Only the bundle-root `index.md` may carry frontmatter, and only to declare the target OKF version. Nested `index.md` files have no frontmatter.
- `log.md` is a date-grouped update history, newest first; it is not a concept document.
- OKF does not require a fixed concept type vocabulary, body schema, `status`, `generated`, `sources`, or index presence. This pipeline uses a stronger profile for RCA quality, but do not call those optional profile rules mandatory OKF rules.

## Step 2 — Resolve the concept graph

1. Read all concept frontmatter and bodies; build a canonical mapping of concept IDs, paths, titles, aliases, component IDs, and types.
2. Resolve links only when the target concept identity is unambiguous.
3. Preserve a link's meaning in the surrounding prose. Use relationship wording such as:
   - `calls` / `is called by`
   - `publishes to` / `subscribes to`
   - `depends on` / `is required by`
   - `provides data to` / `consumes data from`
   - `configured by`
   - `transitions to`
   - `reports through`
4. Do not mechanically convert every matching word into a link. A link asserts a relationship; false entity matches create misleading graph edges.
5. Prefer stable OKF bundle-root-relative Markdown paths beginning with `/`, e.g. `[Sensor Manager](/concepts/components/sensor-manager.md)`. Relative Markdown links are also valid. The validator resolves both forms.
6. Link relevant original diagrams/documents with standard Markdown image/file links. Confirm every local asset target exists. Do not duplicate large binaries merely to simplify linking.
7. Create reciprocal links only when they add useful navigation and the reverse relationship is clear; do not manufacture symmetry for directional dependencies.

## Step 3 — Build indexes

### Root index

Create or update `<bundle-root>/index.md` with exactly the OKF version declaration in YAML frontmatter:

```markdown
---
okf_version: "0.2"
---

# <System Name> — RCA Knowledge Base

## System overview
- [System Overview](/concepts/system/system-overview.md) - <description>

## Components and features
- [Component A](/concepts/components/component-a.md) - <description>

## Interfaces and execution flows
- [Interface A](/concepts/interfaces/interface-a.md) - <description>

## Failure modes and diagnostics
- [Failure Mode A](/concepts/failures/failure-mode-a.md) - <description>
```

Do not add `title`, `generated`, `sources`, or custom frontmatter to `index.md`. The version declaration is the only frontmatter permitted on the root index by this package profile.

### Directory indexes

Create `index.md` files for populated directories to help an RCA agent discover concepts without opening every file. Nested indexes have no YAML frontmatter. Use headings to group concepts and links with short descriptions taken from each concept's `title` and `description`.

Do not create empty index directories or entries. Indexes are navigation aids; concepts remain the source of truth.

## Step 4 — Preserve provenance and run records

Copy the final, updated manifests to `/provenance/`:

- `crawl-manifest.json` — present when Confluence is in scope; discovered pages, page/attachment IDs, URL inventory, pagination completion, scope, retrieval status, versions, and errors.
- `document-source-manifest.json` — present when standalone local files/folders are in scope; declared roots, discovered files, hashes, snapshots, duplicates/aliases, local/external links, scope exclusions, and discovery outcomes.
- `codebase-source-manifest.json` — present when source-code roots are in scope; root IDs, file IDs, root-relative paths, hashes, project markers, exclusions, sensitive-skipped candidates, and enumeration status. Do not persist absolute machine-specific paths or secret material.
- `codebase-analysis.json` — present when codebase roots are in scope; static component/module/symbol/interface/flow/dependency/configuration/failure/observability/test analysis, exact code locators, evidence classes, and coverage gaps.
- `log-source-manifest.json` — present when logs are in scope; log roots/files, hashes, formats, status, aliases, enumeration completeness, exclusions, limits, and capture metadata. Never persist absolute local paths.
- `engineering-specification-manifest.json` — mandatory when logs are in scope, including when no specification root was supplied. Preserve specification roots/files, format/parser coverage, version/variant compatibility, verified and unresolved mappings, and semantic interpretation status.
- `dlt-analysis.json`, `mf4-analysis.json`, `pcap-analysis.json` — present for each log format actually discovered; preserve parser/version, per-file outcomes, native record/channel/sample/packet locators, original timestamps, and limitations.
- `timestamp-alignment.json` and `log-correlation-manifest.json` — present when clock domains are assessed/correlations attempted; preserve mapping evidence, offset/drift, uncertainty, valid intervals, method, match keys, and source locators. Never manufacture clock alignment.
- `log-analysis-summary.json` — present when logs are in scope; records format coverage, semantic interpretation status, warning, clock domains, recurring behavior, correlations, and limitations.
- `extraction-manifest.json` — all acquired source assets (Confluence and/or local), source kind, download/copy/hash/type, parser, extracted/partial/unsupported status, coverage, and source locators.
- `source-inventory.json` — stable source IDs, canonical resource URLs/local asset paths, titles, source type/origin, version/hash, modification time, aliases, and parent source relationship.
- `ingestion-report.json` — run ID/time, `source_modes` subset of `confluence`, `documents`, `codebase`, `logs`, scope, stage counters, validation results, unresolved blockers, semantic interpretation status/warning, specification compatibility, clock alignment coverage, and output paths. Use `source_mode: mixed` when more than one primary source type is present.

Do not save credentials, tokens, signed URLs, cookies, or secret-bearing headers in these files.

Do not delete source files under `/assets/` if a concept references them. Keep extraction caches in `/.okf-work/` only until the final bundle and manifests have passed validation. Then remove disposable caches, not the durable `/provenance/` records or source assets.

## Step 5 — Maintain `log.md`

Create/update the root `log.md` using newest-first ISO date headings:

```markdown
# Knowledge Base Update Log

## YYYY-MM-DD
- **Creation**: Created the initial OKF RCA knowledge bundle from <root page title>.
- **Coverage**: Discovered <N> pages, <D> standalone documents, and <M> attachment/embedded candidates; extracted <K> assets.
- **Concepts**: Created or updated <C> concepts.
- **Validation**: OKF conformance <result>; RCA quality profile <result>.
- **Gaps**: <unresolved access/extraction/conflict/review items, or `None recorded`>.
```

For later runs, prepend a new date group and preserve previous entries. Do not invent a date or claim complete coverage when pagination or any relevant asset stage remains partial.

## Step 6 — Validate

Run the packaged validator from the workspace, pointing it at the generated bundle root:

```bash
python .github/skills/okf-graph-assembler/scripts/validate_okf_bundle.py \
  --bundle "<path-to-generated-knowledge-bundle>" \
  --strict
```

The validator requires `PyYAML` and `jsonschema`. If either is unavailable, report the missing dependency and install it only through an approved environment process; do not claim strict validation passed. Do not weaken the script or suppress errors to force a green result.

Interpret results as two separate dimensions:

### OKF conformance

- Every non-reserved `.md` file has parseable YAML frontmatter.
- Every concept has a non-empty string `type`.
- Reserved `index.md` and `log.md` files follow their specified roles.
- Optional OKF fields are validated when present but are not required by OKF.

### Strict RCA quality profile

- Every concept has source provenance appropriate to the pipeline.
- Every source entry has `resource`; source IDs are unique per concept.
- Every material cited footnote resolves to a source ID.
- Internal concept and local asset links resolve.
- Generated concepts have valid `generated.by` and timezone-aware `generated.at`.
- `status` uses the OKF lifecycle values when present.
- The ingestion report records `source_modes` as the applicable subset of `confluence`, `documents`, `codebase`, and `logs`. The bundle contains every applicable discovery artifact: `crawl-manifest.json` for Confluence, `document-source-manifest.json` for standalone documents, both codebase manifests for codebase inputs, and both `log-source-manifest.json` and `engineering-specification-manifest.json` for log inputs. When log files of a format are present, the corresponding `dlt-analysis.json`, `mf4-analysis.json`, or `pcap-analysis.json` must also exist. Include common source-inventory records.
- No false verification or unsupported claims have been added.

OKF v0.2 explicitly requires consumers to tolerate missing optional metadata, unknown type values, broken cross-links, and missing indexes. Therefore report those separately: a broken internal link may fail this pipeline's strict quality profile, but it does not by itself make a bundle non-conformant with OKF.

Fix all strict-profile errors that can be resolved from available evidence. If a link points to an intentionally not-yet-authored concept, either create the concept if evidence supports it or preserve the unresolved reference and report it; do not invent a placeholder concept to make the validator pass.

Run the validator again after the final edits. Preserve its machine-readable and human-readable result in `/provenance/ingestion-report.json`.

## Step 7 — Final acceptance checklist

- [ ] Root `index.md` has `okf_version: "0.2"` and no other frontmatter fields.
- [ ] All non-reserved Markdown files have valid YAML frontmatter and a non-empty `type` string.
- [ ] Nested indexes contain no frontmatter; `log.md` is newest-first and date-grouped.
- [ ] Indexes cover all populated concept directories and link to the right concepts.
- [ ] Concept paths are stable and duplicate concepts are resolved.
- [ ] Links express meaningful relationships and local asset links resolve.
- [ ] Every material concept claim is traceable to source IDs and precise source locators, including root-relative source-code paths, file IDs/hashes, symbols, and inclusive line ranges when code is in scope.
- [ ] Implementation, build metadata, configuration, schemas, tests, comments/docstrings, static-analysis results, and inferences remain distinct evidence classes.
- [ ] Codebase analysis records per-root/module coverage, dynamic-analysis limitations, and all uninspected or excluded paths.
- [ ] Log analysis records per-file format/parser coverage, native record/channel/sample/packet locators, original timestamps and clock domains.
- [ ] Engineering-specification manifest exists whenever logs are in scope; if no usable specification was supplied, the prescribed semantic-interpretation warning is present in both index and report and no semantic mappings are claimed.
- [ ] Specification-derived mappings cite exact source locators and verified software/vehicle/ECU compatibility; unresolved or mismatched mappings remain explicit.
- [ ] Every cross-format time relationship cites a defensible clock mapping and its uncertainty; otherwise captures remain in separate time domains.
- [ ] Option A log concepts describe reusable behavior and do not contain incident-specific root-cause hypotheses.
- [ ] Documentation/implementation discrepancies are preserved explicitly rather than silently reconciled.
- [ ] Diagram transcriptions preserve nodes, relationships, direction, and ambiguity.
- [ ] Conflicting claims and missing/access/extraction gaps remain explicit.
- [ ] Provenance manifests and ingestion report are present and contain no secrets.
- [ ] No unverified concept is marked `verified` or promoted to `stable` without the defined review.
- [ ] Validator run after the final edit; conformance and strict RCA results recorded separately.
- [ ] Temporary cache cleanup happened only after validation.

## Final report to the user

State:

- Bundle output path.
- Source mode (`confluence`, `documents`, `codebase`, `logs`, or `mixed`).
- Number of pages discovered/fetched/inaccessible/out of scope, when Confluence is in scope.
- Number of standalone documents discovered/copied/duplicate/unsupported/inaccessible, when document mode is in scope.
- Number of codebase roots/projects/modules and source files enumerated/analyzed/partially analyzed/excluded/uninspected, when codebase mode is in scope.
- Number of DLT/MF4/MDF/PCAP/PCAPNG files discovered, analyzed, partially analyzed, unsupported, failed or inaccessible; include parser/version coverage and original evidence locator coverage.
- Engineering-specification candidate counts, supported parser coverage, verified/unresolved/mismatched mappings, and semantic interpretation status. When no usable specifications were supplied, show the warning and state that semantic interpretation was not performed.
- Clock domains aligned/un-aligned and uncertainty ranges for all correlations.
- Number of attachment/document/embedded asset candidates downloaded or copied, extracted, partial, unsupported, or failed.
- Number of concepts created/updated.
- OKF conformance result.
- Strict RCA quality result.
- Unresolved conflicts, blockers, and items needing human review.

Use `complete` only when all in-scope items and acceptance criteria pass. Otherwise use `partially complete` and describe exactly what remains.
