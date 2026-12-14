#!/usr/bin/env python3
"""Enforce current-head benchmark coverage for performance-relevant pull requests."""

from __future__ import annotations

import os
import subprocess
import sys
import time

from scripts.performance_scope import any_relevant


RUN_LABEL = "run-performance"
WORKFLOW = "benchmark-pr.yml"
ARTIFACT = "pr-performance-comparison"


def gh(arguments: list[str]) -> str:
    result = subprocess.run(
        ["gh", "api", "--method", "GET", *arguments],
        check=True, capture_output=True, text=True,
    )
    return result.stdout


def changed_files(repository: str, number: str) -> list[str]:
    output = gh(
        [
            "--paginate",
            f"repos/{repository}/pulls/{number}/files",
            "--jq",
            ".[] | .filename",
        ]
    )
    return [line for line in output.splitlines() if line]


def current_benchmark_state(repository: str, revision: str) -> tuple[bool, bool, bool]:
    """Return (valid artifact, active run, any exact-head run exists)."""
    runs = gh(
        [
            "--paginate",
            f"repos/{repository}/actions/workflows/{WORKFLOW}/runs",
            "-f",
            f"head_sha={revision}",
            "-f",
            "event=pull_request",
            "-f",
            "per_page=100",
            "--jq",
            f'.workflow_runs[] | select(.head_sha == "{revision}") | [.id, .status, (.conclusion // "")] | @tsv',
        ]
    )
    rows = [line.split("\t") for line in runs.splitlines() if line.strip()]
    active = any(len(row) == 3 and row[1] != "completed" for row in rows)
    for row in rows:
        if len(row) != 3 or row[1] != "completed" or row[2] != "success":
            continue
        run_id = row[0]
        artifacts = gh(
            [
                "--paginate",
                f"repos/{repository}/actions/runs/{run_id}/artifacts",
                "-f",
                "per_page=100",
                "--jq",
                f'[.artifacts[] | select(.name == "{ARTIFACT}" and .expired == false)] | length',
            ]
        )
        if any(line.strip() != "0" for line in artifacts.splitlines()):
            return True, active, True
    return False, active, bool(rows)


def policy_message(
    *,
    relevant: bool,
    draft: bool,
    action: str,
    label: str,
    compare_result: str,
    artifact_found: bool,
) -> str | None:
    """Return a failure explanation, or None when the PR satisfies policy."""
    if draft or not relevant:
        return None
    if action == "labeled" and label == RUN_LABEL:
        if compare_result == "success":
            return None
        return (
            "The requested benchmark did not complete successfully. Review the protected "
            "benchmark job, then remove and reapply the run-performance label."
        )
    if artifact_found:
        return None
    return (
        "This pull request changes performance-relevant code and has no successful benchmark "
        "artifact for its current head. Apply the run-performance label; after any new commit, "
        "remove and reapply it so the final revision is measured."
    )


def main() -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    number = os.environ["PR_NUMBER"]
    revision = os.environ["PR_HEAD_SHA"]
    action = os.environ["PR_ACTION"]
    label = os.environ.get("PR_LABEL", "")
    draft = os.environ.get("PR_DRAFT", "false").lower() == "true"

    relevant = any_relevant(changed_files(repository, number))
    artifact_found = False
    if relevant and not draft:
        should_wait_for_label_run = action == "labeled" and label == RUN_LABEL
        deadline = time.monotonic() + 5 * 60 * 60
        while True:
            artifact_found, active_run, any_run = current_benchmark_state(repository, revision)
            if artifact_found:
                break
            if any_run and not active_run:
                break
            if not active_run and not should_wait_for_label_run:
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(30)

    failure = policy_message(
        relevant=relevant,
        draft=draft,
        action=action,
        label=label,
        compare_result="success" if artifact_found else "pending",
        artifact_found=artifact_found,
    )
    if failure:
        print(f"::error::{failure}")
        print(failure, file=sys.stderr)
        return 1
    if relevant:
        print("Performance policy passed: the current pull request head has a valid benchmark.")
    else:
        print("Performance policy passed: no performance-relevant paths changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
