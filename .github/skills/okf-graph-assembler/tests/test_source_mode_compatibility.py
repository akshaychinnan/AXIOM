from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_okf_bundle.py"
SPEC = importlib.util.spec_from_file_location("okf_validator", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(validator)


class SourceModeCompatibilityTests(unittest.TestCase):
    def test_old_documents_report_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            provenance = Path(temp)
            (provenance / "ingestion-report.json").write_text(
                json.dumps({"source_mode": "documents", "source_modes": ["documents"]}),
                encoding="utf-8",
            )
            self.assertEqual(validator.detect_source_modes(provenance), ["documents"])

    def test_old_codebase_manifest_fallback_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            provenance = Path(temp)
            (provenance / "codebase-source-manifest.json").write_text("{}", encoding="utf-8")
            self.assertEqual(validator.detect_source_modes(provenance), ["codebase"])

    def test_legacy_confluence_fallback_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            provenance = Path(temp)
            self.assertEqual(validator.detect_source_modes(provenance), ["confluence"])

    def test_legacy_bundle_does_not_require_axiom_metadata_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            provenance = base / "provenance"
            provenance.mkdir()
            self.assertFalse((provenance / "axiom-manifest.json").exists())
            findings = validator.validate_bundle(base, strict=False)
            self.assertFalse(any("AXIOM metadata is required" in item for item in findings.quality_errors))

    def test_new_axiom_manifest_is_validated_when_present(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            provenance = base / "provenance"
            provenance.mkdir()
            manifest = {
                "metadata_schema_version": "1.0",
                "product": {"name": "AXIOM", "full_name": "Agentic eXtraction, Interpretation, Organization & Mapping"},
                "generator": {"agent_name": "AXIOM", "process_actor": "process:axiom"},
                "knowledge_format": {"name": "Open Knowledge Format", "abbreviation": "OKF", "version": "0.2"},
                "created_at": "2026-12-12T23:00:00+05:30",
                "source_modes": ["documents"],
                "output_directory_name": "AXIOM-Knowledge-Base",
                "compatibility": {"legacy_internal_identifiers_preserved": True}
            }
            (provenance / "axiom-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            findings = validator.validate_bundle(base, strict=False, require_axiom_metadata=True)
            self.assertEqual(findings.quality_errors, [])

    def test_new_axiom_bundle_requires_manifest_when_requested(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "provenance").mkdir()
            findings = validator.validate_bundle(base, strict=False, require_axiom_metadata=True)
            self.assertTrue(any("axiom-manifest.json is missing" in item for item in findings.quality_errors))

    def test_logs_mode_is_discovered_from_report_or_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            provenance = Path(temp)
            (provenance / "ingestion-report.json").write_text(
                json.dumps({"source_modes": ["logs", "codebase"]}), encoding="utf-8"
            )
            self.assertEqual(validator.detect_source_modes(provenance), ["logs", "codebase"])
        with tempfile.TemporaryDirectory() as temp:
            provenance = Path(temp)
            (provenance / "log-source-manifest.json").write_text("{}", encoding="utf-8")
            self.assertEqual(validator.detect_source_modes(provenance), ["logs"])


if __name__ == "__main__":
    unittest.main()
