"""Smoke tests for the read-only codebase inventory helper (stdlib only)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "inventory_codebase.py"


class InventoryCodebaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.output = self.base / "out" / "manifest.json"
        (self.repo / "src").mkdir()
        (self.repo / "tests").mkdir()
        (self.repo / "vendor").mkdir()
        (self.repo / "src" / "main.py").write_text("def main():\n    return 1\n", encoding="utf-8")
        (self.repo / "tests" / "test_main.py").write_text("def test_main():\n    assert True\n", encoding="utf-8")
        (self.repo / "vendor" / "vendored.py").write_text("not ours\n", encoding="utf-8")
        (self.repo / ".env").write_text("TOKEN=secret-value\n", encoding="utf-8")
        (self.repo / "credentials.json").write_text('{"token":"secret-value"}\n', encoding="utf-8")
        (self.repo / "README.md").write_text("# Sample\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_inventory(self, *extra: str) -> dict:
        command = [
            sys.executable, str(SCRIPT), "--root", str(self.repo),
            "--output", str(self.output), "--run-id", "test-run", *extra,
        ]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertIn(completed.returncode, (0, 1), completed.stderr)
        self.assertTrue(self.output.exists(), completed.stderr)
        return json.loads(self.output.read_text(encoding="utf-8"))

    def test_inventory_and_sensitive_file_policy(self) -> None:
        manifest = self.run_inventory()
        root = manifest["roots"][0]
        by_path = {item["relative_path"]: item for item in root["files"]}
        self.assertIn("src/main.py", by_path)
        self.assertIn("tests/test_main.py", by_path)
        self.assertEqual(by_path[".env"]["status"], "sensitive_skipped")
        self.assertNotIn("sha256", by_path[".env"])
        self.assertEqual(by_path["credentials.json"]["status"], "sensitive_skipped")
        self.assertNotIn("sha256", by_path["credentials.json"])
        self.assertNotIn("secret-value", self.output.read_text(encoding="utf-8"))

    def test_default_vendor_exclusion_and_file_ids(self) -> None:
        manifest = self.run_inventory()
        root = manifest["roots"][0]
        paths = {item["relative_path"] for item in root["files"]}
        self.assertNotIn("vendor/vendored.py", paths)
        self.assertTrue(any(item["path"] == "vendor" for item in root["excluded_items"]))
        source = next(item for item in root["files"] if item["relative_path"] == "src/main.py")
        self.assertTrue(source["file_id"].startswith("code-file-"))
        self.assertEqual(len(source["sha256"]), 64)

    def test_symlink_is_not_followed(self) -> None:
        target = self.base / "outside.txt"
        target.write_text("outside", encoding="utf-8")
        link = self.repo / "outside-link"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are unavailable on this platform")
        manifest = self.run_inventory()
        root = manifest["roots"][0]
        self.assertNotIn("outside-link", {item["relative_path"] for item in root["files"]})
        self.assertTrue(any(item["path"] == "outside-link" and item["reason"] == "symlink_or_junction_not_followed_by_default" for item in root["excluded_items"]))

    def test_duplicate_content_retains_two_file_records(self) -> None:
        (self.repo / "src" / "copy.py").write_text("def main():\n    return 1\n", encoding="utf-8")
        manifest = self.run_inventory()
        root = manifest["roots"][0]
        records = [item for item in root["files"] if item["relative_path"].startswith("src/")]
        self.assertEqual(len(records), 2)
        self.assertTrue(any("duplicate_of" in item for item in records))

    def test_multiple_explicit_roots(self) -> None:
        second = self.base / "second"
        second.mkdir()
        (second / "app.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
        command = [
            sys.executable, str(SCRIPT), "--root", str(self.repo), "--root", str(second),
            "--output", str(self.output), "--run-id", "test-run",
        ]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        manifest = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(manifest["summary"]["root_count"], 2)
        self.assertEqual(len({root["root_id"] for root in manifest["roots"]}), 2)


if __name__ == "__main__":
    unittest.main()
