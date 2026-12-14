"""Validate the release bundle, request publication once, and await PUBLISHED."""

import base64
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scripts.verify_maven_publications import ARTIFACT_IDS, GROUP_ID
from scripts.wait_for_central_validation import (
    POLL_INTERVAL_SECONDS,
    TIMEOUT_SECONDS,
    TRANSIENT_HTTP_CODES,
    read_status,
    validate_deployment_id,
)


DEPLOYMENT_URL = "https://central.sonatype.com/api/v1/publisher/deployment"


def publish_deployment(
    deployment_id: str, username: str, password: str, *, timeout_seconds: float = 30
) -> None:
    """Request publication of a previously validated USER_MANAGED deployment."""
    validate_deployment_id(deployment_id)
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    request = Request(
        f"{DEPLOYMENT_URL}/{deployment_id}", method="POST",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        if response.status != 204:
            raise RuntimeError(
                "Unexpected Central publication response; inspect Portal and resume the same deployment."
            )


def wait_for_publication(
    deployment_id: str,
    username: str,
    password: str,
    version: str,
    *,
    status_reader=read_status,
    publisher=publish_deployment,
    sleep=time.sleep,
    monotonic=time.monotonic,
    timeout_seconds: float = TIMEOUT_SECONDS,
) -> dict:
    """Publish only the exact validated release; safely resume publishing/published IDs."""
    validate_deployment_id(deployment_id)
    if (re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?", version) is None
            or version.endswith("-SNAPSHOT")):
        raise ValueError("Invalid Central release version.")
    expected = {f"pkg:maven/{GROUP_ID}/{artifact}@{version}" for artifact in ARTIFACT_IDS}
    deadline = monotonic() + timeout_seconds
    publish_requested = False

    def remaining_timeout() -> float:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise RuntimeError(
                "Timed out waiting for Central publication; inspect Portal and resume the same deployment."
            )
        return remaining

    while True:
        result = None
        try:
            result = status_reader(
                deployment_id, username, password, timeout_seconds=min(30, remaining_timeout()),
            )
        except HTTPError as error:
            if error.code not in TRANSIENT_HTTP_CODES:
                raise RuntimeError(f"Central status request failed: HTTP {error.code}.") from None
        except (URLError, TimeoutError):
            pass
        except (ValueError, TypeError):
            raise RuntimeError("Malformed Central deployment status response.") from None
        else:
            if not isinstance(result, dict) or result.get("deploymentId") != deployment_id:
                raise RuntimeError("Central status does not identify the expected deployment.")
            state = result.get("deploymentState")
            if not isinstance(state, str) or state not in {
                "PENDING", "VALIDATING", "VALIDATED", "PUBLISHING", "PUBLISHED",
            }:
                raise RuntimeError("Central deployment failed or returned an unsupported state.")
            if state in {"VALIDATED", "PUBLISHING", "PUBLISHED"}:
                packages = result.get("purls")
                if (not isinstance(packages, list) or len(packages) != len(expected)
                        or not all(isinstance(package, str) for package in packages)
                        or set(packages) != expected):
                    raise RuntimeError("Central deployment does not contain exactly this release's five packages.")
                if state == "PUBLISHED":
                    return result
                if state == "PUBLISHING":
                    publish_requested = True
                elif not publish_requested:
                    try:
                        publisher(
                            deployment_id, username, password,
                            timeout_seconds=min(30, remaining_timeout()),
                        )
                    except (HTTPError, URLError, TimeoutError) as error:
                        detail = f"HTTP {error.code}" if isinstance(error, HTTPError) else "network error"
                        raise RuntimeError(
                            f"Central publication request failed ({detail}); inspect Portal and resume "
                            "the same deployment. Do not upload again."
                        ) from None
                    publish_requested = True
            print(f"Central Portal deployment {deployment_id}: {state}; awaiting publication.", flush=True)
        sleep(min(POLL_INTERVAL_SECONDS, remaining_timeout()))


def main() -> int:
    deployment_id = os.environ.get("CENTRAL_DEPLOYMENT_ID", "")
    version = os.environ.get("CENTRAL_RELEASE_VERSION", "").removeprefix("v")
    username = os.environ.get("MAVEN_CENTRAL_USERNAME", "")
    password = os.environ.get("MAVEN_CENTRAL_PASSWORD", "")
    if not all((deployment_id, version, username, password)):
        print("Missing Central deployment ID, release version or credentials.", file=sys.stderr)
        return 2
    try:
        wait_for_publication(deployment_id, username, password, version)
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f"Central Portal deployment {deployment_id}: PUBLISHED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
