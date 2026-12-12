---
name: multimodal-asset-extractor
description: "AXIOM skill: extract Confluence attachments and user-supplied local documents/images (PDF, XPS, PowerPoint, Word, Excel, and other formats) into traceable evidence for OKF software RCA knowledge bases."
---

# AXIOM | Multimodal and Document Asset Extractor

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Purpose

Convert every in-scope Confluence attachment, user-supplied local document, and safely extractable document/diagram asset discovered inside a supplied codebase into auditable, text-searchable technical evidence. This skill supports Confluence-only, documents-only, codebase-only (for repository documentation/assets), and mixed-source runs. Ordinary source-code files are handled by `codebase-discovery`, not by this extractor. A successful download or file copy is not a successful extraction. Every item must receive a final per-asset status and, when extracted, one or more precise source locators.

## Inputs and outputs

Input (depending on run mode):
- `/.okf-work/crawl-manifest.json` from `confluence-discovery`, when Confluence is in scope.
- `/.okf-work/document-source-manifest.json` from `local-document-discovery`, when standalone user-supplied files/folders are in scope.
- `/.okf-work/codebase-source-manifest.json` from `codebase-discovery`, only to locate repository documentation, diagrams, images, PDFs, Office files, and other non-source-code technical assets.
- The effective scope and security policy recorded in the applicable manifest.

Output:
- Original binary files under `/assets/` (Confluence attachments and local document/diagram snapshots; do not copy an entire source-code repository).
- Structured extracted text/metadata under `/.okf-work/extractions/<asset-id>/`.
- Updated asset records and `/.okf-work/asset-manifest.json`.
- Durable final copy at `/provenance/extraction-manifest.json` after assembly.

Use the [asset extraction schema](./references/asset-extraction.schema.json) as the normalized output contract. Keep original attachments and user-supplied files unchanged; do not overwrite them with converted files or OCR output.

## Processing principles

1. **Deterministic extraction first.** Use format-aware parsers for text, tables, slide objects, formulas, notes, metadata, and hyperlinks.
2. **Render and inspect where layout carries meaning.** Use page/slide rendering and vision analysis for architecture diagrams, flowcharts, charts, screenshots, SmartArt, and scanned pages.
3. **Retain locators.** Every extracted fact must retain a page, slide, sheet/cell range, table, figure, section, or shape locator.
4. **Never guess ambiguous visuals.** If a node label, arrow head, direction, legend, unit, connector, or boundary is unreadable, mark it as unclear and preserve the uncertainty.
5. **Separate fact from interpretation.** Distinguish text literally present in the file from a visual interpretation or inferred relationship.
6. **Record gaps.** Unsupported formats, password-protected files, corrupted files, parser failures, missing fonts, truncated downloads, and OCR/vision limitations must be recorded, not silently omitted.
7. **Do not execute active content.** Never run Office macros, embedded executables, scripts, or active document content.

## Stage-by-step workflow

### Step 1 — Inventory and safely acquire source files

1. Read every applicable discovery manifest. Collect Confluence attachment candidates, standalone local document candidates, and codebase entries classified as documentation, diagram/image, or supported non-code technical documents. Do not reclassify ordinary source/test files as document assets.
2. For Confluence attachments, deduplicate by stable attachment ID where possible and download using the actual approved connector/API contract. Validate the target host and redirects; do not persist temporary signed/authentication URLs.
3. For user-supplied local documents and in-scope document assets inside codebase roots, use the actual workspace/file tools to copy the original bytes into the output bundle. Never move, rename, modify, or delete the user's original. Verify the copied SHA-256 equals the input SHA-256.
4. For conversation attachments, process only when the harness exposes a real readable path or content object. Never infer a path from a filename.
5. For embedded objects, extract only through safe parser APIs into a work directory; record the parent document and exact locator. Never launch/execute embedded content.
6. Save using deterministic, sanitized names such as `/assets/documents/<stable-source-id>_<safe-filename>` or `/assets/attachments/<stable-source-id>_<safe-filename>`. Prevent path traversal and collisions.
7. Record byte count, declared and detected MIME/type, extension, source ID, source kind, source path/URL, parent locator, version/modified time if known, SHA-256, and local path.
8. Compare declared and detected MIME/type. Record mismatches; do not force a parser based only on extension.
9. Apply configured limits for file size, decompressed archive size, member count, nesting depth, and processing time. Mark limit-based skips explicitly.

