import json
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from scripts import publish_release_benchmarks as publisher


LANGUAGE_TAGS = (
    "zh-Hans", "ja-JP", "ar-Arab", "hi-Deva", "bn-Beng", "gu-Gujr",
    "pa-Guru", "ta-Taml", "te-Telu", "kn-Knda", "ml-Mlym", "or-Orya",
)


def comparison(revision: str) -> dict:
    metric_names = (
        "completed_throughput_qps", "warm_latency_ms_p50", "warm_latency_ms_p95",
        "warm_latency_ms_p99", "final_recall", "final_precision",
        "no_match_false_positive_rate", "index_records_per_second",
    )
    return {
        "schema": "efs.benchmark-comparison.v1",
        "baseline_revision": "b" * 40,
        "candidate_revision": revision,
        "workload": {"synthetic": True},
        "results": [
            {
                "mode": mode,
                "metrics": {
                    name: {"baseline": 1.0, "candidate": 1.1, "delta_percent": 10.0}
                    for name in metric_names
                },
            }
            for mode in ("EFS_FULL", "PLAINTEXT_CONTROL")
        ],
    }


def language_report(revision: str) -> dict:
    return {
        "schema": "efs.multilingual-component-report.v1",
        "source_revision": revision,
        "source_tree_dirty": False,
        "workload": {"synthetic": True},
        "environment": {
            "jmh_version": "1.37", "java_version": "25.0.4", "java_vm": "OpenJDK",
            "java_vm_version": "25.0.4+1", "os_name": "Linux", "os_version": "runner",
            "architecture": "x86_64", "processor_count": 4,
        },
        "results": [
            {
                "language_tag": tag,
                "provider_id": "lucene-kuromoji" if tag == "ja-JP" else "icu4j",
                "transform_id": "synthetic-v1",
                "throughput_ops_per_microsecond": 0.5,
                "latency_mean_microseconds": 2.0,
                "latency_p50_microseconds": 1.8,
                "latency_p95_microseconds": 2.2,
                "latency_p99_microseconds": 2.5,
            }
            for tag in LANGUAGE_TAGS
        ],
    }


def pull_request(revision: str = "a" * 40) -> dict:
    return {
        "number": 42,
        "title": "feat(search): improve retrieval",
        "html_url": "https://github.com/example/project/pull/42",
        "head": {"sha": revision},
    }


