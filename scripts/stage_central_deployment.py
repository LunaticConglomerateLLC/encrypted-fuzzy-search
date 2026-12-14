"""Upload a user-managed deployment or record an existing one for publication."""

import os
from pathlib import Path
import re
import subprocess
import sys

from scripts.wait_for_central_validation import validate_deployment_id


DEPLOYMENT_PATTERN = re.compile(r"deployment id: ([A-Za-z0-9-]+)")


def record_deployment(deployment_id: str) -> None:
    validate_deployment_id(deployment_id)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"deployment_id={deployment_id}\n")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(
            f"## Central Portal deployment\n\nDeployment ID: `{deployment_id}`\n\n"
            "If publication is interrupted, inspect this deployment in Central Portal, "
            "confirm it belongs to this release tag, then resume without another upload:\n\n"
            "```sh\n"
            "gh workflow run stage-library.yml --ref vX.Y.Z "
            f"--field deployment_id={deployment_id}\n"
            "```\n\nReplace `vX.Y.Z` with the original release tag. "
            "After GitHub approval this workflow validates and publishes automatically. "
            "Resuming can make a validated deployment public; published versions cannot be replaced.\n"
        )
    print(f"Central Portal deployment ID: {deployment_id}", flush=True)


def main() -> int:
    resume_id = os.environ.get("CENTRAL_RESUME_DEPLOYMENT_ID", "")
    if resume_id:
        record_deployment(resume_id)
        return 0

    deployment_id = None
    with subprocess.Popen(
        ["./gradlew", "--no-daemon", "publishToMavenCentral"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    ) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            match = DEPLOYMENT_PATTERN.search(line)
            if match:
                found_id = validate_deployment_id(match.group(1))
                if deployment_id and deployment_id != found_id:
                    raise RuntimeError("Upload returned multiple Central Portal deployment IDs.")
                if deployment_id is None:
                    record_deployment(found_id)
                    deployment_id = found_id
        exit_code = process.wait()
    if exit_code:
        return exit_code
    if deployment_id is None:
        raise RuntimeError(
            "No Central Portal deployment ID was found. Inspect Portal before attempting another upload."
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