If an asset is already acquired and its content hash/version is unchanged, reuse its binary and extraction output. If changed, preserve the new snapshot without destroying the prior run's provenance.

### Step 2 — Identify format and choose parsers

Probe the environment for supported local tools/libraries before choosing a parser. Use the best available deterministic parser; do not assume a particular library is installed. Examples include PDF text/table extractors, Office Open XML parsers, spreadsheet readers, HTML/XML parsers, and trusted office conversion tools. If a preferred parser is absent, use an available approved alternative or mark the format unsupported.

Never fetch parser binaries or install unapproved packages during processing. If a required dependency is unavailable, state it in the report.

### Step 3 — Extract by format

| Format | Required extraction and checks |
|---|---|
| PNG/JPG/JPEG/WebP/BMP/TIFF | Preserve original. Capture visible text, title/legend, labels, symbols, dimensions, and technical relationships. For diagrams, enumerate nodes, boundaries, connectors, arrow direction, labels, and any uncertainty. |
| SVG | Parse safe XML text, groups, labels, IDs, and vector structure where possible; sanitize and render for visual inspection. Do not execute scripts, event handlers, external references, or embedded active content. |
| PDF | Extract text page-by-page; preserve heading and table structure. Detect scanned/image-only pages. Extract tables with a suitable parser and compare rendered pages when layout matters. Render pages containing figures, flowcharts, tables, or unreadable text for vision review. Record page count and extraction coverage. |
| XPS/OXPS | Extract text and layout page-by-page using an available XPS-capable tool or render each page for visual inspection. If the environment has no reliable XPS reader, record `unsupported` or `partial`; do not rename the file to PDF or claim it was parsed. |
| PPT/PPTX | Extract slide text in reading order; preserve slide numbers, titles, tables, charts, notes, hyperlinks, shape text, SmartArt labels, and speaker notes where the format/tool exposes them. Render slides with diagrams, flowcharts, charts, or complex layout and inspect them. Legacy `.ppt` requires a parser/conversion route that supports binary PowerPoint; `.pptx` parsing alone is not sufficient. |
| DOC/DOCX | Extract headings, paragraphs, tables, headers/footers, hyperlinks, captions, footnotes/endnotes/comments and embedded objects when available. Extract text in tables cell-by-cell. Render relevant pages for floating shapes, text boxes, complex diagrams, or layout-dependent content. Legacy `.doc` requires a binary Word-capable parser/conversion route. |
| XLS/XLSX/XLSM | Extract workbook/sheet names, hidden status, cell values, formulas, number formats, merged ranges, named ranges, tables, data validations, chart titles/series, and relevant comments where available. Preserve sheet and cell/range locators. Do not execute macros or external links. Distinguish formulas from cached/displayed values and record when cached values are absent. Legacy `.xls` needs a compatible binary parser. |
| CSV/TSV | Preserve encoding and delimiter; extract headers, rows, units, comments/metadata if present, and schema-like constraints. Record truncation or row limits. |
| HTML/XML/JSON/YAML/TXT/MD | Preserve structural hierarchy, metadata, tables, links, schemas, code blocks, and embedded references. Parse without executing scripts or external entities. Disable XML external entity resolution. |
| ZIP or other containers | List contents first. Enforce archive size, file count, nesting, and path-traversal limits. Extract only approved document/image formats. Record the container-child relationship and every skipped member. |
| Audio/video or other media | Record metadata and transcript/captions when available and in scope. Do not invent a transcript. If no supported transcription/inspection capability exists, mark as unsupported or partial. |

### Step 4 — Visual transcription protocol

For every diagram, architecture image, flowchart, state diagram, sequence diagram, timing chart, UI screenshot, or other visual that communicates technical behavior:

