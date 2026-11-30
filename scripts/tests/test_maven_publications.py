"""Tests for validation of locally generated Maven publications."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from scripts.verify_maven_publications import ARTIFACT_IDS, GROUP_ID, verify


class MavenPublicationVerificationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repository = Path(self.temp_dir.name)
        self.version = "1.2.3"
        group_dir = self.repository.joinpath(*GROUP_ID.split("."))
        for artifact_id in ARTIFACT_IDS:
            artifact_dir = group_dir / artifact_id / self.version
            artifact_dir.mkdir(parents=True)
            for suffix in (".jar", "-sources.jar", "-javadoc.jar"):
                with zipfile.ZipFile(artifact_dir / f"{artifact_id}-{self.version}{suffix}", "w"):
                    pass
            pom = ET.Element("project", xmlns="http://maven.apache.org/POM/4.0.0")
            values = {
                "groupId": GROUP_ID,
                "artifactId": artifact_id,
                "version": self.version,
                "name": f"EFS {artifact_id}",
                "description": "A published module.",
                "url": "https://wearelunatic.com/encrypted-fuzzy-search/",
            }
            for name, value in values.items():
                ET.SubElement(pom, name).text = value
            licenses = ET.SubElement(pom, "licenses")
            license_element = ET.SubElement(licenses, "license")
            ET.SubElement(license_element, "name").text = "Apache License, Version 2.0"
            developers = ET.SubElement(pom, "developers")
            developer = ET.SubElement(developers, "developer")
            ET.SubElement(developer, "id").text = "stefano"
            scm = ET.SubElement(pom, "scm")
            ET.SubElement(scm, "url").text = (
                "https://github.com/LunaticConglomerateLLC/encrypted-fuzzy-search"
            )
            ET.ElementTree(pom).write(artifact_dir / f"{artifact_id}-{self.version}.pom")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_accepts_complete_publication_set(self) -> None:
        self.assertEqual([], verify(self.repository, self.version))

    def test_reports_missing_javadoc_archive(self) -> None:
        artifact_id = ARTIFACT_IDS[0]
        artifact = (
            self.repository
            / "com/wealunatic"
            / artifact_id
            / self.version
            / f"{artifact_id}-{self.version}-javadoc.jar"
        )
        artifact.unlink()

        errors = verify(self.repository, self.version)

        self.assertTrue(any("javadoc.jar" in error for error in errors))

    def test_rejects_unexpected_benchmark_artifact(self) -> None:
        benchmark_dir = self.repository / "com/wealunatic/jmh-benchmarks"
        benchmark_dir.mkdir(parents=True)

        errors = verify(self.repository, self.version)

        self.assertTrue(any("jmh-benchmarks" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
