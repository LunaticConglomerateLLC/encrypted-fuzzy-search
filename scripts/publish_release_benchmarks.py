#!/usr/bin/env python3
"""Copy the latest eligible merged-PR benchmark artifact into a release site."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scripts.build_docs_site import validate_language_report
from scripts import performance_scope


ARTIFACT_NAME = "pr-performance-comparison"
COMPARISON_SCHEMA = "efs.benchmark-comparison.v1"
COMPARISON_METRICS = (
    "completed_throughput_qps",
    "warm_latency_ms_p50",
    "warm_latency_ms_p95",
    "warm_latency_ms_p99",
    "final_recall",
    "final_precision",
    "no_match_false_positive_rate",
    "index_records_per_second",
)


def command(arguments: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(arguments, check=check, capture_output=True, text=True)


def api(repository: str, path: str, **query: str) -> dict[str, Any] | list[Any]:
    arguments = ["gh", "api", "--method", "GET", f"repos/{repository}/{path}"]
    for key, value in query.items():
        arguments.extend(("-f", f"{key}={value}"))
    result = command(arguments)
    return json.loads(result.stdout)


def is_ancestor(revision: str, release_revision: str) -> bool:
    result = command(
        ["git", "merge-base", "--is-ancestor", revision, release_revision],
        check=False,
    )
    return result.returncode == 0


def validate_comparison(path: Path, expected_revision: str) -> dict[str, Any]:
    comparison = json.loads(path.read_text(encoding="utf-8"))
    if comparison.get("schema") != COMPARISON_SCHEMA:
        raise ValueError("PR comparison artifact has an unsupported schema")
    if comparison.get("candidate_revision") != expected_revision:
        raise ValueError("PR comparison does not match the merged pull request revision")
    if not isinstance(comparison.get("baseline_revision"), str) or re.fullmatch(
        r"[0-9a-f]{40,64}", comparison["baseline_revision"]
    ) is None:
        raise ValueError("PR comparison has an invalid baseline revision")
    if not isinstance(comparison.get("workload"), dict):
        raise ValueError("PR comparison is missing workload metadata")
    results = comparison.get("results")
    if (
        not isinstance(results, list)
        or {item.get("mode") for item in results if isinstance(item, dict)}
        != {"EFS_FULL", "PLAINTEXT_CONTROL"}
        or len(results) != 2
    ):
        raise ValueError("PR comparison must contain both benchmark modes")
    for result in results:
        metrics = result.get("metrics")
        if not isinstance(metrics, dict) or any(key not in metrics for key in COMPARISON_METRICS):
            raise ValueError("PR comparison is missing display metrics")
        for key in COMPARISON_METRICS:
            values = metrics[key]
            if not isinstance(values, dict):
                raise ValueError(f"PR comparison has malformed {key} values")
            for field in ("baseline", "candidate"):
                value = values.get(field)
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                ):
                    raise ValueError(f"PR comparison has invalid {key} {field}")
            delta = values.get("delta_percent")
            if delta is not None and (
                isinstance(delta, bool)
                or not isinstance(delta, (int, float))
                or not math.isfinite(delta)
            ):
                raise ValueError(f"PR comparison has invalid {key} delta")
    return comparison


def artifact_for_pr(
    repository: str,
    pull_request: dict[str, Any],
    output: Path,
) -> tuple[int, dict[str, Any]] | None:
    revision = pull_request.get("headRefOid") or pull_request.get("head", {}).get("sha")
    if not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40,64}", revision) is None:
        return None
    runs_response = api(
        repository,
        "actions/workflows/benchmark-pr.yml/runs",
        head_sha=revision,
        event="pull_request",
        per_page="100",
    )
    runs = runs_response.get("workflow_runs", []) if isinstance(runs_response, dict) else []
    for run in sorted(runs, key=lambda item: item.get("created_at", ""), reverse=True):
        if run.get("conclusion") != "success" or run.get("head_sha") != revision:
            continue
        artifacts_response = api(
            repository,
            f"actions/runs/{run['id']}/artifacts",
            per_page="100",
        )
        artifacts = (
            artifacts_response.get("artifacts", [])
            if isinstance(artifacts_response, dict)
            else []
        )
        if not any(
            artifact.get("name") == ARTIFACT_NAME and not artifact.get("expired")
            for artifact in artifacts
        ):
            continue
        shutil.rmtree(output, ignore_errors=True)
        output.mkdir(parents=True, exist_ok=True)
        command(
            [
                "gh",
                "run",
                "download",
                str(run["id"]),
                "--repo",
                repository,
                "--name",
                ARTIFACT_NAME,
                "--dir",
                str(output),
            ]
        )
        try:
            comparison = validate_comparison(output / "comparison.json", revision)
            validate_language_report(output / "language-jmh.json", revision)
        except (OSError, ValueError, json.JSONDecodeError):
            shutil.rmtree(output, ignore_errors=True)
            continue
        return int(run["id"]), comparison
    return None


def pull_request_changes_performance(repository: str, pull_request: dict[str, Any]) -> bool:
    number = pull_request.get("number")
    if not isinstance(number, int):
        return False
    files_response = api(repository, f"pulls/{number}/files", per_page="100")
    if not isinstance(files_response, list):
        return False
    return performance_scope.any_relevant(
        file.get("filename", "") for file in files_response if isinstance(file, dict)
    )


def prepare(repository: str, release_tag: str, release_revision: str, output: Path) -> None:
    prs = api(
        repository,
        "pulls",
        state="closed",
        base="main",
        sort="updated",
        direction="desc",
        per_page="100",
    )
    if not isinstance(prs, list):
        raise ValueError("GitHub did not return a pull request list")
    merged = sorted(
        (pr for pr in prs if pr.get("merged_at")),
        key=lambda item: item.get("merged_at", ""),
        reverse=True,
    )
    for pull_request in merged:
        merge_commit = pull_request.get("merge_commit_sha")
        if not isinstance(merge_commit, str) or not is_ancestor(merge_commit, release_revision):
            continue
        if not pull_request_changes_performance(repository, pull_request):
            continue
        downloaded = artifact_for_pr(repository, pull_request, output)
        if downloaded is None:
            number = pull_request.get("number", "unknown")
            revision = pull_request.get("headRefOid") or pull_request.get("head", {}).get("sha", "unknown")
            raise RuntimeError(
                f"The newest performance-relevant merged pull request #{number} "
                f"({revision}) has no valid, unexpired benchmark artifact for its exact head; "
                "rerun the PR benchmark before publishing this release"
            )
        _, comparison = downloaded
        revision = pull_request.get("headRefOid") or pull_request["head"]["sha"]
        provenance = {
            "schema": "efs.published-benchmark.v1",
            "release_tag": release_tag,
            "release_revision": release_revision,
            "baseline_revision": comparison["baseline_revision"],
            "candidate_revision": revision,
        }
        (output / "provenance.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        return
    raise RuntimeError(
        "No performance-relevant merged pull request was found in this release; "
        "cannot identify benchmark data for publication"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--release-tag", required=True)
    parser.add_argument("--release-revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.repository, args.release_tag, args.release_revision, args.output)


if __name__ == "__main__":
    main()
