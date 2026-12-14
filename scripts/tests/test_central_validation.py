"""Tests for the Central Portal validation waiter."""

import base64
import io
import unittest
from urllib.error import HTTPError, URLError
from unittest.mock import Mock
from unittest.mock import patch

from scripts.wait_for_central_validation import read_status, wait_for_validation


class CentralValidationTest(unittest.TestCase):
    def test_retries_transient_failures_then_validates(self) -> None:
        for error in (
            HTTPError("https://central.sonatype.com", 429, "limited", {}, None),
            HTTPError("https://central.sonatype.com", 503, "unavailable", {}, None),
            URLError("temporary disconnect"),
            TimeoutError("temporary timeout"),
        ):
            with self.subTest(error=type(error).__name__):
                reader = Mock(side_effect=[error, {"deploymentState": "VALIDATED"}])
                sleeps = []
                result = wait_for_validation(
                    "deployment-123", "user", "password",
                    status_reader=reader, sleep=sleeps.append, monotonic=lambda: 0,
                )
                self.assertEqual("VALIDATED", result["deploymentState"])
                self.assertEqual(2, reader.call_count)
                self.assertEqual([10], sleeps)

    def test_authentication_and_permanent_errors_are_not_retried_or_logged_raw(self):
        for code in (400, 401, 403, 404):
            with self.subTest(code=code):
                reader = Mock(side_effect=HTTPError("secret-url", code, "secret-password", {}, None))
                with self.assertRaises(RuntimeError) as failure:
                    wait_for_validation("deployment-123", "user", "password", status_reader=reader)
                self.assertEqual(1, reader.call_count)
                self.assertIn(str(code), str(failure.exception))
                self.assertNotIn("secret", str(failure.exception))

    def test_transport_retries_stop_at_deadline_without_another_request(self):
        clock = [0.0]
        reader = Mock(side_effect=URLError("disconnect"))

        def sleep(seconds):
            clock[0] += seconds

        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            wait_for_validation(
                "deployment-123", "user", "password", status_reader=reader,
                sleep=sleep, monotonic=lambda: clock[0], timeout_seconds=15,
            )
        self.assertEqual([15, 5], [call.kwargs["timeout_seconds"] for call in reader.call_args_list])
        self.assertEqual(15, clock[0])

    def test_rejects_invalid_deployment_ids_before_network_access(self):
        reader = Mock()
        for deployment_id in ("", "../escape", "id\noutput=injected", "x" * 129):
            with self.subTest(deployment_id=deployment_id):
                with self.assertRaisesRegex(ValueError, "deployment ID"):
                    wait_for_validation(deployment_id, "user", "password", status_reader=reader)
        reader.assert_not_called()

    def test_rejects_malformed_and_unknown_status_responses(self):
        for result in ([], None, {}, {"deploymentState": "UNKNOWN"}):
            with self.subTest(result=result), self.assertRaises(RuntimeError):
                wait_for_validation(
                    "deployment-123", "user", "password",
                    status_reader=lambda *_, **_kwargs: result,
                )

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
                {"deploymentState": "VALIDATED", "purls": ["pkg:maven/com.wearelunatic/example@1.2.3"]},
            ]
        )
        sleeps = []

        result = wait_for_validation(
            "deployment-123",
            "user",
            "password",
            status_reader=lambda *_, **_kwargs: next(statuses),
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
                status_reader=lambda *_, **_kwargs: {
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
                status_reader=lambda *_, **_kwargs: {"deploymentState": "PUBLISHED"},
            )

    def test_fails_after_validation_timeout(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            wait_for_validation(
                "deployment-123",
                "user",
                "password",
                status_reader=lambda *_, **_kwargs: {"deploymentState": "PENDING"},
                sleep=lambda _: None,
                monotonic=iter([0, 11]).__next__,
                timeout_seconds=10,
            )


if __name__ == "__main__":
    unittest.main()