class PublishReleaseBenchmarksTest(unittest.TestCase):
    def test_validates_comparison_candidate_revision_and_schema(self) -> None:
        revision = "a" * 40
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "comparison.json"
            path.write_text(json.dumps(comparison(revision)), encoding="utf-8")
            self.assertEqual(revision, publisher.validate_comparison(path, revision)["candidate_revision"])
            with self.assertRaisesRegex(ValueError, "does not match"):
                publisher.validate_comparison(path, "c" * 40)
            path.write_text(json.dumps({"schema": "unsupported"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unsupported schema"):
                publisher.validate_comparison(path, revision)
            incomplete = comparison(revision)
            del incomplete["results"][0]["metrics"]["warm_latency_ms_p95"]
            path.write_text(json.dumps(incomplete), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing display metrics"):
                publisher.validate_comparison(path, revision)

    def test_prepares_provenance_from_latest_merged_pr_artifact(self) -> None:
        revision = "a" * 40
        pr = pull_request(revision)
        pr.update({"merged_at": "2026-11-30T10:00:00Z", "merge_commit_sha": "c" * 40})
        responses = [
            [pr],
            [{"filename": "search-core/src/main/java/Search.java"}],
            {"workflow_runs": [{"id": 123, "head_sha": revision, "conclusion": "success", "created_at": "2026-11-30T10:05:00Z"}]},
            {"artifacts": [{"name": publisher.ARTIFACT_NAME, "expired": False}]},
        ]

        def fake_api(*_args, **_kwargs):
            return responses.pop(0)

        def fake_command(arguments, *, check=True):
            if arguments[0] == "git":
                return CompletedProcess(arguments, 0, "", "")
            output = Path(arguments[arguments.index("--dir") + 1])
            output.mkdir(parents=True, exist_ok=True)
            (output / "comparison.json").write_text(json.dumps(comparison(revision)), encoding="utf-8")
            (output / "language-jmh.json").write_text(json.dumps(language_report(revision)), encoding="utf-8")
            return CompletedProcess(arguments, 0, "", "")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "benchmark"
            with patch.object(publisher, "api", side_effect=fake_api), patch.object(
                publisher, "command", side_effect=fake_command
            ):
                publisher.prepare("example/project", "v1.2.3", "c" * 40, output)
            metadata = json.loads((output / "provenance.json").read_text(encoding="utf-8"))

        self.assertEqual("v1.2.3", metadata["release_tag"])
        self.assertEqual("c" * 40, metadata["release_revision"])
        self.assertEqual("b" * 40, metadata["baseline_revision"])
        self.assertEqual(revision, metadata["candidate_revision"])
        self.assertEqual(
            {
                "schema",
                "release_tag",
                "release_revision",
                "baseline_revision",
                "candidate_revision",
            },
            set(metadata),
        )

    def test_fails_on_newest_relevant_pr_without_falling_back_to_older_artifact(self) -> None:
        revision = "a" * 40
        newest_pr = pull_request(revision)
        newest_pr.update({"number": 43, "merged_at": "2026-11-30T11:00:00Z", "merge_commit_sha": "c" * 40})
        older_pr = pull_request("d" * 40)
        older_pr.update({"merged_at": "2026-11-30T10:00:00Z", "merge_commit_sha": "e" * 40})
        responses = [
            [newest_pr, older_pr],
            [{"filename": "postgres-adapter/src/main/java/Store.java"}],
            {"workflow_runs": [{"id": 123, "head_sha": revision, "conclusion": "success", "created_at": "2026-11-30T10:05:00Z"}]},
            {"artifacts": [{"name": publisher.ARTIFACT_NAME, "expired": True}]},
        ]
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(publisher, "api", side_effect=lambda *_a, **_kw: responses.pop(0)), patch.object(
                publisher,
                "command",
                return_value=CompletedProcess([], 0, "", ""),
            ):
                with self.assertRaisesRegex(RuntimeError, "newest performance-relevant.*no valid"):
                    publisher.prepare("example/project", "v1.2.3", "c" * 40, Path(directory) / "out")
        self.assertEqual([], responses)

    def test_skips_docs_only_pr_and_uses_latest_relevant_pr(self) -> None:
        revision = "a" * 40
        docs_pr = pull_request("d" * 40)
        docs_pr.update({"number": 44, "merged_at": "2026-11-30T11:00:00Z", "merge_commit_sha": "c" * 40})
        code_pr = pull_request(revision)
        code_pr.update({"merged_at": "2026-11-30T10:00:00Z", "merge_commit_sha": "e" * 40})
        responses = [
            [docs_pr, code_pr],
            [{"filename": "docs/guides/search.md"}],
            [{"filename": "search-core/src/main/java/Search.java"}],
            {"workflow_runs": [{"id": 123, "head_sha": revision, "conclusion": "success", "created_at": "2026-11-30T10:05:00Z"}]},
            {"artifacts": [{"name": publisher.ARTIFACT_NAME, "expired": False}]},
        ]

        def fake_api(*_args, **_kwargs):
            return responses.pop(0)

        def fake_command(arguments, *, check=True):
            if arguments[0] == "git":
                return CompletedProcess(arguments, 0, "", "")
            output = Path(arguments[arguments.index("--dir") + 1])
            output.mkdir(parents=True, exist_ok=True)
            (output / "comparison.json").write_text(json.dumps(comparison(revision)), encoding="utf-8")
            (output / "language-jmh.json").write_text(json.dumps(language_report(revision)), encoding="utf-8")
            return CompletedProcess(arguments, 0, "", "")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "benchmark"
            with patch.object(publisher, "api", side_effect=fake_api), patch.object(
                publisher, "command", side_effect=fake_command
            ):
                publisher.prepare("example/project", "v1.2.3", "c" * 40, output)
            metadata = json.loads((output / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(revision, metadata["candidate_revision"])
        self.assertEqual([], responses)


if __name__ == "__main__":
    unittest.main()
