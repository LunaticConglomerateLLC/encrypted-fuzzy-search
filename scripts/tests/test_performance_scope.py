import unittest

from scripts.performance_scope import any_relevant, is_relevant


class PerformanceScopeTest(unittest.TestCase):
    def test_source_build_benchmark_and_benchmark_workflow_paths_are_relevant(self) -> None:
        for path in (
            "search-core/src/main/java/Search.java",
            "postgres-adapter/src/test/java/QueryTest.java",
            "gradle/libs.versions.toml",
            ".github/workflows/benchmark-pr.yml",
            "scripts/compare_benchmarks.py",
            "BENCHMARKING.md",
            "compose.test.yaml",
        ):
            with self.subTest(path=path):
                self.assertTrue(is_relevant(path))

    def test_consumer_docs_and_unrelated_workflows_are_not_relevant(self) -> None:
        for path in (
            "docs/guides/search.md",
            "mkdocs.yml",
            "build.gradle.kts",
            ".github/workflows/docs.yml",
            "README.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(is_relevant(path))

    def test_scope_checks_any_changed_path(self) -> None:
        self.assertTrue(any_relevant(["docs/index.md", "crypto-core/src/main/Key.java"]))
        self.assertFalse(any_relevant(["docs/index.md", "README.md"]))


if __name__ == "__main__":
    unittest.main()
