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

    def test_only_main_pushes_and_dispatches_can_deploy(self) -> None:
        workflow = yaml.load(
            (ROOT / ".github/workflows/docs.yml").read_text(), Loader=yaml.BaseLoader
        )
        events = workflow["on"]
        jobs = workflow["jobs"]

        self.assertEqual({"branches": ["main"]}, events["push"])
        self.assertIn("pull_request", events)
        self.assertIn("workflow_dispatch", events)
        for name in ("benchmark", "build-site", "deploy"):
            condition = jobs[name]["if"]
            self.assertIn("refs/heads/main", condition)
            self.assertIn("workflow_dispatch", condition)
            self.assertIn("push", condition)

        self.assertIn("pull_request", jobs["validate"]["if"])
        for name in ("validate", "benchmark", "build-site"):
            self.assertNotIn("CLOUDFLARE_API_TOKEN", str(jobs[name]))
            self.assertNotIn("CLOUDFLARE_ACCOUNT_ID", str(jobs[name]))

    def test_deploy_uses_the_built_site_and_keeps_cloudflare_secrets_in_deploy_job(self) -> None:
        workflow_text = (ROOT / ".github/workflows/docs.yml").read_text()
        workflow = yaml.load(workflow_text, Loader=yaml.BaseLoader)
        jobs = workflow["jobs"]
        deploy = jobs["deploy"]

        self.assertEqual("benchmark", jobs["build-site"]["needs"])
        self.assertEqual("build-site", deploy["needs"])
        self.assertEqual("read", workflow["permissions"]["contents"])
        self.assertEqual("read", deploy["permissions"]["contents"])
        self.assertNotIn("pages:", workflow_text.lower())
        self.assertNotIn("actions/deploy-pages", workflow_text)
        self.assertNotIn("actions/upload-pages-artifact", workflow_text)
        self.assertNotIn("actions/configure-pages", workflow_text)

        upload = next(
            step
            for step in jobs["build-site"]["steps"]
            if step.get("name") == "Upload the built site for deployment"
        )
        self.assertEqual("efs-docs-site", upload["with"]["name"])

        steps = deploy["steps"]
        download = next(step for step in steps if step.get("name") == "Download the built site")
        self.assertEqual("efs-docs-site", download["with"]["name"])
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

        verify = next(step for step in steps if step.get("name") == "Verify documentation, reports, and root site")
        self.assertIn(PUBLIC_URL, verify["env"]["PUBLISHED_SITE_URL"])
        self.assertIn("data/latest.json", verify["run"])
        self.assertIn("data/language-jmh.json", verify["run"])
        self.assertIn("not-a-real-documentation-page", verify["run"])
        self.assertIn("https://wearelunatic.com/", verify["run"])


if __name__ == "__main__":
    unittest.main()
