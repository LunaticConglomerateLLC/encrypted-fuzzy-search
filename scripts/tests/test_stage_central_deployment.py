"""Run staging at its process boundary, never against Central Portal."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]


class StageCentralDeploymentTest(unittest.TestCase):
    def run_stage(self, *, resume="", upload_exit=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gradle = root / "gradlew"
            gradle.write_text(
                "#!/bin/sh\n"
                "touch upload-invoked\n"
                "echo 'Uploaded bundle to Central Portal as USER_MANAGED, deployment id: deployment-123'\n"
                f"exit {upload_exit}\n"
            )
            gradle.chmod(0o755)
            environment = dict(os.environ)
            environment.update({
                "CENTRAL_RESUME_DEPLOYMENT_ID": resume,
                "GITHUB_OUTPUT": str(root / "output"),
                "GITHUB_STEP_SUMMARY": str(root / "summary"),
                "PYTHONPATH": str(ROOT),
            })
            result = subprocess.run(
                [sys.executable, "-m", "scripts.stage_central_deployment"],
                cwd=root, env=environment, capture_output=True, text=True,
            )
            return (
                result,
                (root / "upload-invoked").exists(),
                (root / "output").read_text() if (root / "output").exists() else "",
                (root / "summary").read_text() if (root / "summary").exists() else "",
            )

    def test_resume_records_id_without_invoking_upload(self):
        result, uploaded, output, summary = self.run_stage(resume="deployment-existing")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertFalse(uploaded)
        self.assertIn("deployment_id=deployment-existing", output)
        self.assertIn("deployment-existing", summary)
        self.assertIn("--field deployment_id=", summary)
        self.assertIn("validates and publishes automatically", summary)

    def test_upload_records_id_even_if_gradle_exits_after_upload(self):
        for exit_code in (0, 1):
            with self.subTest(exit_code=exit_code):
                result, uploaded, output, summary = self.run_stage(upload_exit=exit_code)
                self.assertEqual(exit_code, result.returncode, result.stderr)
                self.assertTrue(uploaded)
                self.assertIn("deployment_id=deployment-123", output)
                self.assertIn("deployment-123", summary)

    def test_invalid_resume_id_never_invokes_upload_or_writes_outputs(self):
        result, uploaded, output, summary = self.run_stage(resume="bad\ninjected=value")
        self.assertNotEqual(0, result.returncode)
        self.assertFalse(uploaded)
        self.assertEqual("", output)
        self.assertEqual("", summary)

    def test_resume_skips_build_and_signing_but_retains_release_gates(self):
        workflow = yaml.load(
            (ROOT / ".github/workflows/stage-library.yml").read_text(), Loader=yaml.BaseLoader
        )
        self.assertIn("deployment_id", workflow["on"]["workflow_dispatch"]["inputs"])
        job = workflow["jobs"]["stage"]
        self.assertIn("github.ref_type == 'tag'", job["if"])
        self.assertEqual("maven-central-staging", job["environment"])
        for step in job["steps"]:
            if step.get("name") in {
                "Start disposable PostgreSQL test database", "Test release sources",
                "Check artifact-signing credentials are configured",
            }:
                self.assertIn("inputs.deployment_id == ''", step["if"])


if __name__ == "__main__":
    unittest.main()
