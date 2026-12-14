"""Keep the documentation URL, Cloudflare routes and deploy trust boundary aligned."""

import json
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
PUBLIC_PATH = "/encrypted-fuzzy-search"
PUBLIC_URL = "https://wearelunatic.com/encrypted-fuzzy-search/"


class DocumentationDeploymentTest(unittest.TestCase):
    def test_worker_serves_only_the_documentation_path(self) -> None:
        config = json.loads((ROOT / "wrangler.jsonc").read_text())

        self.assertEqual("encrypted-fuzzy-search-docs", config["name"])
        self.assertFalse(config["workers_dev"])
        self.assertEqual(
            [
                {
                    "pattern": "wearelunatic.com/encrypted-fuzzy-search",
                    "zone_name": "wearelunatic.com",
                },
                {
                    "pattern": "wearelunatic.com/encrypted-fuzzy-search/*",
                    "zone_name": "wearelunatic.com",
                },
            ],
            config["routes"],
        )
        self.assertEqual("./site", config["assets"]["directory"])
        self.assertEqual(PUBLIC_PATH, config["assets"]["base_path"])
        self.assertEqual("auto-trailing-slash", config["assets"]["html_handling"])
        self.assertEqual("404-page", config["assets"]["not_found_handling"])

    def test_mkdocs_canonical_url_matches_the_worker_path(self) -> None:
        site_config = yaml.safe_load((ROOT / "mkdocs.yml").read_text())
        self.assertEqual(PUBLIC_URL, site_config["site_url"])

    def test_only_release_tags_can_deploy(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/docs.yml").read_text(), Loader=yaml.BaseLoader
        )
        events = workflow["on"]
        jobs = workflow["jobs"]

        self.assertEqual({"tags": ["v*"]}, events["push"])
        self.assertIn("pull_request", events)
        self.assertIn("workflow_dispatch", events)
        self.assertNotIn("benchmark", jobs)
        condition = jobs["publish"]["if"]
        self.assertIn("refs/tags/v", condition)
        self.assertIn("workflow_dispatch", condition)
        self.assertIn("push", condition)
        self.assertEqual("build", jobs["publish"]["needs"])

        self.assertNotIn("if", jobs["build"])
        for name in ("build",):
            self.assertNotIn("CLOUDFLARE_API_TOKEN", str(jobs[name]))
            self.assertNotIn("CLOUDFLARE_ACCOUNT_ID", str(jobs[name]))
        self.assertNotIn("CLOUDFLARE_API_TOKEN", str(events))

    def test_tag_publish_uses_the_built_site_and_keeps_secrets_in_publish_job(self) -> None:
        workflow_text = (ROOT / ".github/workflows/docs.yml").read_text()
        workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
        jobs = workflow["jobs"]
        deploy = jobs["publish"]

        self.assertEqual("build", deploy["needs"])
        self.assertEqual("read", workflow["permissions"]["contents"])
        self.assertEqual("read", deploy["permissions"]["contents"])
        self.assertEqual("read", deploy["permissions"]["actions"])
        self.assertEqual("read", deploy["permissions"]["pull-requests"])
        self.assertNotIn("pages:", workflow_text.lower())
        self.assertNotIn("actions/deploy-pages", workflow_text)
        self.assertNotIn("actions/upload-pages-artifact", workflow_text)
        self.assertNotIn("actions/configure-pages", workflow_text)

        upload = next(
            step
            for step in jobs["build"]["steps"]
            if step.get("name") == "Upload the built site for tag deployments"
        )
        self.assertEqual("efs-docs-site", upload["with"]["name"])

        steps = deploy["steps"]
        download = next(step for step in steps if step.get("name") == "Download the built site")
        self.assertEqual("efs-docs-site", download["with"]["name"])
        select_benchmark = next(
            step
            for step in steps
            if step.get("name") == "Select the latest merged PR benchmark for this release"
        )
        self.assertEqual("${{ github.token }}", select_benchmark["env"]["GH_TOKEN"])
        self.assertIn("-m scripts.publish_release_benchmarks", select_benchmark["run"])
        self.assertNotIn("scripts.publish_release_benchmarks", str(jobs["build"]))
        node = next(step for step in steps if step.get("name") == "Set up Node.js")
        self.assertEqual("22", node["with"]["node-version"])
        deploy_step = next(
            step for step in steps if step.get("name") == "Deploy static assets to Cloudflare Workers"
        )
        self.assertEqual(
            "npx --yes wrangler@4.148.0 deploy --config wrangler.jsonc",
            deploy_step["run"],
        )
        self.assertEqual(
            "${{ secrets.CLOUDFLARE_API_TOKEN }}",
            deploy_step["env"]["CLOUDFLARE_API_TOKEN"],
        )
        self.assertEqual(
            "${{ secrets.CLOUDFLARE_ACCOUNT_ID }}",
            deploy_step["env"]["CLOUDFLARE_ACCOUNT_ID"],
        )

        verify = next(
            step
            for step in steps
            if step.get("name") == "Verify documentation, published benchmark reports, and root site"
        )
        self.assertIn(PUBLIC_URL, verify["env"]["PUBLISHED_SITE_URL"])
        for path in ("data/comparison.json", "data/language-jmh.json", "data/provenance.json"):
            self.assertIn(path, verify["run"])
        self.assertIn("not-a-real-documentation-page", verify["run"])
        self.assertIn("https://wearelunatic.com/", verify["run"])

        tag_check = next(
            step for step in steps if step.get("name") == "Require release tag to point to a main commit"
        )
        self.assertIn("git merge-base --is-ancestor HEAD origin/main", tag_check["run"])

        artifact_upload = next(
            step
            for step in jobs["build"]["steps"]
            if step.get("name") == "Upload the built site for tag deployments"
        )
        self.assertEqual("startsWith(github.ref, 'refs/tags/v')", artifact_upload["if"])

    def test_release_please_dispatches_docs_for_the_created_tag(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/release-please.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        release_job = workflow["jobs"]["release-please"]
        self.assertEqual("write", workflow["permissions"]["actions"])

        release_step = next(step for step in release_job["steps"] if step.get("id") == "release")
        self.assertEqual("${{ github.token }}", release_step["with"]["token"])

        dispatch = next(
            step
            for step in workflow["jobs"]["dispatch-docs"]["steps"]
            if step.get("name") == "Dispatch documentation publication for the release tag"
        )
        self.assertEqual("needs.release-please.outputs.release_created == 'true'",
                         workflow["jobs"]["dispatch-docs"]["if"])
        self.assertEqual("${{ github.token }}", dispatch["env"]["GH_TOKEN"])
        self.assertEqual("${{ needs.release-please.outputs.tag_name }}", dispatch["env"]["RELEASE_TAG"])
        self.assertEqual('gh workflow run docs.yml --ref "$RELEASE_TAG"', dispatch["run"])

    def test_release_please_dispatches_staging_for_the_created_tag(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/release-please.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        release_job = workflow["jobs"]["release-please"]
        self.assertEqual("write", workflow["permissions"]["actions"])
        dispatch = next(
            step
            for step in workflow["jobs"]["dispatch-library"]["steps"]
            if step.get("name") == "Stage library artifacts for the release tag"
        )
        self.assertEqual("needs.release-please.outputs.release_created == 'true'",
                         workflow["jobs"]["dispatch-library"]["if"])
        self.assertEqual('gh workflow run stage-library.yml --ref "$RELEASE_TAG"', dispatch["run"])

    def test_library_publication_requires_a_release_tag_and_explicit_validation(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/stage-library.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.assertEqual(["workflow_dispatch"], list(workflow["on"]))
        self.assertEqual("read", workflow["permissions"]["contents"])
        job = workflow["jobs"]["stage"]
        self.assertEqual("github.ref_type == 'tag' && startsWith(github.ref_name, 'v')", job["if"])
        self.assertEqual("maven-central-staging", job["environment"])
        self.assertIn("git merge-base --is-ancestor", str(job["steps"]))
        self.assertIn("-m scripts.stage_central_deployment", str(job["steps"]))
        self.assertIn("-m scripts.publish_central_deployment", str(job["steps"]))
        self.assertIn("No manual Central Portal Publish action is required", str(job["steps"]))
        self.assertNotIn("automaticRelease=true", str(job["steps"]))


if __name__ == "__main__":
    unittest.main()
