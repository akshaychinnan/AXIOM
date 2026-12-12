#!/usr/bin/env python3
"""Create a read-only, deterministic inventory of user-supplied codebase roots.

This script does not execute or import repository code, follow symlinks, read
secret-candidate files, or copy/modify source files. It uses only the Python
standard library.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import stat
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "1.0"
DEFAULT_EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", ".bzr", "node_modules", "vendor", "third_party",
    "build", "dist", "out", "target", "bin", "obj", ".venv", "venv",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "__pycache__",
    ".gradle", ".idea", ".next", ".nuxt", ".angular", ".turbo",
    "coverage", "htmlcov", "Pods", "DerivedData", "Carthage/Build",
}
DEFAULT_EXCLUDED_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
SECRET_EXACT_NAMES = {
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "known_hosts", "authorized_keys",
    "credentials.json", "service-account.json", "service_account.json",
    "secrets.json", "secret.json", "vault.json",
}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks", ".kdb", ".ppk"}
SECRET_NAME_RE = re.compile(r"(^|[._-])(secret|secrets|credential|credentials|token|private-key)([._-]|$)", re.I)

LANGUAGE_BY_EXT = {
    ".c": "C", ".h": "C/C++ Header", ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
    ".hh": "C++ Header", ".hpp": "C++ Header", ".hxx": "C++ Header", ".inl": "C++",
    ".cs": "C#", ".fs": "F#", ".fsi": "F#", ".fsx": "F#", ".vb": "Visual Basic",
    ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin Script", ".scala": "Scala", ".sc": "Scala",
    ".swift": "Swift", ".m": "Objective-C", ".mm": "Objective-C++",
    ".py": "Python", ".pyw": "Python", ".pyi": "Python Stub",
    ".js": "JavaScript", ".jsx": "JavaScript/JSX", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript/TSX", ".vue": "Vue", ".svelte": "Svelte",
    ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".pl": "Perl",
    ".pm": "Perl", ".lua": "Lua", ".r": "R", ".jl": "Julia", ".ex": "Elixir", ".exs": "Elixir",
    ".erl": "Erlang", ".hrl": "Erlang Header", ".hs": "Haskell", ".lhs": "Haskell",
    ".dart": "Dart", ".ipynb": "Jupyter Notebook", ".capl": "CAPL", ".dbc": "DBC/CAN Database", ".ldf": "LDF/LIN Database", ".a2l": "ASAP2/A2L", ".arxml": "AUTOSAR XML", ".odx": "ODX Diagnostic Description", ".groovy": "Groovy", ".gradle": "Gradle", ".sql": "SQL",
    ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell", ".fish": "Shell", ".ps1": "PowerShell",
    ".psm1": "PowerShell", ".bat": "Windows Batch", ".cmd": "Windows Batch",
    ".html": "HTML", ".htm": "HTML", ".css": "CSS", ".scss": "SCSS", ".sass": "Sass",
    ".less": "Less", ".xml": "XML", ".xsd": "XML Schema", ".xsl": "XSLT",
    ".json": "JSON", ".jsonc": "JSONC", ".yaml": "YAML", ".yml": "YAML", ".toml": "TOML",
    ".ini": "INI", ".cfg": "Configuration", ".conf": "Configuration", ".properties": "Properties",
    ".env.example": "Environment Template", ".proto": "Protocol Buffers", ".thrift": "Thrift",
    ".graphql": "GraphQL", ".gql": "GraphQL", ".avsc": "Avro Schema", ".avdl": "Avro IDL",
    ".md": "Markdown", ".mdx": "MDX", ".rst": "reStructuredText", ".adoc": "AsciiDoc",
    ".txt": "Text", ".rst.txt": "reStructuredText", ".csv": "CSV", ".tsv": "TSV",
    ".log": "Log", ".cmake": "CMake", ".mk": "Make",
}

TEXT_EXTENSIONS = set(LANGUAGE_BY_EXT) | {
    ".editorconfig", ".gitignore", ".gitattributes", ".dockerignore", ".npmrc", ".nvmrc",
    ".prettierrc", ".eslintrc", ".lock", ".sum", ".mod", ".sln", ".csproj", ".props",
    ".targets", ".gradle", ".plist", ".xcconfig", ".podspec", ".cmake", ".mk", ".make",
}

PROJECT_MARKERS = {
    "Python": ["pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "Pipfile", "poetry.lock"],
    "Node.js": ["package.json", "pnpm-lock.yaml", "yarn.lock", "package-lock.json"],
    "Java/Maven": ["pom.xml"],
    "Java/Gradle": ["build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"],
    ".NET": ["*.sln", "*.csproj", "*.fsproj", "*.vbproj", "Directory.Build.props"],
    "C/C++": ["CMakeLists.txt", "Makefile", "meson.build", "configure.ac", "conanfile.py", "vcpkg.json"],
    "Go": ["go.mod", "go.work"],
    "Rust": ["Cargo.toml"],
    "Android": ["settings.gradle", "settings.gradle.kts", "gradle.properties", "AndroidManifest.xml"],
    "iOS/macOS": ["Package.swift", "Podfile", "*.xcodeproj", "*.xcworkspace"],
    "Ruby": ["Gemfile", "*.gemspec"],
    "PHP": ["composer.json"],
    "Dart/Flutter": ["pubspec.yaml"],
    "Elixir": ["mix.exs"],
    "Haskell": ["*.cabal", "stack.yaml"],
    "Infrastructure as Code": ["Terraform.tf", "*.tf", "Pulumi.yaml", "Chart.yaml"],
}

BUILD_FILE_NAMES = {
    "makefile", "cmakelists.txt", "meson.build", "build.gradle", "build.gradle.kts",
    "pom.xml", "package.json", "cargo.toml", "go.mod", "go.work", "pyproject.toml",
    "setup.py", "setup.cfg", "composer.json", "gemfile", "pubspec.yaml", "mix.exs",
    "dockerfile", "docker-compose.yml", "docker-compose.yaml", "jenkinsfile", "justfile",
    "taskfile.yml", "taskfile.yaml", "bazel", "workspace", "workspace.bazel", "build",
}

DOC_EXTENSIONS = {".md", ".mdx", ".rst", ".adoc", ".txt", ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".xps", ".oxps"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".svg", ".drawio", ".vsdx"}
SCHEMA_EXTENSIONS = {".proto", ".thrift", ".avsc", ".avdl", ".xsd", ".graphql", ".gql", ".jsonschema"}
CONFIG_EXTENSIONS = {".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".properties", ".env.example", ".json", ".xml"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return value[:48] or "codebase"


def sha256_file(path: Path) -> Tuple[Optional[str], Optional[str]]:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest(), None
    except OSError as exc:
        return None, str(exc)


def is_sensitive_candidate(path: Path) -> bool:
    name = path.name.lower()
    if name in SECRET_EXACT_NAMES:
        return True
    if name == ".env" or (name.startswith(".env.") and name not in {".env.example", ".env.sample", ".env.template"}):
        return True
    if path.suffix.lower() in SECRET_SUFFIXES:
        return True
    if SECRET_NAME_RE.search(name):
        return True
    return False


def extension_of(path: Path) -> str:
    name = path.name.lower()
    if name.endswith(".env.example"):
        return ".env.example"
    if name.endswith(".rst.txt"):
        return ".rst.txt"
    return path.suffix.lower()


def classify_file(path: Path, rel: str) -> Tuple[str, str, Optional[str]]:
    name_lower = path.name.lower()
    parts = {p.lower() for p in Path(rel).parts[:-1]}
    ext = extension_of(path)
    language = LANGUAGE_BY_EXT.get(ext)

    if name_lower in DEFAULT_EXCLUDED_NAMES:
        return "excluded", language or "unknown", "OS metadata file"
    if any(part in {"test", "tests", "testing", "spec", "specs", "__tests__", "testdata"} for part in parts) or re.match(r"^(test_|.*_test\.|.*\.test\.|.*\.spec\.)", name_lower):
        return "test", language or "unknown", None
    if name_lower in BUILD_FILE_NAMES or name_lower.startswith(("dockerfile", "jenkinsfile")) or any(p in {".github", ".gitlab", ".circleci", "azure-pipelines", ".buildkite"} for p in parts):
        return "build_ci", language or "configuration", None
    if ext in SCHEMA_EXTENSIONS or ext in {".dbc", ".ldf", ".a2l", ".arxml", ".odx"} or "schema" in parts or "schemas" in parts or "idl" in parts:
        return "schema", language or "unknown", None
    if ext == ".ipynb":
        return "notebook", language or "Jupyter Notebook", None
    if ext in DOC_EXTENSIONS or any(p in {"docs", "doc", "documentation", "wiki"} for p in parts) or name_lower.startswith("readme") or name_lower.startswith("changelog"):
        return "documentation", language or "documentation", None
    if ext in IMAGE_EXTENSIONS:
        return "diagram_or_image", language or "asset", None
    if ext in CONFIG_EXTENSIONS or name_lower in {".editorconfig", ".gitignore", ".gitattributes", ".dockerignore", ".npmrc", ".nvmrc", "gradle.properties", "androidmanifest.xml"}:
        return "configuration", language or "configuration", None
    if any(p in {"generated", "autogenerated", "auto-generated", "gen", "moc", "obj", "designer"} for p in parts) or any(token in name_lower for token in (".generated.", ".g.", ".pb.", "_pb2.", ".designer.")):
        return "generated_source", language or "unknown", None
    if language and language not in {"Markdown", "MDX", "reStructuredText", "AsciiDoc", "Text", "CSV", "TSV", "Log"}:
        return "source", language, None
    if ext in {".csv", ".tsv", ".log"}:
        return "data_or_log", language or "unknown", None
    if language:
        return "text_resource", language, None
    return "unsupported_or_binary", "unknown", "No built-in source-language or text classification; inspect only with a safe compatible tool if relevant"



def is_link_like(entry: os.DirEntry, path: Path) -> bool:
    """Return True for symlinks and Windows junction/reparse-point entries."""
    try:
        if entry.is_symlink():
            return True
    except OSError:
        return True
    junction_check = getattr(path, "is_junction", None)
    if callable(junction_check):
        try:
            if junction_check():
                return True
        except OSError:
            return True
    try:
        info = entry.stat(follow_symlinks=False)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        attributes = getattr(info, "st_file_attributes", 0)
        return bool(attributes & reparse_flag)
    except OSError:
        return False

def default_excluded_dir(rel: str, dirname: str) -> Optional[str]:
    lower = dirname.lower()
    if lower in {x.lower() for x in DEFAULT_EXCLUDED_DIRS}:
        return "default_generated_vendor_or_vcs_exclusion"
    if lower.startswith((".pytest_cache", ".mypy_cache", ".ruff_cache")):
        return "default_cache_exclusion"
    return None


def match_any(path: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatch(path, pat) or fnmatch.fnmatch(Path(path).name, pat) for pat in patterns)


def count_lines_if_text(path: Path, max_bytes: int) -> Optional[int]:
    try:
        if path.stat().st_size > max_bytes:
            return None
        lines = 0
        last_byte = b""
        with path.open("rb") as f:
            first = f.read(8192)
            if b"\x00" in first:
                return None
            lines += first.count(b"\n")
            last_byte = first[-1:] if first else b""
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                if b"\x00" in chunk:
                    return None
                lines += chunk.count(b"\n")
                last_byte = chunk[-1:] if chunk else last_byte
        if path.stat().st_size == 0:
            return 0
        # A final line without a newline still counts as a line.
        return lines + (0 if last_byte == b"\n" else 1)
    except OSError:
        return None


def inventory_root(root_arg: str, root_index: int, args: argparse.Namespace, run_id: str) -> Dict[str, Any]:
    supplied = Path(root_arg).expanduser()
    try:
        root = supplied.resolve(strict=True)
    except Exception as exc:
        return {
            "root_id": f"codebase-unresolved-{root_index + 1}",
            "display_name": supplied.name or f"root-{root_index + 1}",
            "root_locator": f"workspace:{supplied.name or 'unresolved'}",
            "status": "inaccessible",
            "error": str(exc),
            "files": [], "excluded_items": [], "errors": [{"path": ".", "error": str(exc)}],
            "summary": {"candidates": 0, "inventoried": 0, "analysis_eligible": 0, "inaccessible": 1, "enumeration_complete": False},
        }
    if not root.is_dir():
        msg = "Supplied codebase root is not a directory"
        return {
            "root_id": f"codebase-invalid-{root_index + 1}",
            "display_name": root.name,
            "root_locator": f"workspace:{root.name}",
            "status": "invalid_root", "error": msg,
            "files": [], "excluded_items": [], "errors": [{"path": ".", "error": msg}],
            "summary": {"candidates": 0, "inventoried": 0, "analysis_eligible": 0, "inaccessible": 1, "enumeration_complete": False},
        }

    label = (args.root_label[root_index] if args.root_label and root_index < len(args.root_label) else root.name) or root.name
    path_fingerprint = hashlib.sha256(str(root).encode("utf-8", "surrogateescape")).hexdigest()[:8]
    root_id = f"codebase-{slug(label)}-{path_fingerprint}"
    output_path = Path(args.output).expanduser().resolve()
    if output_path == root:
        msg = "Output path must not be the same directory as the supplied codebase root"
        return {
            "root_id": root_id,
            "display_name": label,
            "root_locator": f"workspace:{slug(label)}",
            "status": "invalid_root", "error": msg,
            "files": [], "excluded_items": [], "errors": [{"path": ".", "error": msg}],
            "summary": {"candidates": 0, "inventoried": 0, "analysis_eligible": 0, "inaccessible": 1, "enumeration_complete": False},
        }

    files: List[Dict[str, Any]] = []
    excluded_items: List[Dict[str, str]] = []
    errors: List[Dict[str, str]] = []
    pending_dirs: List[str] = []
    project_markers: Dict[str, List[str]] = {}
    seen_hashes: Dict[str, str] = {}
    candidates = 0
    enumeration_complete = True
    max_files = args.max_files

    stack: List[Path] = [root]
    while stack:
        directory = stack.pop()
        try:
            entries = sorted(os.scandir(directory), key=lambda e: e.name.lower(), reverse=True)
        except OSError as exc:
            errors.append({"path": directory.relative_to(root).as_posix() if directory != root else ".", "error": str(exc)})
            enumeration_complete = False
            continue

        for entry in entries:
            path = Path(entry.path)
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                continue
            if is_link_like(entry, path):
                excluded_items.append({"path": rel, "reason": "symlink_or_junction_not_followed_by_default"})
                continue
            if entry.is_dir(follow_symlinks=False):
                reason = default_excluded_dir(rel, entry.name)
                if reason:
                    excluded_items.append({"path": rel, "reason": reason})
                    continue
                try:
                    resolved = path.resolve(strict=True)
                    resolved.relative_to(root)
                except Exception:
                    excluded_items.append({"path": rel, "reason": "directory_resolution_outside_or_unavailable"})
                    continue
                try:
                    output_path.relative_to(resolved)
                    contains_output = True
                except ValueError:
                    contains_output = False
                if contains_output:
                    excluded_items.append({"path": rel, "reason": "selected_output_directory_excluded"})
                    continue
                stack.append(path)
                continue
            if not entry.is_file(follow_symlinks=False):
                excluded_items.append({"path": rel, "reason": "not_a_regular_file"})
                continue

            candidates += 1
            if args.include and not match_any(rel, args.include):
                excluded_items.append({"path": rel, "reason": "not_matching_include_patterns"})
                continue
            if args.exclude and match_any(rel, args.exclude):
                excluded_items.append({"path": rel, "reason": "user_exclude_pattern"})
                continue
            if entry.name in DEFAULT_EXCLUDED_NAMES:
                excluded_items.append({"path": rel, "reason": "os_metadata_file"})
                continue

            if len(files) >= max_files:
                enumeration_complete = False
                excluded_items.append({"path": rel, "reason": "max_files_limit_reached"})
                continue

            try:
                info = entry.stat(follow_symlinks=False)
                size = info.st_size
                modified = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            except OSError as exc:
                errors.append({"path": rel, "error": str(exc)})
                files.append({"file_id": f"code-file-unreadable-{len(files)+1}", "relative_path": rel,
                              "file_name": path.name, "extension": extension_of(path),
                              "status": "inaccessible", "category": "unknown", "language": "unknown",
                              "analysis_eligible": False, "errors": [str(exc)]})
                continue

            category, language, category_note = classify_file(path, rel)
            sensitive_candidate = is_sensitive_candidate(path)
            if sensitive_candidate:
                category, language, category_note = "sensitive_candidate", "unknown", "Sensitive-file candidate; contents and hash intentionally not read"
            record: Dict[str, Any] = {
                "relative_path": rel,
                "file_name": path.name,
                "extension": extension_of(path),
                "category": category,
                "language": language,
                "size_bytes": size,
                "modified_at": modified,
                "status": "inventoried",
                "analysis_eligible": category in {"source", "test", "generated_source", "build_ci", "configuration", "schema", "documentation", "text_resource", "data_or_log", "notebook"},
            }
            if category_note:
                record["classification_note"] = category_note

            if sensitive_candidate:
                record.update({"status": "sensitive_skipped", "analysis_eligible": False,
                               "classification_note": "Sensitive-file candidate; contents and hash intentionally not read"})
            else:
                if size <= args.max_hash_bytes:
                    digest, hash_error = sha256_file(path)
                    if digest:
                        record["sha256"] = digest
                        file_id_material = f"{root_id}\0{rel}\0{digest}".encode("utf-8", "surrogateescape")
                        record["file_id"] = "code-file-" + hashlib.sha256(file_id_material).hexdigest()[:20]
                        if digest in seen_hashes:
                            record["duplicate_of"] = seen_hashes[digest]
                        else:
                            seen_hashes[digest] = record["file_id"]
                    else:
                        record["status"] = "inaccessible"
                        record["analysis_eligible"] = False
                        record.setdefault("errors", []).append(hash_error or "Hashing failed")
                else:
                    record["status"] = "too_large_to_hash"
                    record["analysis_eligible"] = False
                    record["classification_note"] = f"File exceeds max hash bytes ({args.max_hash_bytes}); not read for content analysis"
                    record["file_id"] = "code-file-unhashed-" + hashlib.sha256(f"{root_id}\0{rel}".encode()).hexdigest()[:20]

                if record.get("analysis_eligible") and size <= args.max_analysis_bytes:
                    line_count = count_lines_if_text(path, args.max_analysis_bytes)
                    if line_count is not None:
                        record["line_count"] = line_count
                    elif category not in {"diagram_or_image"}:
                        record["analysis_eligible"] = False
                        record["classification_note"] = "Not treated as text after binary-content check"
                elif record.get("analysis_eligible") and size > args.max_analysis_bytes:
                    record["status"] = "too_large_for_inline_analysis"
                    record["analysis_eligible"] = False
                    record["classification_note"] = f"File exceeds max analysis bytes ({args.max_analysis_bytes}); inspect selectively only if relevant"

            files.append(record)
            lower_name = path.name.lower()
            for ecosystem, patterns in PROJECT_MARKERS.items():
                if any(fnmatch.fnmatch(lower_name, pattern.lower()) for pattern in patterns):
                    project_markers.setdefault(ecosystem, []).append(rel)

    # A deterministic summary is included so the agent can report bounded coverage.
    category_counts = Counter(f.get("category", "unknown") for f in files)
    language_counts = Counter(f.get("language", "unknown") for f in files if f.get("language") not in {"unknown", "asset"})
    status_counts = Counter(f.get("status", "unknown") for f in files)
    for ecosystem in project_markers:
        project_markers[ecosystem].sort()

    return {
        "root_id": root_id,
        "display_name": label,
        "root_locator": f"workspace:{slug(label)}",
        "status": "inventoried" if enumeration_complete else "partially_inventoried",
        "path_note": "The codebase path is intentionally not persisted; resolve this root_id to the user-supplied workspace path during this run.",
        "project_markers": project_markers,
        "files": sorted(files, key=lambda item: item.get("relative_path", "").lower()),
        "excluded_items": sorted(excluded_items, key=lambda item: item["path"].lower()),
        "errors": errors,
        "summary": {
            "candidates": candidates,
            "inventoried": len(files),
            "analysis_eligible": sum(1 for f in files if f.get("analysis_eligible")),
            "sensitive_skipped": status_counts.get("sensitive_skipped", 0),
            "unsupported_or_binary": category_counts.get("unsupported_or_binary", 0) + category_counts.get("diagram_or_image", 0),
            "categories": dict(sorted(category_counts.items())),
            "languages": dict(sorted(language_counts.items())),
            "statuses": dict(sorted(status_counts.items())),
            "excluded": len(excluded_items),
            "errors": len(errors),
            "enumeration_complete": enumeration_complete,
            "max_files": max_files,
            "max_hash_bytes": args.max_hash_bytes,
            "max_analysis_bytes": args.max_analysis_bytes,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", required=True, help="User-designated codebase root; repeat for multiple roots")
    parser.add_argument("--output", required=True, help="Path to write codebase-source-manifest.json")
    parser.add_argument("--root-label", action="append", help="Optional display label, one per --root")
    parser.add_argument("--include", action="append", default=[], help="Optional include glob; repeatable")
    parser.add_argument("--exclude", action="append", default=[], help="Additional relative-path exclude glob; repeatable")
    parser.add_argument("--max-files", type=int, default=50000, help="Maximum inventoried files per root (default: 50000)")
    parser.add_argument("--max-hash-bytes", type=int, default=67108864, help="Maximum bytes to hash per file (default: 64 MiB)")
    parser.add_argument("--max-analysis-bytes", type=int, default=2097152, help="Maximum bytes eligible for basic text/line analysis per file (default: 2 MiB)")
    parser.add_argument("--run-id", default=None, help="Optional pipeline run identifier")
    args = parser.parse_args()

    if args.max_files < 1 or args.max_hash_bytes < 1 or args.max_analysis_bytes < 1:
        parser.error("limits must be positive integers")
    if args.root_label and len(args.root_label) not in {1, len(args.root)}:
        parser.error("provide either one --root-label or one label per --root")

    run_id = args.run_id or "codebase-inventory-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    roots = [inventory_root(root, i, args, run_id) for i, root in enumerate(args.root)]
    status_counts = Counter(root.get("status", "unknown") for root in roots)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "generated_at": utc_now(),
        "source_mode": "codebase",
        "tool": {"name": "inventory_codebase.py", "version": "1.0", "dependencies": "Python standard library only"},
        "policy": {
            "read_only": True,
            "symlinks_followed": False,
            "repository_code_executed": False,
            "secret_candidate_contents_read": False,
            "default_excluded_directories": sorted(DEFAULT_EXCLUDED_DIRS),
            "user_include_patterns": args.include,
            "user_exclude_patterns": args.exclude,
        },
        "roots": roots,
        "summary": {
            "root_count": len(roots),
            "roots_by_status": dict(sorted(status_counts.items())),
            "files": sum(root.get("summary", {}).get("inventoried", 0) for root in roots),
            "analysis_eligible": sum(root.get("summary", {}).get("analysis_eligible", 0) for root in roots),
            "enumeration_complete": all(root.get("summary", {}).get("enumeration_complete", False) for root in roots),
        },
    }

    output = Path(args.output).expanduser().resolve()
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot write manifest: {exc}", file=sys.stderr)
        return 2

    print(json.dumps({"output": str(output), "summary": manifest["summary"]}, indent=2))
    return 0 if manifest["summary"]["enumeration_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
