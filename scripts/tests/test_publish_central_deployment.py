"""Exercise automatic publication without contacting Central or using real secrets."""

import base64
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import yaml

from scripts import publish_central_deployment as central


ROOT = Path(__file__).resolve().parents[2]
MODULES = ("crypto-core", "language-core", "search-core", "postgres-adapter", "spring-boot-starter")
PACKAGES = [f"pkg:maven/com.wearelunatic/encrypted-fuzzy-search-{module}@4.1.0" for module in MODULES]


def status(state, **changes):
    return {"deploymentId": "deployment-123", "deploymentState": state, "purls": PACKAGES, **changes}


class PublishCentralDeploymentTest(unittest.TestCase):
    def run_states(self, states, **options):
        reader = Mock(side_effect=states)
        publisher = Mock()
        result = central.wait_for_publication(
            "deployment-123", "user-secret", "password-secret", "4.1.0",
            status_reader=reader, publisher=publisher, sleep=lambda _: None,
            **options,
        )
        return result, reader, publisher

    def test_validates_before_publishing_once_and_waits_for_published(self):
        states = ["PENDING", "VALIDATING", "VALIDATED", "VALIDATED", "PUBLISHING", "PUBLISHED"]
        events = []
        reader = Mock(side_effect=lambda *args, **kwargs: status(states.pop(0)))
        publisher = Mock(side_effect=lambda *args, **kwargs: events.append(states[:]))
        result = central.wait_for_publication(
            "deployment-123", "user", "password", "4.1.0",
            status_reader=reader, publisher=publisher, sleep=lambda _: None,
        )
        self.assertEqual("PUBLISHED", result["deploymentState"])
        self.assertEqual([["VALIDATED", "PUBLISHING", "PUBLISHED"]], events)
        publisher.assert_called_once()
        self.assertEqual(6, reader.call_count)

    def test_resume_publishing_or_published_never_requests_publish(self):
        for states in (["PUBLISHING", "PUBLISHED"], ["PUBLISHED"]):
            with self.subTest(states=states):
                result, _, publisher = self.run_states([status(state) for state in states])
                self.assertEqual("PUBLISHED", result["deploymentState"])
                publisher.assert_not_called()

    def test_failed_unknown_and_malformed_status_never_publish(self):
        for response in (status("FAILED"), status("UNKNOWN"), status([]), None, {}):
            with self.subTest(response=response):
                publisher = Mock()
                with self.assertRaises(RuntimeError):
                    central.wait_for_publication(
                        "deployment-123", "user", "password", "4.1.0",
                        status_reader=Mock(return_value=response), publisher=publisher,
                    )
                publisher.assert_not_called()

    def test_wrong_deployment_coordinates_version_or_module_set_never_publish(self):
        for changes in (
            {"deploymentId": "another-deployment"}, {"purls": []},
            {"purls": PACKAGES[:-1]}, {"purls": PACKAGES + [PACKAGES[0]]},
            {"purls": [package.replace("com.wearelunatic", "com.wealunatic") for package in PACKAGES]},
            {"purls": [package.replace("@4.1.0", "@4.0.0") for package in PACKAGES]},
            {"purls": PACKAGES + ["pkg:maven/com.wearelunatic/jmh-benchmarks@4.1.0"]},
        ):
            for state in ("VALIDATED", "PUBLISHING", "PUBLISHED"):
                with self.subTest(changes=changes, state=state):
                    publisher = Mock()
                    with self.assertRaises(RuntimeError):
                        central.wait_for_publication(
                            "deployment-123", "user", "password", "4.1.0",
                            status_reader=Mock(return_value=status(state, **changes)),
                            publisher=publisher,
                            sleep=lambda _: self.fail("Invalid coordinates must fail without waiting"),
                        )
                    publisher.assert_not_called()

    def test_status_transient_errors_retry_but_permanent_errors_do_not(self):
        for error in (HTTPError("url", 503, "private reason", {}, None), URLError("private reason")):
            self.run_states([error, status("VALIDATED"), status("PUBLISHED")])
        for code in (400, 401, 403, 404):
            with self.subTest(code=code):
                with self.assertRaisesRegex(RuntimeError, f"HTTP {code}") as caught:
                    self.run_states([HTTPError("url", code, "private reason", {}, None)])
                self.assertNotIn("private reason", str(caught.exception))

    def test_ambiguous_publication_request_is_not_retried(self):
        for error in (HTTPError("url", 503, "password-secret", {}, None), URLError("password-secret")):
            publisher = Mock(side_effect=error)
            reader = Mock(return_value=status("VALIDATED"))
            with self.assertRaisesRegex(RuntimeError, "resume") as caught:
                central.wait_for_publication(
                    "deployment-123", "user", "password-secret", "4.1.0",
                    status_reader=reader, publisher=publisher,
                )
            self.assertNotIn("password-secret", str(caught.exception))
            publisher.assert_called_once()
            reader.assert_called_once()

    def test_status_and_publication_waits_share_a_bounded_deadline(self):
        now = [0]
        reader = Mock(return_value=status("PENDING"))
        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            central.wait_for_publication(
                "deployment-123", "user", "password", "4.1.0", status_reader=reader,
                sleep=lambda seconds: now.__setitem__(0, now[0] + seconds),
                monotonic=lambda: now[0], timeout_seconds=5,
            )
        self.assertEqual(5, now[0])
        self.assertEqual(5, reader.call_args.kwargs["timeout_seconds"])

    def test_publish_request_uses_documented_post_endpoint_and_bearer_token(self):
        response = Mock()
        response.status = 204
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch.object(central, "urlopen", return_value=response) as open_request:
            central.publish_deployment("deployment-123", "example-user", "example-password")
        request = open_request.call_args.args[0]
        self.assertEqual("POST", request.method)
        self.assertEqual(
            "https://central.sonatype.com/api/v1/publisher/deployment/deployment-123",
            request.full_url,
        )
        token = base64.b64encode(b"example-user:example-password").decode("ascii")
        self.assertEqual(f"Bearer {token}", request.get_header("Authorization"))

    def test_unexpected_publication_response_fails_closed(self):
        response = Mock()
        response.status = 200
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch.object(central, "urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "resume"):
                central.publish_deployment("deployment-123", "user", "password")

    def test_malformed_json_does_not_leak_response_details(self):
        reader = Mock(side_effect=ValueError("private response details"))
        with self.assertRaisesRegex(RuntimeError, "Malformed") as caught:
            central.wait_for_publication(
                "deployment-123", "user", "password", "4.1.0", status_reader=reader,
            )
        self.assertNotIn("private response", str(caught.exception))

    def test_invalid_ids_and_versions_never_call_network(self):
        with patch.object(central, "urlopen") as open_request:
            for deployment_id, version in (
                ("../other", "4.1.0"), ("valid-id", "4.1.0-SNAPSHOT"), ("valid-id", "bad/version"),
            ):
                with self.subTest(deployment_id=deployment_id, version=version):
                    with self.assertRaises(ValueError):
                        central.wait_for_publication(deployment_id, "user", "password", version)
            open_request.assert_not_called()

    def test_cli_starts_without_pythonpath_and_requires_release_inputs(self):
        environment = {key: value for key, value in os.environ.items()
                       if key not in {"PYTHONPATH", "CENTRAL_DEPLOYMENT_ID", "CENTRAL_RELEASE_VERSION",
                                      "MAVEN_CENTRAL_USERNAME", "MAVEN_CENTRAL_PASSWORD"}}
        result = subprocess.run(
            [sys.executable, "-m", "scripts.publish_central_deployment"],
            cwd=ROOT, env=environment, capture_output=True, text=True,
        )
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertIn("Missing", result.stderr)

    def test_workflow_automatically_publishes_then_checks_public_pom_consumer(self):
        workflow = yaml.load(
            (ROOT / ".github/workflows/stage-library.yml").read_text(), Loader=yaml.BaseLoader
        )
        job = workflow["jobs"]["stage"]
        self.assertEqual("maven-central-staging", job["environment"])
        self.assertIn("github.ref_type == 'tag'", job["if"])
        steps = job["steps"]
        publish = next(step for step in steps
                       if "-m scripts.publish_central_deployment" in step.get("run", ""))
        self.assertEqual("${{ steps.stage.outputs.deployment_id }}",
                         publish["env"]["CENTRAL_DEPLOYMENT_ID"])
        self.assertEqual("${{ github.ref_name }}", publish["env"]["CENTRAL_RELEASE_VERSION"])
        consumer = next(step for step in steps
                        if "-p examples/maven-consumer" in step.get("run", ""))
        self.assertLess(steps.index(publish), steps.index(consumer))
        self.assertNotIn("efsRepository", consumer["run"])
        self.assertIn("automaticRelease = false", (ROOT / "build.gradle.kts").read_text())


if __name__ == "__main__":
    unittest.main()
