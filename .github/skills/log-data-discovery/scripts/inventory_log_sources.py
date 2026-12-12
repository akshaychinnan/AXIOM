#!/usr/bin/env python3
"""Inventory explicitly supplied automotive log and engineering-specification roots.

Standard-library only. Read-only: never follows symlinks, executes source files,
loads full log payloads, or writes into input roots.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

LOG_TYPES = {
    ".dlt": "DLT",
    ".mf4": "MF4",
    ".mdf": "MDF",
    ".pcap": "PCAP",
    ".pcapng": "PCAPNG",
}
SPEC_TYPES = {
    ".arxml": "AUTOSAR_ARXML",
    ".a2l": "ASAP2_A2L",
    ".aml": "ASAP2_AML",
    ".dbc": "CAN_DBC",
    ".ldf": "LIN_LDF",
    ".fibex": "FIBEX",
    ".odx": "ODX",
    ".odx-d": "ODX_D",
    ".odx-c": "ODX_C",
    ".odx-f": "ODX_F",
    ".odx-v": "ODX_V",
    ".pdx": "ODX_PDX",
    ".xml": "XML_SPEC_CANDIDATE",
    ".yaml": "ENGINEERING_CONFIG_CANDIDATE",
    ".yml": "ENGINEERING_CONFIG_CANDIDATE",
    ".json": "ENGINEERING_CONFIG_CANDIDATE",
    ".cfg": "ENGINEERING_CONFIG_CANDIDATE",
    ".ini": "ENGINEERING_CONFIG_CANDIDATE",
    ".conf": "ENGINEERING_CONFIG_CANDIDATE",
    ".toml": "ENGINEERING_CONFIG_CANDIDATE",
    ".csv": "ENGINEERING_TABLE_CANDIDATE",
    ".tsv": "ENGINEERING_TABLE_CANDIDATE",
    ".pdf": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".doc": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".docx": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".ppt": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".pptx": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".xls": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".xlsx": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".xps": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".oxps": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".md": "ENGINEERING_DOCUMENT_CANDIDATE",
    ".txt": "ENGINEERING_DOCUMENT_CANDIDATE",
}
DEFAULT_EXCLUDED_DIRS = {
    ".git", ".svn", ".hg", ".idea", ".vscode", "node_modules", "vendor",
    "build", "dist", "out", "target", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".tox", ".venv", "venv", ".okf-work",
}
SENSITIVE_SUFFIXES = {".key", ".pem", ".p12", ".pfx", ".jks", ".keystore"}
SENSITIVE_NAMES = {".env", "id_rsa", "id_ed25519", "credentials.json", "secrets.json"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path, max_bytes: int, chunk_size: int = 4 * 1024 * 1024) -> Tuple[Optional[str], str]:
    try:
        size = path.stat().st_size
        if size > max_bytes:
            return None, "too_large_to_hash"
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(chunk_size)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest(), "hashed"
    except OSError:
        return None, "inaccessible"


def detect_spec_type(path: Path) -> str:
    suffix = path.suffix.lower()
    mapped = SPEC_TYPES.get(suffix)
    if suffix == ".xml":
        # Small bounded sniff only. The full XML is parsed by a suitable parser later.
        try:
            with path.open("rb") as handle:
                prefix = handle.read(8192).lower()
            if b"fibex" in prefix or b"fx:" in prefix:
                return "FIBEX_XML_CANDIDATE"
            if b"autosar" in prefix or b"arpackage" in prefix:
                return "AUTOSAR_ARXML_CANDIDATE"
            if b"odx" in prefix or b"diag-layer" in prefix:
                return "ODX_XML_CANDIDATE"
        except OSError:
            return "XML_SPEC_CANDIDATE"
    return mapped or "UNSUPPORTED_CANDIDATE"


def safe_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def is_sensitive_candidate(path: Path) -> bool:
    return path.name.lower() in SENSITIVE_NAMES or path.suffix.lower() in SENSITIVE_SUFFIXES


def scan_root(
    root_value: str,
    kind: str,
    root_index: int,
    max_files: int,
    max_hash_bytes: int,
    excludes: Sequence[str],
    excluded_paths: Sequence[Path] = (),
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    root_path = Path(root_value).expanduser()
    root_id = ("log" if kind == "logs" else "spec") + "-root-%03d" % root_index
    display_label = root_path.name or ("root-%03d" % root_index)
    root_record: Dict[str, Any] = {
        "root_id": root_id,
        "label": display_label,
        "kind": kind,
        "status": "enumerating",
        "enumeration_complete": False,
        "files_seen": 0,
        "files_classified": 0,
        "excluded_count": 0,
        "errors": [],
    }
    records: List[Dict[str, Any]] = []
    try:
        if root_path.is_symlink():
            root_record.update(status="symlink_root_not_followed", errors=["Input root is a symlink; explicit real directory path is required"])
            return root_record, records
        if not root_path.exists():
            root_record.update(status="not_found", errors=["Input root does not exist"])
            return root_record, records
        if not root_path.is_dir():
            root_record.update(status="not_a_directory", errors=["Input root is not a directory"])
            return root_record, records
        root_path = root_path.resolve(strict=True)
    except OSError as exc:
        root_record.update(status="inaccessible", errors=[type(exc).__name__])
        return root_record, records

    seen = 0
    queue = [root_path]
    seen_hashes: Dict[str, str] = {}
    excluded_names = DEFAULT_EXCLUDED_DIRS | {x.lower() for x in excludes}
    while queue:
        directory = queue.pop()
        try:
            children = sorted(directory.iterdir(), key=lambda p: p.name.casefold())
        except OSError as exc:
            root_record["errors"].append({"path": safe_rel(directory, root_path) if directory != root_path else ".", "error": type(exc).__name__})
            continue
        for candidate in children:
            try:
                if candidate.is_symlink():
                    root_record["excluded_count"] += 1
                    records.append({"status": "skipped_symlink", "path": safe_rel(candidate, root_path), "kind": kind})
                    continue
                if candidate.is_dir():
                    if candidate.name.lower() in excluded_names:
                        root_record["excluded_count"] += 1
                        records.append({"status": "skipped_by_policy", "path": safe_rel(candidate, root_path), "kind": kind, "reason": "excluded_directory"})
                        continue
                    try:
                        resolved_candidate = candidate.resolve()
                        contains_excluded_path = False
                        for excluded_path in excluded_paths:
                            try:
                                excluded_path.relative_to(resolved_candidate)
                                contains_excluded_path = True
                                break
                            except ValueError:
                                continue
                        if contains_excluded_path:
                            root_record["excluded_count"] += 1
                            records.append({"status": "skipped_by_policy", "path": safe_rel(candidate, root_path), "kind": kind, "reason": "excluded_output_path"})
                            continue
                    except (OSError, ValueError):
                        pass
                    queue.append(candidate)
                    continue
                if not candidate.is_file():
                    continue
                seen += 1
                root_record["files_seen"] = seen
                rel = safe_rel(candidate, root_path)
                if seen > max_files:
                    root_record["status"] = "partial_limit_reached"
                    root_record["errors"].append({"path": rel, "error": "max_files_per_root_exceeded"})
                    queue.clear()
                    break

                if is_sensitive_candidate(candidate):
                    records.append({"file_id": None, "path": rel, "status": "sensitive_skipped", "kind": kind})
                    continue

                if kind == "logs":
                    file_type = LOG_TYPES.get(candidate.suffix.lower())
                    if file_type is None:
                        records.append({"file_id": None, "path": rel, "status": "unsupported_candidate", "kind": kind, "extension": candidate.suffix.lower()})
                        continue
                else:
                    file_type = detect_spec_type(candidate)
                    if file_type == "UNSUPPORTED_CANDIDATE":
                        records.append({"file_id": None, "path": rel, "status": "unsupported_candidate", "kind": kind, "extension": candidate.suffix.lower()})
                        continue

                try:
                    stat = candidate.stat()
                    size = stat.st_size
                    mtime = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat().replace("+00:00", "Z")
                except OSError:
                    records.append({"file_id": None, "path": rel, "status": "inaccessible", "kind": kind, "format": file_type})
                    continue
                digest, hash_status = sha256_file(candidate, max_hash_bytes)
                if hash_status == "inaccessible":
                    records.append({"file_id": None, "path": rel, "status": "inaccessible", "kind": kind, "format": file_type, "size_bytes": size})
                    continue
                id_material = (root_id + "\0" + rel).encode("utf-8", "surrogatepass")
                file_id = ("log" if kind == "logs" else "spec") + "-" + hashlib.sha256(id_material).hexdigest()[:20]
                status = "inventoried" if digest else "too_large_to_hash"
                record: Dict[str, Any] = {
                    "file_id": file_id,
                    "root_id": root_id,
                    "path": rel,
                    "kind": kind,
                    "format": file_type,
                    "extension": candidate.suffix.lower(),
                    "size_bytes": size,
                    "modified_at": mtime,
                    "status": status,
                    "hash_status": hash_status,
                }
                if digest:
                    record["sha256"] = digest
                    if digest in seen_hashes:
                        record["status"] = "duplicate"
                        record["duplicate_of"] = seen_hashes[digest]
                    else:
                        seen_hashes[digest] = file_id
                records.append(record)
                root_record["files_classified"] += 1
            except OSError as exc:
                root_record["errors"].append({"path": str(candidate.name), "error": type(exc).__name__})

    if root_record["status"] == "enumerating":
        root_record["status"] = "complete" if not root_record["errors"] else "partial_errors"
    root_record["enumeration_complete"] = root_record["status"] == "complete"
    root_record["record_count"] = len(records)
    return root_record, records


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-root", action="append", default=[], help="Explicit log folder; repeat for multiple roots")
    parser.add_argument("--spec-root", action="append", default=[], help="Explicit engineering-specification folder; repeat as needed")
    parser.add_argument("--log-output", required=True, help="Output path for log-source-manifest.json")
    parser.add_argument("--spec-output", required=True, help="Output path for engineering-specification-manifest.json")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--max-files-per-root", type=int, default=100000)
    parser.add_argument("--max-hash-bytes", type=int, default=8 * 1024 * 1024 * 1024)
    parser.add_argument("--exclude", action="append", default=[], help="Additional directory name to exclude; repeatable")
    parser.add_argument("--exclude-path", action="append", default=[], help="Absolute or relative output/cache path to exclude from inputs; repeatable")
    args = parser.parse_args(argv)

    if not args.log_root:
        parser.error("at least one --log-root is required")
    if args.max_files_per_root < 1 or args.max_hash_bytes < 1:
        parser.error("file and hash limits must be positive")

    excluded_paths = []
    for item in args.exclude_path:
        try:
            excluded_paths.append(Path(item).expanduser().resolve())
        except OSError:
            continue

    log_roots: List[Dict[str, Any]] = []
    log_records: List[Dict[str, Any]] = []
    for index, root in enumerate(args.log_root, 1):
        root_record, records = scan_root(root, "logs", index, args.max_files_per_root, args.max_hash_bytes, args.exclude, excluded_paths)
        log_roots.append(root_record)
        log_records.extend(records)

    spec_roots: List[Dict[str, Any]] = []
    spec_records: List[Dict[str, Any]] = []
    for index, root in enumerate(args.spec_root, 1):
        root_record, records = scan_root(root, "specifications", index, args.max_files_per_root, args.max_hash_bytes, args.exclude, excluded_paths)
        spec_roots.append(root_record)
        spec_records.extend(records)

    supported_logs = [r for r in log_records if r.get("format") in set(LOG_TYPES.values())]
    semantic_ready = bool(spec_records and spec_roots and any(r.get("status") in {"inventoried", "duplicate", "too_large_to_hash"} for r in spec_records))
    log_manifest = {
        "manifest_version": "1.0",
        "run_id": args.run_id,
        "generated_at": utc_now(),
        "inventory_kind": "automotive_logs",
        "roots": log_roots,
        "files": log_records,
        "summary": {
            "roots": len(log_roots),
            "files_seen": sum(r.get("files_seen", 0) for r in log_roots),
            "recognized_log_files": len(supported_logs),
            "dlt_files": sum(r.get("format") == "DLT" for r in log_records),
            "mf4_mdf_files": sum(r.get("format") in {"MF4", "MDF"} for r in log_records),
            "pcap_files": sum(r.get("format") in {"PCAP", "PCAPNG"} for r in log_records),
            "duplicates": sum(r.get("status") == "duplicate" for r in log_records),
            "unsupported_candidates": sum(r.get("status") == "unsupported_candidate" for r in log_records),
            "sensitive_skipped": sum(r.get("status") == "sensitive_skipped" for r in log_records),
            "inaccessible": sum(r.get("status") == "inaccessible" for r in log_records),
        },
        "policy": {"read_only": True, "follow_symlinks": False, "hash_chunk_bytes": 4194304, "max_files_per_root": args.max_files_per_root, "max_hash_bytes": args.max_hash_bytes},
    }
    spec_input_status = (
        "not_provided" if not args.spec_root else
        "provided" if semantic_ready else
        "provided_but_no_usable_candidates"
    )
    spec_reason = (
        "Specification candidates were discovered, but their formats, semantic coverage, and compatibility with the logged software/vehicle configuration have not yet been verified."
        if semantic_ready else
        "No usable engineering specification root was supplied. Raw structural log analysis may proceed, but semantic interpretation must not be claimed."
        if not args.spec_root else
        "Specification roots were supplied, but no usable specification candidates were discovered. Raw structural log analysis may proceed, but semantic interpretation must not be claimed."
    )
    spec_manifest = {
        "manifest_version": "1.0",
        "run_id": args.run_id,
        "generated_at": utc_now(),
        "inventory_kind": "engineering_specifications",
        "input_status": spec_input_status,
        "roots": spec_roots,
        "files": spec_records,
        "semantic_interpretation": {
            "status": "candidate_specs_present_unverified" if semantic_ready else "not_performed",
            "reason": spec_reason,
            "specification_presence_is_not_compatibility_proof": True,
            "semantic_interpretation_requires_explicit_parser_and_mapping_evidence": True,
        },
        "summary": {
            "roots": len(spec_roots),
            "recognized_specification_candidates": sum(r.get("status") in {"inventoried", "duplicate", "too_large_to_hash"} for r in spec_records),
            "arxml_candidates": sum("ARXML" in r.get("format", "") for r in spec_records),
            "fibex_candidates": sum("FIBEX" in r.get("format", "") for r in spec_records),
            "a2l_candidates": sum(r.get("format") in {"ASAP2_A2L", "ASAP2_AML"} for r in spec_records),
            "dbc_candidates": sum(r.get("format") == "CAN_DBC" for r in spec_records),
            "ldf_candidates": sum(r.get("format") == "LIN_LDF" for r in spec_records),
            "odx_candidates": sum("ODX" in r.get("format", "") for r in spec_records),
            "engineering_document_candidates": sum(r.get("format") == "ENGINEERING_DOCUMENT_CANDIDATE" for r in spec_records),
            "duplicates": sum(r.get("status") == "duplicate" for r in spec_records),
            "unsupported_candidates": sum(r.get("status") == "unsupported_candidate" for r in spec_records),
        },
        "policy": {"read_only": True, "follow_symlinks": False, "max_files_per_root": args.max_files_per_root, "max_hash_bytes": args.max_hash_bytes},
    }
    write_json(Path(args.log_output), log_manifest)
    write_json(Path(args.spec_output), spec_manifest)
    print(json.dumps({"log_manifest": str(Path(args.log_output)), "specification_manifest": str(Path(args.spec_output)), "log_summary": log_manifest["summary"], "specification_summary": spec_manifest["summary"], "semantic_interpretation": spec_manifest["semantic_interpretation"]["status"]}, indent=2))
    partial = any(not r.get("enumeration_complete", False) for r in log_roots + spec_roots)
    return 1 if partial else 0


if __name__ == "__main__":
    raise SystemExit(main())
