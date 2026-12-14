"""Run the trusted policy workflow command across its process and gh boundaries."""

import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/benchmark-policy.yml"
REVISION = "a" * 40


class PolicyEntrypointTest(unittest.TestCase):
    def workflow(self):
        return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)

    def run_policy(self, *, relevant, artifact):
        step = next(
            step for step in self.workflow()["jobs"]["policy"]["steps"]
            if step.get("name") == "Require a current benchmark for relevant changes"
        )
        command = shlex.split(step["run"])
        command[0] = sys.executable
        with tempfile.TemporaryDirectory() as directory:
            gh = Path(directory) / "gh"
            log = Path(directory) / "calls.log"
            gh.write_text(
                "#!/bin/sh\n"
                'printf "%s\\n" "$*" >> "$GH_CALL_LOG"\n'
                '[ "$1" = api ] && [ "$2" = --method ] && [ "$3" = GET ] || exit 64\n'
                'case "$*" in\n'
                '  *pulls/42/files*) printf "%s\\n" "$TEST_CHANGED_FILE" ;;\n'
                '  *actions/workflows/benchmark-pr.yml/runs*)\n'
                '    case "$*" in *"head_sha=$PR_HEAD_SHA"*) ;; *) exit 65 ;; esac\n'
                '    printf "123\\tcompleted\\tsuccess\\n" ;;\n'
                '  *actions/runs/123/artifacts*) printf "%s\\n" "$TEST_ARTIFACT_COUNT" ;;\n'
                "  *) exit 66 ;;\n"
                "esac\n"
            )
            gh.chmod(0o755)
            environment = {
                "PATH": directory,
                "GITHUB_REPOSITORY": "example/project",
                "PR_NUMBER": "42",
                "PR_HEAD_SHA": REVISION,
                "PR_ACTION": "synchronize",
                "PYTHONDONTWRITEBYTECODE": "1",
                "GH_CALL_LOG": str(log),
                "TEST_CHANGED_FILE": "search-core/src/Search.java" if relevant else "docs/index.md",
                "TEST_ARTIFACT_COUNT": "1" if artifact else "0",
            }
            self.assertNotIn("PYTHONPATH", environment)
            result = subprocess.run(
                command, cwd=ROOT, env=environment, capture_output=True, text=True
            )
            calls = log.read_text().splitlines() if log.exists() else []
        return result, calls

    def test_workflow_starts_without_pythonpath_for_docs_only_changes(self):
        result, calls = self.run_policy(relevant=False, artifact=False)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("no performance-relevant paths changed", result.stdout)
        self.assertEqual(1, len(calls))

    def test_relevant_changes_require_exact_head_get_queries_and_artifact(self):
        result, calls = self.run_policy(relevant=True, artifact=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("current pull request head has a valid benchmark", result.stdout)
        self.assertEqual(3, len(calls))
        self.assertTrue(all(call.startswith("api --method GET ") for call in calls))
        self.assertIn(f"head_sha={REVISION}", calls[1])
        self.assertIn("event=pull_request", calls[1])
        self.assertIn(".expired == false", calls[2])

    def test_missing_unexpired_artifact_still_fails_closed(self):
        result, calls = self.run_policy(relevant=True, artifact=False)
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn("no successful benchmark artifact for its current head", result.stderr)
        self.assertEqual(3, len(calls))

    def test_workflow_keeps_trusted_base_and_read_only_token(self):
        workflow = self.workflow()
        self.assertEqual({"pull_request_target"}, set(workflow["on"]))
        self.assertEqual(
            {"actions": "read", "contents": "read", "pull-requests": "read"},
            workflow["permissions"],
        )
        checkout = next(
            step for step in workflow["jobs"]["policy"]["steps"]
            if step.get("uses", "").startswith("actions/checkout@")
        )
        self.assertEqual(
            "${{ github.event.pull_request.base.sha }}", checkout["with"]["ref"]
        )
        self.assertNotIn("secrets.", WORKFLOW.read_text())


if __name__ == "__main__":
    unittest.main()
