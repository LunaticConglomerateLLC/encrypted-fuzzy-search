"""Exercise the workflow commands at the process and gh CLI boundaries."""

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from scripts import check_pr_performance_policy as policy
from scripts import publish_release_benchmarks as publisher


ROOT = Path(__file__).resolve().parents[2]


def workflow_command(workflow: str, job: str, name: str) -> list[str]:
    data = yaml.load(
        (ROOT / ".github/workflows" / workflow).read_text(), Loader=yaml.BaseLoader
    )
    step = next(step for step in data["jobs"][job]["steps"] if step.get("name") == name)
    return shlex.split(step["run"])


class ReleaseEntrypointsTest(unittest.TestCase):
    def test_policy_workflow_starts_without_pythonpath_and_reads_changed_files(self):
        command = workflow_command(
            "benchmark-policy.yml", "policy", "Require a current benchmark for relevant changes"
        )
        command[0] = sys.executable
        with tempfile.TemporaryDirectory() as directory:
            gh = Path(directory) / "gh"
            gh.write_text("#!/bin/sh\nprintf 'docs/index.md\\n'\n")
            gh.chmod(0o755)
            environment = {
                "PATH": directory,
                "GITHUB_REPOSITORY": "example/project",
                "PR_NUMBER": "42",
                "PR_HEAD_SHA": "a" * 40,
                "PR_ACTION": "synchronize",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            result = subprocess.run(
                command, cwd=ROOT, env=environment, capture_output=True, text=True
            )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("no performance-relevant paths changed", result.stdout)

    def test_publisher_workflow_starts_without_pythonpath(self):
        command = workflow_command(
            "docs.yml", "publish", "Select the latest merged PR benchmark for this release"
        )
        # Preserve the workflow's entrypoint, replace only runtime arguments.
        command = command[:command.index("--repository")] + ["--help"]
        command[0] = sys.executable
        environment = dict(os.environ)
        environment.pop("PYTHONPATH", None)
        result = subprocess.run(
            command, cwd=ROOT, env=environment, capture_output=True, text=True
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--release-revision", result.stdout)

    def test_publisher_get_query_keeps_empty_and_nonempty_results(self):
        for body in ([], [{"number": 42}]):
            with self.subTest(body=body), patch(
                "scripts.publish_release_benchmarks.subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, json.dumps(body), ""),
            ) as run:
                self.assertEqual(body, publisher.api("example/project", "pulls", state="closed"))
                arguments = run.call_args.args[0]
                self.assertEqual("GET", arguments[arguments.index("--method") + 1])
                self.assertIn("state=closed", arguments)

    def test_policy_reads_all_use_get_including_parameterized_queries(self):
        with patch(
            "scripts.check_pr_performance_policy.subprocess.run",
            side_effect=[
                subprocess.CompletedProcess([], 0, "search-core/src/Search.java\n", ""),
                subprocess.CompletedProcess([], 0, "123\tcompleted\tsuccess\n", ""),
                subprocess.CompletedProcess([], 0, "1\n", ""),
            ],
        ) as run:
            self.assertEqual(["search-core/src/Search.java"], policy.changed_files("repo", "42"))
            self.assertEqual((True, False, True), policy.current_benchmark_state("repo", "a" * 40))
            for call in run.call_args_list:
                arguments = call.args[0]
                self.assertEqual("GET", arguments[arguments.index("--method") + 1])


if __name__ == "__main__":
    unittest.main()
