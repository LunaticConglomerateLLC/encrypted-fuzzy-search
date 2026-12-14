"""Tests for validation of locally generated Maven publications."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from scripts.verify_maven_publications import ARTIFACT_IDS, GROUP_ID, verify

PACKAGE = "io/github/lunaticconglomeratellc/encryptedfuzzysearch/"
CLASSES = ("crypto/AuthenticatedFieldCipher", "language/CanonicalTextNormalizer",
           "search/EncryptedFuzzySearchService", "postgres/PostgresTokenIndexRepository",
           "spring/EfsAutoConfiguration")
DEPENDENCIES = (
    (),
    (("com.ibm.icu", "icu4j", "78.3"), ("org.apache.lucene", "lucene-analysis-kuromoji", "10.5.2")),
    ((GROUP_ID, ARTIFACT_IDS[0], "1.2.3"), (GROUP_ID, ARTIFACT_IDS[1], "1.2.3")),
    ((GROUP_ID, ARTIFACT_IDS[2], "1.2.3"), ("org.postgresql", "postgresql", "42.7.13")),
    ((GROUP_ID, ARTIFACT_IDS[2], "1.2.3"), (GROUP_ID, ARTIFACT_IDS[3], "1.2.3"),
     ("org.springframework.boot", "spring-boot-autoconfigure", "4.1.1"),
     ("org.jetbrains.kotlin", "kotlin-stdlib", "2.4.21")),
)


class MavenPublicationVerificationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repository = Path(self.temp_dir.name)
        self.version = "1.2.3"
        group_dir = self.repository.joinpath(*GROUP_ID.split("."))
        for index, artifact_id in enumerate(ARTIFACT_IDS):
            artifact_dir = group_dir / artifact_id / self.version
            artifact_dir.mkdir(parents=True)
            for suffix in (".jar", "-sources.jar", "-javadoc.jar"):
                with zipfile.ZipFile(artifact_dir / f"{artifact_id}-{self.version}{suffix}", "w") as archive:
                    if suffix == ".jar":
                        archive.writestr(PACKAGE + CLASSES[index] + ".class",
                                         b"\xca\xfe\xba\xbe" + b"\x00" * 8)
                        if index == 4:
                            archive.writestr(
                                "META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports",
                                (PACKAGE + CLASSES[index]).replace("/", ".") + "\n",
                            )
                    elif suffix == "-sources.jar":
                        archive.writestr(PACKAGE + CLASSES[index] + ".java",
                                         "public class " + CLASSES[index].split("/")[-1] + " {}")
                    else:
                        archive.writestr("index.html", "<html><body>API documentation</body></html>")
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
            dependencies = ET.SubElement(pom, "dependencies")
            for group, name, version in DEPENDENCIES[index]:
                dependency = ET.SubElement(dependencies, "dependency")
                for key, value in (("groupId", group), ("artifactId", name),
                                   ("version", version), ("scope", "compile")):
                    ET.SubElement(dependency, key).text = value
            ET.ElementTree(pom).write(artifact_dir / f"{artifact_id}-{self.version}.pom")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_accepts_complete_publication_set(self) -> None:
        self.assertEqual([], verify(self.repository, self.version))

    def test_namespace_matches_owner_confirmed_coordinates(self) -> None:
        # Pin the external coordinate contract independently of the shared constant.
        self.assertEqual("com.wearelunatic", GROUP_ID)

    def test_rejects_misspelled_pom_and_internal_dependency_namespaces(self) -> None:
        artifact_id = ARTIFACT_IDS[2]
        path = self.repository.joinpath(
            *GROUP_ID.split("."), artifact_id, self.version,
            f"{artifact_id}-{self.version}.pom",
        )
        original = path.read_bytes()
        for element, error_text in (("m:groupId", "invalid groupId"),
                                    ("m:dependencies/m:dependency/m:groupId", "required dependency")):
            with self.subTest(element=element):
                path.write_bytes(original)
                tree = ET.parse(path)
                tree.getroot().find(element, {"m": "http://maven.apache.org/POM/4.0.0"}).text = (
                    "com.wealunatic"
                )
                tree.write(path)
                errors = verify(self.repository, self.version)
                self.assertTrue(any(error_text in error for error in errors), errors)

    def test_kotlin_starter_source_set_layout_still_requires_usable_source(self) -> None:
        artifact_id = ARTIFACT_IDS[4]
        path = (self.repository / "com/wearelunatic" / artifact_id / self.version
                / f"{artifact_id}-{self.version}-sources.jar")
        for content, valid in (("public class EfsAutoConfiguration {}", True),
                               ("not Java source", False)):
            with self.subTest(valid=valid):
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr("main/" + PACKAGE + CLASSES[4] + ".java", content)
                errors = verify(self.repository, self.version)
                self.assertEqual(valid, not errors, errors)

    def test_reports_missing_javadoc_archive(self) -> None:
        artifact_id = ARTIFACT_IDS[0]
        artifact = (
            self.repository
            / "com/wearelunatic"
            / artifact_id
            / self.version
            / f"{artifact_id}-{self.version}-javadoc.jar"
        )
        artifact.unlink()

        errors = verify(self.repository, self.version)

        self.assertTrue(any("javadoc.jar" in error for error in errors))

    def test_rejects_unexpected_benchmark_artifact(self) -> None:
        benchmark_dir = self.repository / "com/wearelunatic/jmh-benchmarks"
        benchmark_dir.mkdir(parents=True)

        errors = verify(self.repository, self.version)

        self.assertTrue(any("jmh-benchmarks" in error for error in errors))

    def test_rejects_empty_and_unusable_archives(self):
        artifact_id = ARTIFACT_IDS[0]
        directory = self.repository / "com/wearelunatic" / artifact_id / self.version
        for suffix in (".jar", "-sources.jar", "-javadoc.jar"):
            with self.subTest(suffix=suffix):
                path = directory / f"{artifact_id}-{self.version}{suffix}"
                for contents in ({}, {"irrelevant.txt": "not a usable publication"}):
                    with zipfile.ZipFile(path, "w") as archive:
                        for name, content in contents.items():
                            archive.writestr(name, content)
                    errors = verify(self.repository, self.version)
                    self.assertTrue(any(str(path) in error for error in errors), errors)

    def test_rejects_missing_required_dependencies(self):
        for artifact_id in ARTIFACT_IDS:
            path = (self.repository / "com/wearelunatic" / artifact_id / self.version
                    / f"{artifact_id}-{self.version}.pom")
            tree = ET.parse(path)
            root = tree.getroot()
            root.remove(root.find("{http://maven.apache.org/POM/4.0.0}dependencies"))
            tree.write(path)
        errors = verify(self.repository, self.version)
        # This deliberately dependency-free fixture cannot represent these modules.
        for artifact_id in ARTIFACT_IDS[1:]:
            self.assertTrue(
                any(artifact_id in error and "dependency" in error for error in errors), errors
            )

    def test_rejects_optional_test_scoped_and_wrong_internal_dependency_versions(self):
        artifact_id = ARTIFACT_IDS[2]
        path = (self.repository / "com/wearelunatic" / artifact_id / self.version
                / f"{artifact_id}-{self.version}.pom")
        original = path.read_bytes()
        for element, value in (("scope", "test"), ("optional", "true"), ("version", "9.9.9")):
            with self.subTest(element=element):
                path.write_bytes(original)
                tree = ET.parse(path)
                namespace = "{http://maven.apache.org/POM/4.0.0}"
                dependency = tree.getroot().find(namespace + "dependencies/" + namespace + "dependency")
                node = dependency.find(namespace + element)
                if node is None:
                    node = ET.SubElement(dependency, namespace + element)
                node.text = value
                tree.write(path)
                self.assertTrue(any("dependency" in error for error in verify(self.repository, self.version)))


if __name__ == "__main__":
    unittest.main()
