"""Verify independent release dispatch jobs and execute their actual commands."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]


class ReleaseDispatchTest(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.load(
            (ROOT / ".github/workflows/release-please.yml").read_text(),
            Loader=yaml.BaseLoader,
        )

    def test_dispatch_jobs_depend_only_on_new_release_not_each_other(self):
        jobs = self.workflow["jobs"]
        release = jobs["release-please"]
        self.assertEqual(
            "${{ steps.release.outputs.release_created }}", release["outputs"]["release_created"]
        )
        self.assertEqual("${{ steps.release.outputs.tag_name }}", release["outputs"]["tag_name"])
        for name in ("dispatch-docs", "dispatch-library"):
            job = jobs[name]
            self.assertEqual("release-please", job["needs"])
            self.assertEqual("needs.release-please.outputs.release_created == 'true'", job["if"])
            self.assertNotIn("continue-on-error", job)
            step = job["steps"][0]
            self.assertEqual("${{ needs.release-please.outputs.tag_name }}", step["env"]["RELEASE_TAG"])
            self.assertEqual("${{ github.repository }}", step["env"].get("GH_REPO"))
            self.assertNotIn("continue-on-error", step)

    def test_each_command_reports_failure_without_affecting_the_other_command(self):
        jobs = self.workflow["jobs"]
        for failing in ("docs.yml", "stage-library.yml"):
            with self.subTest(failing=failing), tempfile.TemporaryDirectory() as directory:
                gh = Path(directory) / "gh"
                log = Path(directory) / "calls"
                gh.write_text(
                    "#!/bin/sh\n"
                    '[ "$GH_REPO" = "OWNER/REPOSITORY" ] || exit 2\n'
                    'printf "%s\\n" "$*" >> "$CALL_LOG"\n'
                    '[ "$3" != "$FAIL_WORKFLOW" ]\n'
                )
                gh.chmod(0o755)
                environment = dict(os.environ, PATH=directory, CALL_LOG=str(log),
                                    FAIL_WORKFLOW=failing, RELEASE_TAG="v4.1.0")
                environment.pop("GH_REPO", None)
                for name, workflow in (("dispatch-docs", "docs.yml"),
                                        ("dispatch-library", "stage-library.yml")):
                    step = jobs[name]["steps"][0]
                    command = step["run"]
                    step_environment = dict(environment)
                    if step["env"].get("GH_REPO") == "${{ github.repository }}":
                        step_environment["GH_REPO"] = "OWNER/REPOSITORY"
                    result = subprocess.run(
                        ["/bin/bash", "-e", "-c", command], env=step_environment, cwd=directory,
                        capture_output=True, text=True,
                    )
                    self.assertEqual(int(workflow == failing), result.returncode)
                self.assertEqual(
                    ["workflow run docs.yml --ref v4.1.0",
                     "workflow run stage-library.yml --ref v4.1.0"],
                    log.read_text().splitlines(),
                )


if __name__ == "__main__":
    unittest.main()
