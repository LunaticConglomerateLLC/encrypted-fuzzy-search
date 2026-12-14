import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]


class BenchmarkWorkflowTest(unittest.TestCase):
    def test_expensive_comparison_runs_only_for_label_and_waits_for_environment_review(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/benchmark-pr.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.assertEqual(
            ["opened", "synchronize", "reopened", "ready_for_review", "labeled", "unlabeled"],
            workflow["on"]["pull_request"]["types"],
        )
        compare = workflow["jobs"]["compare"]
        self.assertIn("run-performance", compare["if"])
        self.assertEqual("benchmark-review", compare["environment"])
        self.assertEqual("90", next(
            step["with"]["retention-days"]
            for step in compare["steps"]
            if step.get("uses", "").startswith("actions/upload-artifact")
        ))

    def test_expensive_workflow_has_no_pull_request_write_permissions(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/benchmark-pr.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.assertEqual({"contents": "read"}, workflow["permissions"])

    def test_policy_uses_only_base_branch_code_and_read_only_token(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/benchmark-policy.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.assertIn("pull_request_target", workflow["on"])
        policy = workflow["jobs"]["policy"]
        self.assertEqual("Performance benchmark policy", policy["name"])
        checkout = next(
            step for step in policy["steps"] if step.get("uses", "").startswith("actions/checkout")
        )
        self.assertEqual("${{ github.event.pull_request.base.sha }}", checkout["with"]["ref"])
        self.assertNotIn("head.sha", checkout["with"]["ref"])
        self.assertEqual("read", workflow["permissions"]["actions"])
        self.assertEqual("read", workflow["permissions"]["pull-requests"])


if __name__ == "__main__":
    unittest.main()
