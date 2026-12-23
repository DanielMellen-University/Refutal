"""Guard the non-installed example's trust and deployment contract."""

from pathlib import Path
import re
import unittest


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "refutal-check.yml"


class WorkflowTemplateTests(unittest.TestCase):
    def test_example_pins_tool_checkout_and_never_evaluates_pr_data(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^  pull_request:$")
        self.assertRegex(text, r"(?m)^permissions:\n  contents: read$")
        self.assertRegex(text, r"(?m)^\s+timeout-minutes: 5$")
        self.assertIn("repository: DanielMellen-University/Refutal", text)
        self.assertIn("ref: ${{ env.REFUTAL_REVIEWED_SHA }}", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("submodules: false", text)
        self.assertIn("python -I -c", text)
        self.assertIn("--config refutal-tool/refutal.toml", text)
        self.assertIn("--check queue-safe --check queue-counterexample", text)
        self.assertIn('--github-summary "$GITHUB_STEP_SUMMARY"', text)
        pins = re.findall(r"(?m)^\s*(?:-\s+)?uses:\s+([a-z-]+/[a-z-]+)@([0-9a-f]+)", text)
        self.assertEqual([name for name, _ in pins], ["actions/checkout", "actions/setup-python"])
        self.assertTrue(all(len(sha) == 40 for _, sha in pins))
        for forbidden in (
            "pull_request_target", "workflow_run", "github.event", "secrets.", "continue-on-error",
            "cache:", "allow-cbmc", "allow-kani", "allow-tlc", "gh pr checkout", "git fetch",
        ):
            self.assertNotIn(forbidden, text)
        self.assertNotIn(".github/workflows", TEMPLATE.as_posix())