1. Record the source attachment/page/slide and figure locator.
2. Identify the diagram type if determinable.
3. Enumerate visible elements using exact labels. Preserve case, punctuation, IDs, units, and acronyms.
4. Enumerate relationships separately from nodes. For each relationship, record source node, target node, arrow direction, connector/line style if meaningful, label/protocol/port if visible, and confidence/visibility notes.
5. Capture system/component boundaries, swimlanes, legends, colors only when semantically defined, optional/conditional paths, error/fallback paths, and state transitions.
6. Do not infer a protocol, port, direction, multiplicity, ownership, or failure path from visual proximity alone.
7. When a diagram is unreadable or partially clipped, identify the exact unreadable parts and do not reconstruct them from assumptions.

Use a structured transcription like:

```markdown
### Diagram: <title> — <source locator>

**Visible text:** <exact labels and annotations>

**Nodes and boundaries:**
- `<node-id>` — `<exact visible label>` — `<boundary/lane>`

**Directed relationships:**
- `<source>` -> `<target>` — `<connector label>` — `<line/arrow evidence>`

**Branches and states:**
- <documented branch/state labels and conditions>

**Unclear or unreadable elements:**
- <specific uncertainty; write `None observed` only after inspection>

**Interpretation:** <only if needed; label as visual interpretation and cite the visible evidence>
```

Include an image link and the transcription in the consuming concept. Keep extracted text/JSON in the work directory so the synthesizer can cite exact locators.

### Step 5 — Tables, charts, and numeric evidence

- Preserve table title, headers, row/column labels, footnotes, units, and cell/slide/page locators.
- Preserve exact values and comparators (`<`, `<=`, `>`, `>=`), ranges, decimal precision, and qualifiers.
- For charts, capture axes, units, scales, legend/series, time range, plotted thresholds, annotations, and whether values are exact or visually estimated.
- Never infer exact numeric datapoints from a low-resolution chart. State that the chart provides approximate visual evidence if that is all that is available.
- Distinguish configuration default, allowed range, recommended value, measured value, and example value.

### Step 6 — OCR and vision fallback

Use OCR only when deterministic text extraction is unavailable or incomplete (for example scanned PDF pages). Use one suitable OCR pass per page/image, then compare suspicious or important results against the rendered page with vision. OCR output is not authoritative when the source visual contradicts it.

For diagrams, OCR alone is insufficient: use visual inspection to understand layout and connector direction. Record unreadable text rather than guessing.

### Step 7 — Write extraction outputs

For each asset, write a machine-readable extraction record and a UTF-8 text representation under:

```text
.okf-work/extractions/<asset-id>/
  extraction.json
  extracted-content.md
  rendered/               # optional page/slide images used for inspection
```

The extracted-content file must carry a clear heading and source locator on every page/slide/sheet section. Do not combine multiple files into an untraceable text dump.

Add the following status to the asset record:

- `not_started`
- `downloaded`
- `extracted`
- `partial`
- `unsupported`
- `inaccessible`
- `failed`
- `duplicate`

Use `extracted` only when all relevant content-bearing elements are covered or demonstrably not present. Use `partial` whenever any page/slide/sheet/embedded object or technical element could not be extracted or visually checked.

### Step 8 — Update all applicable manifests

Update each Confluence attachment in `crawl-manifest.json` and each local file in `document-source-manifest.json` with snapshot path, content hash, detected MIME, acquisition result, extraction result, extracted-content path, locators, duplicate link, and errors. Maintain `asset-manifest.json` as the consolidated view of every image/document/embedded asset candidate and its outcome, regardless of origin.

Keep unresolved references in the applicable manifests even when they could not be downloaded/copied. Copy the final manifests to `/provenance/` after synthesis/assembly. Preserve original user files unchanged and keep successfully acquired source snapshots under `/assets/`.

## Handoff criteria

Before Skill 3 starts, verify:

- Every applicable discovery manifest has been consumed (`crawl-manifest` and/or `document-source-manifest`).
- Every manifest asset candidate has an explicit extraction status.
- Every downloaded or copied asset has a size, detected type, hash, and local path.
- Page/slide/sheet counts and extraction coverage are recorded.
- Diagrams and visual specifications have structured transcriptions, with ambiguity marked.
- Tables/numeric values retain units, comparators, and locators.
- Original files remain unchanged.
- No macros, scripts, or active content were executed.
- Extraction outputs are readable and linked to stable source/asset IDs.

Do not create or synthesize OKF concept files in this skill.
