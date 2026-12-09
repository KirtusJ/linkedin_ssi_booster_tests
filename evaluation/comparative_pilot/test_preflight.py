"""Synthetic unit tests of the source checker; not an SSI or ACR efficacy test."""
import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import preflight as p


def draft():
    return {"baseline": {"commit": p.BASE_COMMIT, "tree": p.BASE_TREE},
            "treatment": {"commit": p.ACR_COMMIT, "specification_sha256": p.ACR_PINS["method/MODULES/01_Core/SOURCE/Specification.md"],
                          "selected_specialists": [], "pcp_os": False},
            "status": "PREPARATION_ONLY", "comparison_execution_authorized": False, "results": [],
            "pilot": {"task_slots": [{"id": "T01"}, {"id": "T02"}], "arms": ["ordinary", "acr"],
                      "repetitions_per_task_arm": 2, "planned_assigned_attempts": 8, "spend_authorized": False},
            "readiness": {"environment_reproduced": False}}


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "m.json"
        self.m = draft()

    def inspect(self):
        self.path.write_text(json.dumps(self.m), encoding="utf-8")
        return p.inspect_manifest(self.path)

    def test_valid_draft_is_not_authority(self):
        r = self.inspect()
        self.assertEqual(r["status"], "PASS")
        self.assertTrue(r["readiness_claims_are_not_verified_authority"])

    def test_duplicate_slot(self):
        self.m["pilot"]["task_slots"][1]["id"] = "T01"
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_wrong_count(self):
        self.m["pilot"]["planned_assigned_attempts"] = 9
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_boolean_repetitions_rejected(self):
        self.m["pilot"].update(repetitions_per_task_arm=True, planned_assigned_attempts=4)
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_modified_core_pin(self):
        self.m["treatment"]["specification_sha256"] = "0" * 64
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_added_specialist(self):
        self.m["treatment"]["selected_specialists"] = ["acr.statistics"]
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_spend_flag(self):
        self.m["pilot"]["spend_authorized"] = True
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_results_not_empty(self):
        self.m["results"] = [{}]
        self.assertEqual(self.inspect()["status"], "FAIL")

    def test_invalid_json(self):
        self.path.write_text("not json")
        self.assertEqual(p.inspect_manifest(self.path)["status"], "FAIL")

    def test_successful_source_preflight_still_holds(self):
        self.inspect()
        self.m["readiness"]["environment_reproduced"] = True
        self.inspect()
        out = io.StringIO()
        with patch.object(p, "checkout", return_value={"status": "PASS"}), patch.object(p, "core_bytes", return_value={"status": "PASS"}), contextlib.redirect_stdout(out):
            code = p.main(["--manifest", str(self.path)])
        r = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(r["technical_sources_qualified"])
        self.assertEqual(r["decision"], "HOLD")
        self.assertFalse(r["pilot_authorized_by_this_tool"])
        self.assertFalse(r["baseline_suite_executed"])

    def test_absent_checkouts_hold(self):
        self.inspect()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = p.main(["--manifest", str(self.path)])
        r = json.loads(out.getvalue())
        self.assertEqual(code, 1)
        self.assertFalse(r["technical_sources_qualified"])
        self.assertEqual(r["checks"]["baseline_checkout"]["status"], "NOT_CHECKED")


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.command("init", "-q")
        (self.root / "a.txt").write_bytes(b"original\n")
        (self.root / ".gitignore").write_text("cache/\n")
        self.command("add", ".")
        self.command("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        self.commit = p.git(self.root, "rev-parse", "HEAD").decode().strip()
        self.tree = p.git(self.root, "rev-parse", "HEAD^{tree}").decode().strip()

    def command(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def check(self, commit=None, tree=None):
        return p.checkout(self.root, commit or self.commit, tree or self.tree)

    def test_clean_exact_checkout(self):
        r = self.check()
        self.assertEqual(r["status"], "PASS", r)
        self.assertEqual(r["checked_blobs"], 2)

    def test_wrong_tree(self):
        self.assertEqual(self.check(tree="0" * 40)["status"], "FAIL")

    def test_wrong_commit(self):
        self.assertEqual(self.check(commit="0" * 40)["status"], "FAIL")

    def test_tracked_edit(self):
        (self.root / "a.txt").write_text("tamper")
        self.assertEqual(self.check()["status"], "FAIL")

    def test_assume_unchanged_edit(self):
        self.command("update-index", "--assume-unchanged", "a.txt")
        (self.root / "a.txt").write_text("tamper")
        self.assertIn("tracked byte mismatch: a.txt", self.check()["problems"])

    def test_untracked_file(self):
        (self.root / "foreign").write_text("unexpected")
        self.assertEqual(self.check()["status"], "FAIL")

    def test_ignored_file(self):
        (self.root / "cache").mkdir()
        (self.root / "cache" / "file").write_text("ignored")
        self.assertEqual(self.check()["status"], "FAIL")

    def test_symlink_replacement(self):
        f = self.root / "a.txt"
        f.unlink()
        f.symlink_to(self.root / ".gitignore")
        self.assertEqual(self.check()["status"], "FAIL")


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.content = "method/spec.md"
        self.write(self.content, b"sample\n")
        self.write("LICENSE.md", b"fixture license\n")
        desc = {"component_id": "acr.core", "version": "1.0", "files": {"spec.md": p.sha256(b"sample\n")}}
        self.write(p.DESCRIPTOR, json.dumps(desc).encode())
        self.pins = {x: p.sha256((self.root / x).read_bytes()) for x in [self.content, p.DESCRIPTOR, "LICENSE.md"]}

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def test_exact_fixture_bytes(self):
        self.assertEqual(p.core_bytes(self.root, self.pins)["status"], "PASS")

    def test_changed_source(self):
        self.write(self.content, b"sample without newline")
        self.assertEqual(p.core_bytes(self.root, self.pins)["status"], "FAIL")

    def test_missing_license(self):
        (self.root / "LICENSE.md").unlink()
        self.assertEqual(p.core_bytes(self.root, self.pins)["status"], "FAIL")

    def test_descriptor_mapping_mismatch_even_if_hash_matches(self):
        self.write(p.DESCRIPTOR, json.dumps({"component_id": "acr.core", "version": "1.0", "files": {}}).encode())
        self.pins[p.DESCRIPTOR] = p.sha256((self.root / p.DESCRIPTOR).read_bytes())
        r = p.core_bytes(self.root, self.pins)
        self.assertFalse(r["descriptor_mapping_matches"])
        self.assertEqual(r["status"], "FAIL")

    def test_traversal(self):
        with self.assertRaises(ValueError):
            p.safe_regular(self.root, "../outside")

    def test_symlink(self):
        path = self.root / self.content
        path.unlink()
        path.symlink_to(self.root / "LICENSE.md")
        self.assertEqual(p.core_bytes(self.root, self.pins)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
