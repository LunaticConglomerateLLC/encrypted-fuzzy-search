import unittest
from unittest.mock import patch

from scripts.check_pr_performance_policy import (
    RUN_LABEL,
    changed_files,
    current_benchmark_state,
    main,
    policy_message,
)


class PullRequestPerformancePolicyTest(unittest.TestCase):
    def evaluate(self, **overrides):
        values = {
            "relevant": True,
            "draft": False,
            "action": "synchronize",
            "label": "",
            "compare_result": "skipped",
            "artifact_found": False,
        }
        values.update(overrides)
        return policy_message(**values)

    def test_docs_only_and_draft_pull_requests_do_not_require_benchmarks(self) -> None:
        self.assertIsNone(self.evaluate(relevant=False))
        self.assertIsNone(self.evaluate(draft=True))

    def test_applying_benchmark_label_requires_successful_gated_run(self) -> None:
        self.assertIsNone(
            self.evaluate(action="labeled", label=RUN_LABEL, compare_result="success")
        )
        self.assertIn(
            "did not complete successfully",
            self.evaluate(action="labeled", label=RUN_LABEL, compare_result="failure"),
        )

    def test_relevant_changes_require_artifact_for_current_head(self) -> None:
        self.assertIsNone(self.evaluate(artifact_found=True))
        self.assertIn("current head", self.evaluate(artifact_found=False))
        self.assertIn(
            "current head",
            self.evaluate(action="labeled", label="needs-review", artifact_found=False),
        )

    def test_changed_files_reads_api_output_lines(self) -> None:
        with patch("scripts.check_pr_performance_policy.gh", return_value="docs/index.md\nsearch-core/src/Search.java\n"):
            self.assertEqual(
                ["docs/index.md", "search-core/src/Search.java"],
                changed_files("example/project", "42"),
            )

    def test_benchmark_state_distinguishes_artifact_active_run_and_missing_run(self) -> None:
        with patch(
            "scripts.check_pr_performance_policy.gh",
            side_effect=["123\tcompleted\tsuccess\n", "1\n"],
        ):
            self.assertEqual((True, False, True), current_benchmark_state("repo", "a" * 40))
        with patch(
            "scripts.check_pr_performance_policy.gh",
            return_value="123\tin_progress\t\n",
        ):
            self.assertEqual((False, True, True), current_benchmark_state("repo", "a" * 40))
        with patch("scripts.check_pr_performance_policy.gh", return_value=""):
            self.assertEqual((False, False, False), current_benchmark_state("repo", "a" * 40))

    def test_main_passes_docs_only_and_current_head_artifact(self) -> None:
        environment = {
            "GITHUB_REPOSITORY": "example/project",
            "PR_NUMBER": "42",
            "PR_HEAD_SHA": "a" * 40,
            "PR_ACTION": "synchronize",
            "PR_LABEL": "",
        }
        with patch.dict("os.environ", environment, clear=True), patch(
            "scripts.check_pr_performance_policy.gh", return_value="docs/index.md\n"
        ):
            self.assertEqual(0, main())

        environment.update({"PR_ACTION": "labeled", "PR_LABEL": RUN_LABEL})
        with patch.dict("os.environ", environment, clear=True), patch(
            "scripts.check_pr_performance_policy.gh",
            side_effect=[
                "search-core/src/Search.java\n",
                "123\tcompleted\tsuccess\n",
                "1\n",
            ],
        ):
            self.assertEqual(0, main())


if __name__ == "__main__":
    unittest.main()
