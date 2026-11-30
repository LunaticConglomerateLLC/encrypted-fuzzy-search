"""Tests for the Central Portal validation waiter."""

import base64
import io
import unittest
from unittest.mock import patch

from scripts.wait_for_central_validation import read_status, wait_for_validation


class CentralValidationTest(unittest.TestCase):
    def test_reads_status_with_bearer_user_token(self) -> None:
        response = io.BytesIO(b'{"deploymentState":"VALIDATED"}')
        response.__enter__ = lambda: response
        response.__exit__ = lambda *_: None
        with patch("scripts.wait_for_central_validation.urlopen", return_value=response) as open_url:
            result = read_status("deployment-123", "token-user", "token-password")

        request = open_url.call_args.args[0]
        expected_token = base64.b64encode(b"token-user:token-password").decode("ascii")
        self.assertEqual("POST", request.method)
        self.assertEqual(
            f"Bearer {expected_token}", request.get_header("Authorization")
        )
        self.assertIn("id=deployment-123", request.full_url)
        self.assertEqual("VALIDATED", result["deploymentState"])

    def test_waits_for_pending_deployment_then_returns_validated_state(self) -> None:
        statuses = iter(
            [
                {"deploymentState": "PENDING"},
                {"deploymentState": "VALIDATING"},
                {"deploymentState": "VALIDATED", "purls": ["pkg:maven/com.wealunatic/example@1.2.3"]},
            ]
        )
        sleeps = []

        result = wait_for_validation(
            "deployment-123",
            "user",
            "password",
            status_reader=lambda *_: next(statuses),
            sleep=sleeps.append,
            monotonic=lambda: 0,
        )

        self.assertEqual("VALIDATED", result["deploymentState"])
        self.assertEqual([10, 10], sleeps)

    def test_fails_with_validation_errors(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "signature is invalid"):
            wait_for_validation(
                "deployment-123",
                "user",
                "password",
                status_reader=lambda *_: {
                    "deploymentState": "FAILED",
                    "errors": ["signature is invalid"],
                },
            )

    def test_fails_if_portal_publishes_without_owner_action(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "must remain user-managed"):
            wait_for_validation(
                "deployment-123",
                "user",
                "password",
                status_reader=lambda *_: {"deploymentState": "PUBLISHED"},
            )

    def test_fails_after_validation_timeout(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            wait_for_validation(
                "deployment-123",
                "user",
                "password",
                status_reader=lambda *_: {"deploymentState": "PENDING"},
                sleep=lambda _: None,
                monotonic=iter([0, 11]).__next__,
                timeout_seconds=10,
            )


if __name__ == "__main__":
    unittest.main()
