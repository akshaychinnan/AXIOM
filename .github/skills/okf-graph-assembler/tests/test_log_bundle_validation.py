from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_okf_bundle.py"
SPEC = importlib.util.spec_from_file_location("okf_validator_log_test", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(validator)
INVENTORY_SCRIPT = Path(__file__).resolve().parents[2] / "log-data-discovery" / "scripts" / "inventory_log_sources.py"
WARNING = "SEMANTIC INTERPRETATION NOT PERFORMED"


class LogBundleValidationTests(unittest.TestCase):
    def test_no_spec_bundle_passes_strict_structure_only_with_warning(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            logs.mkdir()
            (logs / "capture.dlt").write_bytes(b"fixture")
            bundle = base / "bundle"
            provenance = bundle / "provenance"
            work = bundle / ".okf-work"
            provenance.mkdir(parents=True)
            work.mkdir()

            subprocess.run([
                sys.executable, str(INVENTORY_SCRIPT),
                "--log-root", str(logs),
                "--log-output", str(work / "log-source-manifest.json"),
                "--spec-output", str(work / "engineering-specification-manifest.json"),
                "--run-id", "test-run",
            ], check=True, capture_output=True, text=True)
            (provenance / "log-source-manifest.json").write_bytes((work / "log-source-manifest.json").read_bytes())
            (provenance / "engineering-specification-manifest.json").write_bytes((work / "engineering-specification-manifest.json").read_bytes())
            (provenance / "dlt-analysis.json").write_text(json.dumps({"files": [{"status": "unsupported", "reason": "No parser in test"}]}), encoding="utf-8")
            (provenance / "log-analysis-summary.json").write_text(json.dumps({
                "run_id": "test-run",
                "analysis_scope": "reusable_system_behavior",
                "format_coverage": {"dlt": {"discovered": 1, "analyzed": 0, "unsupported": 1}},
                "semantic_interpretation": {"status": "not_performed", "warning": WARNING},
                "clock_domains": [],
                "limitations": ["No DLT parser available in this test fixture"],
                "observations": [],
                "recurring_sequences": [],
                "cross_format_correlations": [],
            }), encoding="utf-8")
            (provenance / "extraction-manifest.json").write_text(json.dumps({"schema_version": "1.0", "assets": []}), encoding="utf-8")
            (provenance / "source-inventory.json").write_text(json.dumps({"sources": []}), encoding="utf-8")
            (provenance / "ingestion-report.json").write_text(json.dumps({
                "run_id": "test-run",
                "source_mode": "logs",
                "source_modes": ["logs"],
                "semantic_interpretation": {"status": "not_performed", "warning": WARNING},
            }), encoding="utf-8")
            (bundle / "assets").mkdir()
            (bundle / "index.md").write_text(
                '---\nokf_version: "0.2"\n---\n\n# Vehicle RCA Knowledge Base\n\n## Semantic interpretation\n\n' + WARNING + ": no engineering specifications were supplied.\n",
                encoding="utf-8",
            )

            findings = validator.validate_bundle(bundle, strict=True)
            self.assertEqual(findings.conformance_errors, [])
            self.assertEqual(findings.quality_errors, [])
            self.assertTrue(any("structural-only" in item for item in findings.warnings))

            # The validator must reject semantic claims when no usable spec input exists.
            spec_payload = json.loads((provenance / "engineering-specification-manifest.json").read_text(encoding="utf-8"))
            spec_payload["semantic_interpretation"]["status"] = "performed"
            (provenance / "engineering-specification-manifest.json").write_text(json.dumps(spec_payload), encoding="utf-8")
            inconsistent = validator.validate_bundle(bundle, strict=True)
            self.assertTrue(any("no usable specification input" in item for item in inconsistent.quality_errors))


if __name__ == "__main__":
    unittest.main()
