"""Wait for one USER_MANAGED Central Portal deployment to validate."""

import base64
import json
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


STATUS_URL = "https://central.sonatype.com/api/v1/publisher/status"
POLL_INTERVAL_SECONDS = 10
TIMEOUT_SECONDS = 60 * 60
TRANSIENT_HTTP_CODES = {429, 500, 502, 503, 504}


def validate_deployment_id(deployment_id: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,127}", deployment_id) is None:
        raise ValueError("Invalid Central Portal deployment ID.")
    return deployment_id


def read_status(
    deployment_id: str, username: str, password: str, *, timeout_seconds: float = 30
) -> dict:
    """Read deployment state using the Central Portal Publisher API."""
    validate_deployment_id(deployment_id)
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    url = f"{STATUS_URL}?{urlencode({'id': deployment_id})}"
    request = Request(url, method="POST", headers={"Authorization": f"Bearer {token}"})
    with urlopen(request, timeout=timeout_seconds) as response:
        return json.load(response)


def wait_for_validation(
    deployment_id: str,
    username: str,
    password: str,
    *,
    status_reader=read_status,
    sleep=time.sleep,
    monotonic=time.monotonic,
    timeout_seconds: int = TIMEOUT_SECONDS,
) -> dict:
    """Return once Central validates the deployment; fail on rejection or timeout."""
    validate_deployment_id(deployment_id)
    deadline = monotonic() + timeout_seconds
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise RuntimeError(
                f"Timed out waiting for Central Portal validation after {timeout_seconds} seconds."
            )
        request_failed = False
        try:
            result = status_reader(
                deployment_id, username, password, timeout_seconds=min(30, remaining)
            )
        except HTTPError as error:
            if error.code not in TRANSIENT_HTTP_CODES:
                raise RuntimeError(
                    f"Central Portal status request failed: HTTP {error.code}; "
                    "check credentials and deployment access before resuming."
                ) from None
            request_failed = True
            print(f"Central Portal status temporarily unavailable (HTTP {error.code}); retrying.", flush=True)
        except (URLError, TimeoutError):
            request_failed = True
            print("Central Portal status temporarily unavailable (network error); retrying.", flush=True)

        if not request_failed:
            if not isinstance(result, dict):
                raise RuntimeError("Malformed Central Portal status response.")
            state = result.get("deploymentState")
            if state == "VALIDATED":
                return result
            if state == "FAILED":
                details = result.get("errors", [])
                raise RuntimeError(f"Central Portal validation failed: {json.dumps(details)}")
            if state in {"PUBLISHING", "PUBLISHED"}:
                raise RuntimeError(
                    f"Unexpected Central Portal state {state}; this deployment must remain user-managed."
                )
            if state not in {"PENDING", "VALIDATING"}:
                raise RuntimeError(f"Unknown Central Portal deployment state: {state!r}")
            print(f"Central Portal deployment {deployment_id}: {state}; checking again.", flush=True)
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise RuntimeError(
                f"Timed out waiting for Central Portal validation after {timeout_seconds} seconds."
            )
        sleep(min(POLL_INTERVAL_SECONDS, remaining))


def main() -> int:
    deployment_id = os.environ.get("CENTRAL_DEPLOYMENT_ID", "")
    username = os.environ.get("MAVEN_CENTRAL_USERNAME", "")
    password = os.environ.get("MAVEN_CENTRAL_PASSWORD", "")
    if not deployment_id or not username or not password:
        print("Missing Central Portal deployment ID or credentials.", file=sys.stderr)
        return 2
    try:
        result = wait_for_validation(deployment_id, username, password)
    except (RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f"Central Portal deployment {deployment_id} passed validation.")
    packages = result.get("purls", [])
    if packages:
        print("Validated packages:")
        for package in packages:
            print(f"- {package}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
