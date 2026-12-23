import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_cli import invoke
from test_repo_run import wiretap_source


class RepoCliTests(unittest.TestCase):
    def test_builtin_adapter_inventory_and_explicit_selection(self):
        listing = invoke("repo", "list", "--json")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        data = json.loads(listing.stdout)
        self.assertEqual(len(data["targets"]), 7)
        self.assertEqual(data["version"], 1)
        missing = invoke("repo", "plan", "wiretap")
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("--workspace", missing.stderr)

    def test_monolith_offline_plan_explains_skip_without_building(self):
        fixture = Path(__file__).resolve().parent / "repo_fixtures" / "cpp"
        args = ("monolith", "--workspace", fixture, "--json")
        plan = invoke("repo", "plan", *args)
        self.assertEqual(plan.returncode, 0, plan.stderr)
        info = json.loads(plan.stdout)
        self.assertIn("downloads stb_image.h", info["missing"][0])
        checked = invoke("repo", "check", *args, "--approve-sha256", info["source"]["sha256"])
        self.assertEqual(checked.returncode, 0, checked.stderr)
        output = json.loads(checked.stdout)
        self.assertEqual(output["outcome"], "skipped")
        self.assertIn("reviewed offline recipe", output["reason"])
        self.assertEqual(output["stages"], [])
        self.assertFalse((fixture / "build").exists())

    def test_plan_and_unapproved_check_leave_worktree_untouched(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            wiretap_source(root)
            args = ("wiretap", "--workspace", root, "--json")
            plan = invoke("repo", "plan", *args)
            self.assertEqual(plan.returncode, 0, plan.stderr)
            self.assertEqual(json.loads(plan.stdout)["source"]["files"], 2)
            skipped = invoke("repo", "check", *args)
            self.assertEqual(skipped.returncode, 0, skipped.stderr)
            self.assertEqual(json.loads(skipped.stdout)["outcome"], "skipped")
            error = invoke("repo", "check", *args, "--approve-sha256", "0" * 64)
            self.assertEqual(error.returncode, 2)
            self.assertEqual(json.loads(error.stdout)["outcome"], "error")
            self.assertFalse((root / "build").exists())
