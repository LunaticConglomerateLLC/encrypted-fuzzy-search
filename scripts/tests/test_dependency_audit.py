"""Configuration regressions for the multi-project dependency audit."""

from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]


class DependencyAuditTest(unittest.TestCase):
    def test_audit_scans_the_multi_project_build_and_retains_sbom_on_failure(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/dependency-audit.yml").read_text())
        steps = workflow["jobs"]["audit"]["steps"]
        scan = next(step for step in steps if step.get("name") == "Scan dependencies")
        self.assertIn("dependencyCheckAggregate", scan["run"].split())
        self.assertNotIn("dependencyCheckAnalyze", scan["run"].split())
        sbom = next(step for step in steps if step.get("name") == "Generate CycloneDX SBOM")
        self.assertEqual("always()", sbom["if"])
        self.assertEqual("always()", next(
            step for step in steps if step.get("name") == "Upload dependency reports and SBOM"
        )["if"])

    def test_audit_includes_test_dependencies_without_weakening_the_vulnerability_gate(self):
        build = (ROOT / "build.gradle.kts").read_text()
        self.assertIn("skipTestGroups = false", build)
        self.assertIn('formats = listOf("HTML", "JSON")', build)
        self.assertIn("failBuildOnCVSS = 7.0F", build)

    def test_only_aggregate_scan_disables_gradle_parallel_project_resolution(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/dependency-audit.yml").read_text())
        steps = workflow["jobs"]["audit"]["steps"]
        scan = next(step for step in steps if step.get("name") == "Scan dependencies")
        self.assertIn("--no-parallel", scan["run"].split())
        self.assertNotIn("--dry-run", scan["run"].split())
        self.assertNotIn("--continue", scan["run"].split())
        sbom = next(step for step in steps if step.get("name") == "Generate CycloneDX SBOM")
        self.assertNotIn("--no-parallel", sbom["run"].split())
        self.assertIn("org.gradle.parallel=true", (ROOT / "gradle.properties").read_text())


if __name__ == "__main__":
    unittest.main()
