"""Shared rules for deciding whether a change can affect measured performance."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Iterable


PERFORMANCE_PATHS = (
    "crypto-core/",
    "language-core/",
    "search-core/",
    "postgres-adapter/",
    "spring-boot-starter/",
    "jmh-benchmarks/",
)
PERFORMANCE_FILES = {
    "BENCHMARKING.md",
    "compose.test.yaml",
    "gradle.properties",
    "settings.gradle.kts",
    "build.gradle.kts",
    "gradle/libs.versions.toml",
    ".github/workflows/benchmark-pr.yml",
}
PERFORMANCE_SCRIPT_NAMES = {
    "compare_benchmarks.py",
    "prepare_language_benchmark_report.py",
    "publish_release_benchmarks.py",
    "performance_scope.py",
}


def is_relevant(path: str) -> bool:
    """Return whether a repository path should require a current PR benchmark."""
    normalized = str(PurePosixPath(path))
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if not normalized or normalized == ".":
        return False
    if normalized in PERFORMANCE_FILES:
        return True
    if normalized == "build.gradle.kts":
        # The root script is not part of measured runtime; module build files are covered below.
        return False
    if any(normalized.startswith(prefix) for prefix in PERFORMANCE_PATHS):
        return True
    if normalized.startswith("gradle/") or normalized.startswith("scripts/tests/"):
        return normalized.startswith("gradle/") or "benchmark" in normalized.lower()
    if normalized.startswith("scripts/"):
        return PurePosixPath(normalized).name in PERFORMANCE_SCRIPT_NAMES
    if normalized.startswith(".github/workflows/"):
        return "benchmark" in PurePosixPath(normalized).name.lower()
    return normalized.endswith((".gradle", ".gradle.kts"))


def any_relevant(paths: Iterable[str]) -> bool:
    """Return whether any changed path is performance-relevant."""
    return any(is_relevant(path) for path in paths)
