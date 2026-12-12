from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional, Tuple

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "inventory_log_sources.py"


class InventoryLogSourcesTests(unittest.TestCase):
    def run_inventory(self, log_root: Path, output: Path, spec_root: Optional[Path] = None) -> Tuple[dict, dict]:
        log_manifest = output / "log-source-manifest.json"
        spec_manifest = output / "engineering-specification-manifest.json"
        command = [
            sys.executable, str(SCRIPT), "--log-root", str(log_root),
            "--log-output", str(log_manifest), "--spec-output", str(spec_manifest),
            "--run-id", "test-run",
        ]
        if spec_root is not None:
            command += ["--spec-root", str(spec_root)]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertIn(result.returncode, (0, 1), msg=result.stderr)
        return json.loads(log_manifest.read_text()), json.loads(spec_manifest.read_text())

    def test_inventories_supported_log_formats_and_missing_specs_warning(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            logs.mkdir()
            (logs / "vehicle.dlt").write_bytes(b"DLT sample")
            (logs / "drive.mf4").write_bytes(b"MF4 sample")
            (logs / "ethernet.pcapng").write_bytes(b"PCAPNG sample")
            with self.subTest("output"):
                log, spec = self.run_inventory(logs, base / "out")
            self.assertEqual(log["summary"]["dlt_files"], 1)
            self.assertEqual(log["summary"]["mf4_mdf_files"], 1)
            self.assertEqual(log["summary"]["pcap_files"], 1)
            self.assertEqual(spec["input_status"], "not_provided")
            self.assertEqual(spec["semantic_interpretation"]["status"], "not_performed")
            self.assertIn("No usable engineering specification", spec["semantic_interpretation"]["reason"])

    def test_spec_candidates_are_not_treated_as_verified_semantics(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            specs = base / "specs"
            logs.mkdir()
            specs.mkdir()
            (logs / "a.dlt").write_bytes(b"dlt")
            (specs / "vehicle.arxml").write_text("<AUTOSAR/>", encoding="utf-8")
            (specs / "network.dbc").write_text("VERSION \"\"", encoding="utf-8")
            _, spec = self.run_inventory(logs, base / "out", specs)
            self.assertEqual(spec["input_status"], "provided")
            self.assertEqual(spec["semantic_interpretation"]["status"], "candidate_specs_present_unverified")
            self.assertTrue(spec["semantic_interpretation"]["specification_presence_is_not_compatibility_proof"])
            self.assertEqual(spec["summary"]["arxml_candidates"], 1)
            self.assertEqual(spec["summary"]["dbc_candidates"], 1)


    def test_empty_or_unusable_supplied_spec_root_is_not_marked_provided(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            specs = base / "specs"
            logs.mkdir()
            specs.mkdir()
            (logs / "a.dlt").write_bytes(b"dlt")
            (specs / "random.bin").write_bytes(b"not a specification")
            _, spec = self.run_inventory(logs, base / "out", specs)
            self.assertEqual(spec["input_status"], "provided_but_no_usable_candidates")
            self.assertEqual(spec["semantic_interpretation"]["status"], "not_performed")
            self.assertIn("no usable specification candidates", spec["semantic_interpretation"]["reason"])

    def test_duplicates_are_retained_with_primary_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            logs.mkdir()
            (logs / "one.dlt").write_bytes(b"same")
            (logs / "two.dlt").write_bytes(b"same")
            log, _ = self.run_inventory(logs, base / "out")
            duplicates = [item for item in log["files"] if item["status"] == "duplicate"]
            self.assertEqual(len(duplicates), 1)
            self.assertTrue(duplicates[0]["duplicate_of"].startswith("log-"))

    def test_symlinks_are_not_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            outside = base / "outside"
            logs.mkdir()
            outside.mkdir()
            (outside / "hidden.dlt").write_bytes(b"should not be read")
            try:
                (logs / "linked.dlt").symlink_to(outside / "hidden.dlt")
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not available")
            log, _ = self.run_inventory(logs, base / "out")
            self.assertTrue(any(item["status"] == "skipped_symlink" for item in log["files"]))
            self.assertEqual(log["summary"]["recognized_log_files"], 0)

    def test_exclude_path_prevents_scanning_output_subtree(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "logs"
            output = logs / "OKF-RCA-Knowledge-Base"
            output.mkdir(parents=True)
            (output / "old.dlt").write_bytes(b"do not re-ingest")
            (logs / "new.dlt").write_bytes(b"new capture")
            log_manifest = base / "log.json"
            spec_manifest = base / "spec.json"
            result = subprocess.run([
                sys.executable, str(SCRIPT), "--log-root", str(logs),
                "--log-output", str(log_manifest), "--spec-output", str(spec_manifest),
                "--exclude-path", str(output), "--run-id", "exclude-test",
            ], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            log = json.loads(log_manifest.read_text())
            self.assertEqual(log["summary"]["recognized_log_files"], 1)
            self.assertTrue(any("OKF-RCA-Knowledge-Base" in item.get("path", "") and item.get("status") == "skipped_by_policy" for item in log["files"]))
            self.assertFalse(any("OKF-RCA-Knowledge-Base" in item.get("path", "") and item.get("status") in {"inventoried", "duplicate", "too_large_to_hash"} for item in log["files"]))

    def test_symlink_root_is_not_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "actual"
            target.mkdir()
            (target / "a.dlt").write_bytes(b"not followed")
            link = base / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not available")
            log, _ = self.run_inventory(link, base / "out")
            self.assertEqual(log["roots"][0]["status"], "symlink_root_not_followed")
            self.assertEqual(log["summary"]["recognized_log_files"], 0)

    def test_absolute_input_root_is_not_persisted(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            logs = base / "private-root-name"
            logs.mkdir()
            (logs / "one.dlt").write_bytes(b"data")
            log, spec = self.run_inventory(logs, base / "out")
            serialized = json.dumps({"log": log, "spec": spec})
            self.assertNotIn(str(logs), serialized)


if __name__ == "__main__":
    unittest.main()
