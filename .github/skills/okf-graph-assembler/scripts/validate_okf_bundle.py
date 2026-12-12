#!/usr/bin/env python3
"""Validate an OKF v0.2 bundle and an optional stricter RCA quality profile.

Requires PyYAML and jsonschema: python -m pip install -r requirements.txt
The script is read-only and does not modify the bundle.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ImportError:  # fail closed; never claim a YAML file was validated
    print("ERROR: PyYAML is required. Install with: python -m pip install -r requirements.txt", file=sys.stderr)
    raise SystemExit(2)

FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)
LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>]+>|[^)\s]+)(?:\s+['\"][^)]*?['\"])?\s*\)")
FOOTNOTE_USE_RE = re.compile(r"\[\^([A-Za-z0-9_.:-]+)\]")
FOOTNOTE_DEF_RE = re.compile(r"^\[\^([A-Za-z0-9_.:-]+)\]:", re.MULTILINE)
DATE_HEADING_RE = re.compile(r"^## (\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)


class Findings:
    def __init__(self) -> None:
        self.conformance_errors: List[str] = []
        self.quality_errors: List[str] = []
        self.warnings: List[str] = []

    def conf(self, message: str) -> None:
        self.conformance_errors.append(message)

    def quality(self, message: str) -> None:
        self.quality_errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def parse_iso_datetime(value: Any) -> bool:
    if isinstance(value, datetime):
        return value.tzinfo is not None and value.utcoffset() is not None
    if isinstance(value, date):
        return False
    if not isinstance(value, str):
        return False
    candidate = value.strip()
    if not candidate:
        return False
    try:
        parsed = datetime.fromisoformat(candidate.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def load_yaml_frontmatter(path: Path, text: str, findings: Findings) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        findings.conf(f"{path}: missing YAML frontmatter block")
        return False, None, text
    try:
        data = yaml.safe_load(match.group(1))
    except Exception as exc:
        findings.conf(f"{path}: invalid YAML frontmatter: {exc}")
        return True, None, text[match.end():]
    if data is None:
        data = {}
    if not isinstance(data, dict):
        findings.conf(f"{path}: frontmatter must parse to a YAML mapping")
        return True, None, text[match.end():]
    return True, data, text[match.end():]


def strip_code_fences(text: str) -> str:
    return re.sub(r"(?ms)^```.*?^```\s*$", "", text)


def iter_markdown_links(text: str):
    without_fences = strip_code_fences(text)
    for match in LINK_RE.finditer(without_fences):
        raw = match.group(1).strip()
        if raw.startswith("<") and raw.endswith(">"):
            raw = raw[1:-1]
        yield raw


def resolve_local_target(bundle: Path, source_file: Path, target: str) -> Optional[Path]:
    target = unquote(target)
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc:
        return None
    raw_path = parsed.path
    if not raw_path:
        return None  # fragment-only link
    if raw_path.startswith("/"):
        candidate = (bundle / raw_path.lstrip("/")).resolve()
    else:
        candidate = (source_file.parent / raw_path).resolve()
    try:
        candidate.relative_to(bundle.resolve())
    except ValueError:
        return Path("__OUTSIDE_BUNDLE__")
    if candidate.is_dir():
        index = candidate / "index.md"
        return index if index.exists() else candidate
    return candidate


def validate_markdown_links(bundle: Path, md_files: List[Path], findings: Findings) -> None:
    for path in md_files:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:
            findings.conf(f"{path}: cannot read UTF-8 Markdown: {exc}")
            continue
        for target in iter_markdown_links(text):
            local = resolve_local_target(bundle, path, target)
            if local is None:
                continue
            if str(local) == "__OUTSIDE_BUNDLE__":
                findings.quality(f"{path}: local link escapes bundle root: {target}")
            elif not local.exists():
                findings.quality(f"{path}: broken local link: {target}")


def validate_sources(path: Path, data: Dict[str, Any], body: str, findings: Findings, strict: bool) -> None:
    sources = data.get("sources")
    source_ids = set()
    if sources is None:
        if strict:
            findings.quality(f"{path}: no sources frontmatter; RCA concepts should identify their provenance")
    elif not isinstance(sources, list):
        findings.quality(f"{path}: sources must be a YAML list when present")
    else:
        for index, source in enumerate(sources):
            if not isinstance(source, dict):
                findings.quality(f"{path}: sources[{index}] must be a mapping")
                continue
            resource = source.get("resource")
            if not isinstance(resource, str) or not resource.strip():
                findings.quality(f"{path}: sources[{index}] has no non-empty resource (required within a source entry by OKF v0.2)")
            sid = source.get("id")
            if sid is not None:
                if not isinstance(sid, str) or not sid.strip():
                    findings.quality(f"{path}: sources[{index}].id must be a non-empty string")
                elif sid in source_ids:
                    findings.quality(f"{path}: duplicate sources id {sid!r}")
                else:
                    source_ids.add(sid)
            elif strict:
                findings.quality(f"{path}: sources[{index}] has no id; stable IDs are required for claim-level citations")

    body_without_definitions = re.sub(r"^\[\^[A-Za-z0-9_.:-]+\]:.*$", "", body, flags=re.MULTILINE)
    uses = set(FOOTNOTE_USE_RE.findall(strip_code_fences(body_without_definitions)))
    definitions = set(FOOTNOTE_DEF_RE.findall(body))
    if strict and source_ids and not uses:
        findings.quality(f"{path}: sources are present but no claim-level source footnotes are used")
    if strict and not source_ids:
        findings.quality(f"{path}: no stable sources[].id values are available for claim-level attribution")
    for used in sorted(uses - definitions):
        findings.quality(f"{path}: footnote [^{used}] is used but has no definition")
    for defined in sorted(definitions - uses):
        findings.warn(f"{path}: footnote [^{defined}] is defined but not used")
    for cited in sorted(uses):
        if cited not in source_ids:
            findings.quality(f"{path}: footnote [^{cited}] has no matching sources[].id")


def validate_generated(path: Path, data: Dict[str, Any], findings: Findings, strict: bool) -> None:
    generated = data.get("generated")
    if generated is None:
        if strict:
            findings.quality(f"{path}: generated metadata is absent; recommended for machine-generated RCA concepts")
        return
    if not isinstance(generated, dict):
        findings.quality(f"{path}: generated must be a mapping")
        return
    by = generated.get("by")
    if not isinstance(by, str) or not by.strip():
        findings.quality(f"{path}: generated.by must be a non-empty actor string")
    at = generated.get("at")
    if not parse_iso_datetime(at):
        findings.quality(f"{path}: generated.at must be ISO 8601 datetime with an explicit UTC offset")
    if not data.get("verified") and data.get("status", "stable") not in ("draft", "deprecated"):
        findings.quality(f"{path}: generated concept without a recorded verification event should remain status: draft")


def validate_lifecycle(path: Path, data: Dict[str, Any], findings: Findings) -> None:
    if "status" in data and (not isinstance(data["status"], str) or data["status"] not in {"draft", "stable", "deprecated"}):
        findings.quality(f"{path}: status must be one of draft, stable, deprecated")
    if "stale_after" in data and not parse_iso_datetime(data["stale_after"]):
        findings.quality(f"{path}: stale_after must be an ISO 8601 datetime with explicit UTC offset")
    if "verified" in data:
        verified = data["verified"]
        entries = verified if isinstance(verified, list) else [verified]
        if not entries:
            findings.quality(f"{path}: verified must not be an empty list")
        for idx, entry in enumerate(entries):
            if not isinstance(entry, dict):
                findings.quality(f"{path}: verified[{idx}] must be a mapping")
                continue
            if not isinstance(entry.get("by"), str) or not entry["by"].strip():
                findings.quality(f"{path}: verified[{idx}].by must be a non-empty actor string")
            if not parse_iso_datetime(entry.get("at")):
                findings.quality(f"{path}: verified[{idx}].at must be ISO 8601 datetime with explicit UTC offset")


def validate_index(path: Path, bundle: Path, text: str, findings: Findings) -> None:
    is_root = path.resolve() == (bundle / "index.md").resolve()
    match = FRONTMATTER_RE.match(text)
    if match:
        if not is_root:
            findings.conf(f"{path}: nested index.md must not contain frontmatter")
        else:
            try:
                data = yaml.safe_load(match.group(1)) or {}
            except Exception as exc:
                findings.conf(f"{path}: invalid root index YAML frontmatter: {exc}")
                data = {}
            if not isinstance(data, dict):
                findings.conf(f"{path}: root index frontmatter must be a mapping")
            elif data.get("okf_version") != "0.2":
                findings.conf(f"{path}: root index frontmatter must declare okf_version: \"0.2\"")
            elif set(data.keys()) != {"okf_version"}:
                findings.conf(f"{path}: this bundle profile permits only okf_version in root index frontmatter")
    elif is_root:
        findings.conf(f"{path}: root index.md must declare okf_version: \"0.2\" for this bundle profile")
    elif match:
        findings.conf(f"{path}: nested index.md must not contain frontmatter")
    body = text[match.end():] if match else text
    if not re.search(r"^#\s+\S", body, flags=re.MULTILINE):
        findings.conf(f"{path}: index.md must contain a Markdown heading")


def validate_log(path: Path, text: str, findings: Findings) -> None:
    dates = DATE_HEADING_RE.findall(text)
    parsed: List[date] = []
    for item in dates:
        try:
            parsed.append(date.fromisoformat(item))
        except ValueError:
            findings.conf(f"{path}: invalid date heading {item!r}")
    if dates and parsed != sorted(parsed, reverse=True):
        findings.quality(f"{path}: date headings must be newest first")
    if not re.search(r"^#\s+\S", text, flags=re.MULTILINE):
        findings.conf(f"{path}: log.md must contain a Markdown heading")


def validate_json_schema(path: Path, schema_path: Path, findings: Findings, strict: bool) -> None:
    if not path.exists():
        if strict:
            findings.quality(f"Missing provenance file: {path.relative_to(path.parents[1]) if len(path.parents) > 1 else path}")
        return
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        findings.quality(f"{path}: invalid JSON: {exc}")
        return
    try:
        import jsonschema
    except ImportError:
        message = "jsonschema package is not installed; manifest schemas were not validated"
        if strict:
            findings.quality(message)
        else:
            findings.warn(message)
        return
    if not schema_path.exists():
        findings.warn(f"Schema file unavailable; skipped schema validation: {schema_path}")
        return
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
        errors = sorted(validator.iter_errors(payload), key=lambda err: list(err.absolute_path))
        for error in errors:
            location = "/".join(str(part) for part in error.absolute_path) or "$"
            findings.quality(f"{path}: schema validation at {location}: {error.message}")
    except Exception as exc:
        findings.quality(f"{path}: schema validation could not complete: {exc}")



def detect_source_modes(provenance: Path) -> List[str]:
    """Return source modes while preserving compatibility with pre-log bundles."""
    ingestion_report_path = provenance / "ingestion-report.json"
    source_modes: List[str] = []
    accepted = {"confluence", "documents", "codebase", "logs"}
    if ingestion_report_path.exists():
        try:
            report_payload = json.loads(ingestion_report_path.read_text(encoding="utf-8"))
            declared_modes = report_payload.get("source_modes", [])
            if isinstance(declared_modes, list):
                source_modes = [mode for mode in declared_modes if mode in accepted]
            elif report_payload.get("source_mode") in accepted:
                source_modes = [report_payload["source_mode"]]
        except Exception:
            pass
    if not source_modes:
        if (provenance / "crawl-manifest.json").exists():
            source_modes.append("confluence")
        if (provenance / "document-source-manifest.json").exists():
            source_modes.append("documents")
        if (provenance / "codebase-source-manifest.json").exists():
            source_modes.append("codebase")
        if (provenance / "log-source-manifest.json").exists():
            source_modes.append("logs")
        # Legacy bundles without source_modes/manifests retain the original
        # Confluence fallback instead of being reclassified as invalid.
        if not source_modes:
            source_modes = ["confluence"]
    return source_modes

def validate_bundle(bundle: Path, strict: bool, require_axiom_metadata: bool = False) -> Findings:
    findings = Findings()
    if not bundle.exists() or not bundle.is_dir():
        findings.conf(f"Bundle directory does not exist: {bundle}")
        return findings

    md_files = sorted(bundle.rglob("*.md"))
    for path in md_files:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:
            findings.conf(f"{path}: cannot read UTF-8 Markdown: {exc}")
            continue

        if path.name == "index.md":
            validate_index(path, bundle, text, findings)
            continue
        if path.name == "log.md":
            if FRONTMATTER_RE.match(text):
                findings.conf(f"{path}: log.md is a reserved log file and must not use concept frontmatter")
            validate_log(path, text, findings)
            continue

        has_fm, data, body = load_yaml_frontmatter(path, text, findings)
        if data is None:
            continue
        concept_type = data.get("type")
        if not isinstance(concept_type, str) or not concept_type.strip():
            findings.conf(f"{path}: concept frontmatter must contain a non-empty string type")
        validate_lifecycle(path, data, findings)
        validate_generated(path, data, findings, strict)
        validate_sources(path, data, body, findings, strict)

    validate_markdown_links(bundle, md_files, findings)

    # Determine the source modes while preserving compatibility with older bundles.
    provenance = bundle / "provenance"
    source_modes = detect_source_modes(provenance)

    if strict:
        root_index = bundle / "index.md"
        if not root_index.exists():
            findings.quality("Root index.md is missing (recommended for progressive disclosure and required by this RCA bundle profile)")
        required = ["provenance/extraction-manifest.json", "provenance/source-inventory.json", "provenance/ingestion-report.json"]
        if require_axiom_metadata:
            required.append("provenance/axiom-manifest.json")
        if "confluence" in source_modes:
            required.append("provenance/crawl-manifest.json")
        if "documents" in source_modes:
            required.append("provenance/document-source-manifest.json")
        if "codebase" in source_modes:
            required.extend(["provenance/codebase-source-manifest.json", "provenance/codebase-analysis.json"])
        if "logs" in source_modes:
            required.extend([
                "provenance/log-source-manifest.json",
                "provenance/engineering-specification-manifest.json",
                "provenance/log-analysis-summary.json",
            ])
        for item in required:
            if not (bundle / item).exists():
                findings.quality(f"Missing durable provenance file: {item}")
        for required_dir in ["assets"]:
            if not (bundle / required_dir).exists():
                findings.warn(f"Expected directory is absent: {required_dir} (may be valid when no such assets exist)")

    # Validate durable machine-readable manifests against the schemas bundled with this skill.
    skills_root = Path(__file__).resolve().parents[2]
    axiom_manifest_path = provenance / "axiom-manifest.json"
    if axiom_manifest_path.exists():
        validate_json_schema(
            axiom_manifest_path,
            skills_root / "okf-graph-assembler" / "references" / "axiom-manifest.schema.json",
            findings, strict,
        )
    elif require_axiom_metadata:
        findings.quality("AXIOM metadata is required for this newly generated bundle but provenance/axiom-manifest.json is missing")
    else:
        findings.warn("AXIOM metadata manifest is absent; this is permitted for legacy OKF bundles")
    if (provenance / "crawl-manifest.json").exists():
        validate_json_schema(
            provenance / "crawl-manifest.json",
            skills_root / "confluence-discovery" / "references" / "crawl-manifest.schema.json",
            findings, strict,
        )
    if (provenance / "document-source-manifest.json").exists():
        validate_json_schema(
            provenance / "document-source-manifest.json",
            skills_root / "local-document-discovery" / "references" / "document-source-manifest.schema.json",
            findings, strict,
        )
    if (provenance / "codebase-source-manifest.json").exists():
        validate_json_schema(
            provenance / "codebase-source-manifest.json",
            skills_root / "codebase-discovery" / "references" / "codebase-source-manifest.schema.json",
            findings, strict,
        )
    if (provenance / "codebase-analysis.json").exists():
        validate_json_schema(
            provenance / "codebase-analysis.json",
            skills_root / "codebase-discovery" / "references" / "codebase-analysis.schema.json",
            findings, strict,
        )
    if (provenance / "log-source-manifest.json").exists():
        validate_json_schema(
            provenance / "log-source-manifest.json",
            skills_root / "log-data-discovery" / "references" / "log-source-manifest.schema.json",
            findings, strict,
        )
    if (provenance / "engineering-specification-manifest.json").exists():
        validate_json_schema(
            provenance / "engineering-specification-manifest.json",
            skills_root / "engineering-specification-discovery" / "references" / "engineering-specification-manifest.schema.json",
            findings, strict,
        )
        try:
            spec_payload = json.loads((provenance / "engineering-specification-manifest.json").read_text(encoding="utf-8"))
            semantic = spec_payload.get("semantic_interpretation", {})
            semantic_status = semantic.get("status") if isinstance(semantic, dict) else None
            input_status = spec_payload.get("input_status")
            if input_status == "not_provided" or semantic_status == "not_performed":
                warning_text = "SEMANTIC INTERPRETATION NOT PERFORMED"
                index_path = bundle / "index.md"
                report_path = provenance / "ingestion-report.json"
                index_text = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
                report_text = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
                if warning_text not in index_text or warning_text not in report_text:
                    findings.quality("Log bundle without semantic interpretation must include the prescribed warning in both root index.md and provenance/ingestion-report.json")
                findings.warn("Log bundle is structural-only: semantic interpretation was not performed because no usable engineering specifications/mappings were available")
            if input_status in {"not_provided", "provided_but_no_usable_candidates"} and semantic_status in {"performed", "partially_performed"}:
                findings.quality("Engineering specification manifest declares no usable specification input but semantic interpretation is marked performed")
            if semantic_status == "candidate_specs_present_unverified":
                findings.warn("Engineering specification candidates were discovered but semantic parser coverage and compatibility are not verified")
        except Exception as exc:
            findings.quality(f"{provenance / 'engineering-specification-manifest.json'}: semantic interpretation status could not be checked: {exc}")
    if (provenance / "log-analysis-summary.json").exists():
        validate_json_schema(
            provenance / "log-analysis-summary.json",
            skills_root / "log-data-discovery" / "references" / "log-analysis-summary.schema.json",
            findings, strict,
        )
    if (provenance / "log-source-manifest.json").exists():
        try:
            log_payload = json.loads((provenance / "log-source-manifest.json").read_text(encoding="utf-8"))
            summary = log_payload.get("summary", {})
            expected_format_manifests = []
            if summary.get("dlt_files", 0) > 0:
                expected_format_manifests.append("dlt-analysis.json")
            if summary.get("mf4_mdf_files", 0) > 0:
                expected_format_manifests.append("mf4-analysis.json")
            if summary.get("pcap_files", 0) > 0:
                expected_format_manifests.append("pcap-analysis.json")
            for name in expected_format_manifests:
                if strict and not (provenance / name).exists():
                    findings.quality(f"Log inventory contains that format but its analysis manifest is missing: provenance/{name}")
        except Exception as exc:
            findings.quality(f"{provenance / 'log-source-manifest.json'}: per-format analysis coverage could not be checked: {exc}")
    validate_json_schema(
        provenance / "extraction-manifest.json",
        skills_root / "multimodal-asset-extractor" / "references" / "asset-manifest.schema.json",
        findings, strict,
    )
    for json_path in [bundle / "provenance" / "source-inventory.json", bundle / "provenance" / "ingestion-report.json"]:
        if json_path.exists():
            try:
                json.loads(json_path.read_text(encoding="utf-8"))
            except Exception as exc:
                findings.quality(f"{json_path}: invalid JSON: {exc}")
        elif strict:
            findings.quality(f"Missing durable provenance file: {json_path.relative_to(bundle)}")

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, help="Path to the generated OKF bundle root")
    parser.add_argument("--strict", action="store_true", help="Also fail on RCA-profile quality errors")
    parser.add_argument("--require-axiom-metadata", action="store_true", help="Require and validate AXIOM provenance metadata (use for newly generated AXIOM bundles; legacy bundles remain compatible by default)")
    parser.add_argument("--json-report", help="Optional path for a JSON validation report")
    args = parser.parse_args()

    bundle = Path(args.bundle).expanduser().resolve()
    findings = validate_bundle(bundle, args.strict, args.require_axiom_metadata)
    quality_enforced = bool(args.strict or args.require_axiom_metadata)
    result = {
        "bundle": str(bundle),
        "okf_conformance": "FAIL" if findings.conformance_errors else "PASS",
        "strict_rca_quality": "FAIL" if quality_enforced and findings.quality_errors else ("NOT_RUN" if not quality_enforced else "PASS"),
        "strict_mode": bool(args.strict),
        "require_axiom_metadata": bool(args.require_axiom_metadata),
        "counts": {
            "conformance_errors": len(findings.conformance_errors),
            "quality_errors": len(findings.quality_errors),
            "warnings": len(findings.warnings),
        },
        "conformance_errors": findings.conformance_errors,
        "quality_errors": findings.quality_errors,
        "warnings": findings.warnings,
    }

    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.json_report:
        report_path = Path(args.json_report).expanduser().resolve()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if findings.conformance_errors:
        return 1
    if (args.strict or args.require_axiom_metadata) and findings.quality_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
